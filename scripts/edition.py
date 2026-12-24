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
