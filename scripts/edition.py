import datetime as dt
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
BEIJING = ZoneInfo("Asia/Shanghai")


def target_day(now):
    return now.astimezone(EASTERN).date() - dt.timedelta(days=1)


def region_zone(region):
    return BEIJING if region == "中国" else EASTERN


def publication_day(article):
    """Recover the publisher's day, including pre-migration records. Legacy times were displayed in ET."""
    declared = article.get("publication_date")
    if declared:
        try:
            return dt.date.fromisoformat(declared)
        except (TypeError, ValueError):
            return None
    raw = article.get("published_at") or article.get("published")
    if not isinstance(raw, str):
        return None
    try:
        if len(raw) == 10:
            return dt.date.fromisoformat(raw)
        timestamp = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=EASTERN)
        return timestamp.astimezone(region_zone(article.get("region"))).date()
    except ValueError:
        return None


def scheduled_region(requested, old, target, scheduled):
    """A delayed regional job can be the first job of a new ET edition."""
    if not scheduled or requested == "all":
        return requested
    if old.get("publication_day") != target.isoformat():
        return "all"
    other = "美国" if requested == "中国" else "中国"
    if not old.get("regional_updates", {}).get(other, {}).get("met"):
        return "all"
    return requested
