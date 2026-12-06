"""Group Sentinel-1 images into passes: one satellite, one UTC day, one relative orbit (ADR-027)."""

import pandas as pd
from shapely.ops import unary_union


def group_passes(scenes: pd.DataFrame) -> pd.DataFrame:
    """One row per pass: pass_id, platform, acquired_at, orbit_direction, relative_orbit, scene_ids, footprint.

    `scenes` has scene_id, platform ("S1A"), acquired_at (UTC), orbit_direction, relative_orbit and
    footprint (shapely). The slices of a pass are consecutive images along one track; together they
    make one picture. acquired_at is the start of the first slice; the footprint covers all slices.
    pass_id looks like "S1A_20220825_005".
    """
    scenes = scenes.assign(
        pass_id=scenes["platform"] + "_" + scenes["acquired_at"].dt.strftime("%Y%m%d") + "_"
        + scenes["relative_orbit"].map("{:03d}".format)
    ).sort_values(["pass_id", "scene_id"])
    passes = scenes.groupby("pass_id", as_index=False).agg(
        platform=("platform", "first"),
        acquired_at=("acquired_at", "min"),
        orbit_direction=("orbit_direction", "first"),
        relative_orbit=("relative_orbit", "first"),
        scene_ids=("scene_id", list),
        footprint=("footprint", unary_union),
    )
    return passes.sort_values("acquired_at", ignore_index=True)


def passes_over_strip(passes: pd.DataFrame, strip) -> pd.DataFrame:
    """The passes whose footprint touches the reach strip."""
    return passes[passes["footprint"].map(strip.intersects)].reset_index(drop=True)
