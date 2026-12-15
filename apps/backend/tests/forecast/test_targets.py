from app.forecast.targets import measured_ancestors


def test_measured_ancestors_default_to_the_wapda_nodes():
    assert set(measured_ancestors("taunsa")) == {"chashma", "jinnah", "ghazi_barotha", "warsak", "tarbela"}


def test_measured_ancestors_use_the_given_measured_nodes():
    assert measured_ancestors("taunsa", ["chashma", "nowshera"]) == ["chashma", "nowshera"]
