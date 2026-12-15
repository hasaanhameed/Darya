import pandas as pd
import pytest

from app.ingest.ffc.site_names import add_node_ids


def test_site_names_map_to_node_ids_with_aliases():
    rows = pd.DataFrame({"site_as_written": ["Kalabagh", "Baloki", "Sidhani", "Tarbela"]})
    assert add_node_ids(rows)["node_id"].tolist() == ["jinnah", "balloki", "sidhnai", "tarbela"]


def test_sites_that_are_not_nodes_map_to_none():
    rows = pd.DataFrame({"site_as_written": ["Jassar", "Ravi  Syphon"]})
    assert add_node_ids(rows)["node_id"].isna().all()


def test_unknown_site_names_raise():
    rows = pd.DataFrame({"site_as_written": ["Tarbela", "Atlantis"]})
    with pytest.raises(ValueError, match="ATLANTIS"):
        add_node_ids(rows)
