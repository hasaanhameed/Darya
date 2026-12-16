import datetime as dt

from app.twin.replay_clock import issue_day, issue_time, last_rain_day, last_usable_pass_time

DAY = dt.date(2022, 8, 20)


def test_forecast_for_a_day_is_issued_at_8_am_pkt_the_next_morning():
    assert issue_day(DAY) == dt.date(2022, 8, 21)
    assert issue_time(DAY) == dt.datetime(2022, 8, 21, 3, tzinfo=dt.UTC)


def test_rain_is_known_only_up_to_the_day_before():
    assert last_rain_day(DAY) == dt.date(2022, 8, 19)


def test_satellite_pass_is_usable_72_hours_after_it_is_taken():
    assert last_usable_pass_time(DAY) == dt.datetime(2022, 8, 18, 3, tzinfo=dt.UTC)
