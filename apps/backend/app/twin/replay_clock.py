"""What was known when, for a dashboard day (ADR-031, ADR-054).

The dashboard shows a day D as it looked on the morning of D+1 at 08:00 PKT (03:00 UTC), when that morning's
forecast is issued. By then:
- WAPDA and FFC daily values up to and including D are known (assumed; not yet confirmed with the agencies);
- IMERG Late rain is known up to D-1 (it arrives about 14 hours after the UTC day ends);
- a Sentinel-1 pass is usable 72 hours after it was taken (assumed).
"""

import datetime as dt

SATELLITE_DELAY = dt.timedelta(hours=72)


def issue_day(day: dt.date) -> dt.date:
    """The morning the forecast for dashboard day `day` is issued."""
    return day + dt.timedelta(days=1)


def issue_time(day: dt.date) -> dt.datetime:
    """08:00 PKT on the morning after `day`, in UTC."""
    return dt.datetime.combine(issue_day(day), dt.time(3, 0), tzinfo=dt.UTC)


def last_rain_day(day: dt.date) -> dt.date:
    return day - dt.timedelta(days=1)


def last_usable_pass_time(day: dt.date) -> dt.datetime:
    """A satellite pass taken at or before this time is usable on dashboard day `day`."""
    return issue_time(day) - SATELLITE_DELAY
