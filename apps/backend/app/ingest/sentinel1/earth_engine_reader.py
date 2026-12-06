"""Read Sentinel-1 through Google Earth Engine: scene lists, VV histograms and water areas (ADR-027).

This is the only module that calls Earth Engine. The image work runs on Google's servers; each call
returns a small table (one row per scene or per pass), turned into pandas here.
"""

import datetime as dt
import time

import ee
import pandas as pd
from shapely.geometry import mapping, shape

S1_COLLECTION = "COPERNICUS/S1_GRD"  # calibrated and positioned on the map, values in dB
JRC_WATER = "JRC/GSW1_4/GlobalSurfaceWater"
PERMANENT_WATER_MONTHS = 10  # water in at least 10 months of the year counts as the normal river
PIXEL_M = 40
SPECKLE_RADIUS_M = 60  # a 3×3 median window at 40 m pixels
EDGE_ZONE_M = 300  # the threshold is learnt within 300 m of the normal river's edge
HISTOGRAM_MIN_DB, HISTOGRAM_MAX_DB, HISTOGRAM_BUCKETS = -35.0, 10.0, 180  # 0.25 dB buckets
SIMPLIFY_DEG = 0.0005  # about 50 m; keeps requests small without changing the strip noticeably
REQUEST_ATTEMPTS = 5
FIRST_RETRY_WAIT_SECONDS = 30  # doubles after each failed attempt


def connect(project: str) -> None:
    """Start Earth Engine with the login saved by `earthengine authenticate`."""
    ee.Initialize(project=project)


def to_ee_geometry(geometry) -> ee.Geometry:
    """A shapely geometry in WGS84 as an Earth Engine geometry with straight (planar) edges."""
    return ee.Geometry(mapping(geometry.simplify(SIMPLIFY_DEG)), None, False)


def list_scenes(region: ee.Geometry, first: dt.date, last: dt.date) -> pd.DataFrame:
    """IW images with VV that touch `region` on days first..last (UTC): scene_id, platform ("S1A"),
    acquired_at (UTC), orbit_direction, relative_orbit, footprint (shapely)."""
    images = (
        ee.ImageCollection(S1_COLLECTION)
        .filterBounds(region)
        .filterDate(first.isoformat(), (last + dt.timedelta(days=1)).isoformat())
        .filter(ee.Filter.eq("instrumentMode", "IW"))
        .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
    )
    features = _get_info(images.map(lambda image: ee.Feature(image.geometry(), {
        "scene_id": image.get("system:index"),
        "platform": image.get("platform_number"),
        "time_ms": image.get("system:time_start"),
        "orbit_direction": image.get("orbitProperties_pass"),
        "relative_orbit": image.get("relativeOrbitNumber_start"),
    })))["features"]
    columns = ["scene_id", "platform", "acquired_at", "orbit_direction", "relative_orbit", "footprint"]
    if not features:
        return pd.DataFrame(columns=columns)
    properties = pd.DataFrame([feature["properties"] for feature in features])
    return pd.DataFrame({
        "scene_id": properties["scene_id"],
        "platform": "S1" + properties["platform"],
        "acquired_at": pd.to_datetime(properties["time_ms"], unit="ms", utc=True),
        "orbit_direction": properties["orbit_direction"],
        "relative_orbit": properties["relative_orbit"].astype(int),
        "footprint": [shape(feature["geometry"]) for feature in features],
    })[columns]


def vv_histograms(strip, passes: pd.DataFrame) -> pd.DataFrame:
    """Histogram of VV (dB) near the normal river's edge, inside the strip, for each pass:
    pass_id, lower_db, count.

    Only pixels within 300 m of the edge of the normal river (JRC) are counted, so water and land are
    both well represented and Otsu splits water from land rather than two kinds of land.
    Each pass's images are mosaicked and median-filtered (speckle) before counting, at 40 m pixels.
    A pass with no valid pixels there gets all-zero counts. One request per pass: Earth Engine's free
    tier refuses requests that run many calculations at once.
    """
    region = to_ee_geometry(strip)
    permanent = _permanent_water()
    edge_zone = permanent.focalMax(EDGE_ZONE_M, "circle", "meters").neq(
        permanent.focalMin(EDGE_ZONE_M, "circle", "meters")
    )
    step_db = (HISTOGRAM_MAX_DB - HISTOGRAM_MIN_DB) / HISTOGRAM_BUCKETS
    empty = [[HISTOGRAM_MIN_DB + i * step_db, 0.0] for i in range(HISTOGRAM_BUCKETS)]

    parts = []
    for row in passes.itertuples():
        counts = _get_info(_pass_vv(row.scene_ids).updateMask(edge_zone).reduceRegion(
            ee.Reducer.fixedHistogram(HISTOGRAM_MIN_DB, HISTOGRAM_MAX_DB, HISTOGRAM_BUCKETS),
            region, scale=PIXEL_M, maxPixels=1e10,
        ).get("VV"))
        parts.append(pd.DataFrame(counts or empty, columns=["lower_db", "count"]).assign(pass_id=row.pass_id))
    return pd.concat(parts, ignore_index=True)[["pass_id", "lower_db", "count"]]


def water_areas(strip, passes: pd.DataFrame) -> pd.DataFrame:
    """Areas (m²) inside the strip for each pass, using its threshold_db: pass_id, valid_m2, water_m2,
    permanent_m2 (normal water inside the seen part) and flood_m2 (water outside the normal water).
    One request per pass."""
    region = to_ee_geometry(strip)
    permanent = _permanent_water()
    pixel_area = ee.Image.pixelArea()

    rows = []
    for row in passes.itertuples():
        vv = _pass_vv(row.scene_ids)
        valid = vv.mask().gt(0)
        water = vv.lt(float(row.threshold_db))
        layers = ee.Image.cat([
            pixel_area.updateMask(valid).rename("valid_m2"),
            pixel_area.updateMask(water).rename("water_m2"),
            pixel_area.updateMask(valid.And(permanent)).rename("permanent_m2"),
            pixel_area.updateMask(water.And(permanent.Not())).rename("flood_m2"),
        ])
        sums = _get_info(layers.reduceRegion(ee.Reducer.sum(), region, scale=PIXEL_M, maxPixels=1e10))
        rows.append({"pass_id": row.pass_id, **sums})
    columns = ["pass_id", "valid_m2", "water_m2", "permanent_m2", "flood_m2"]
    return pd.DataFrame(rows).reindex(columns=columns).fillna(
        {"valid_m2": 0.0, "water_m2": 0.0, "permanent_m2": 0.0, "flood_m2": 0.0}
    )


def _permanent_water() -> ee.Image:
    """1 where JRC saw water in at least 10 months of the year (the normal river), else 0."""
    return ee.Image(JRC_WATER).select("seasonality").gte(PERMANENT_WATER_MONTHS).unmask(0)


def _pass_vv(scene_ids) -> ee.Image:
    """The pass's images joined into one VV picture, with a 3×3 median filter against speckle."""
    return (
        ee.ImageCollection(S1_COLLECTION)
        .filter(ee.Filter.inList("system:index", list(scene_ids)))
        .select("VV")
        .mosaic()
        .focalMedian(SPECKLE_RADIUS_M, "square", "meters")
    )


def _get_info(computed):
    """Run the computation on Google's servers; retry after a network or server error (including
    "Too many concurrent aggregations"), waiting longer each time."""
    for attempt in range(1, REQUEST_ATTEMPTS + 1):
        try:
            return computed.getInfo()
        except (ee.EEException, OSError) as error:
            if attempt == REQUEST_ATTEMPTS:
                raise
            wait_seconds = FIRST_RETRY_WAIT_SECONDS * 2 ** (attempt - 1)
            print(f"Earth Engine request failed ({error}); retrying in {wait_seconds} s", flush=True)
            time.sleep(wait_seconds)
