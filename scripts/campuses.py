import json
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

CONFIG = Path(__file__).resolve().parents[1] / "config"
SCHOOLS = json.loads((CONFIG / "campus_news.json").read_text())["universities"]
ALIASES = json.loads((CONFIG / "universities_us.json").read_text())
IVY = {"Harvard University", "Yale University", "Princeton University", "Columbia University",
       "University of Pennsylvania", "Brown University", "Dartmouth College", "Cornell University"}
DOMAINS = {host: name for name, (hosts, _) in SCHOOLS.items() for host in hosts.split(",")}
# These names alone can denote different institutions, people, places, or a whole university system.
AMBIGUOUS = {"Brown", "Duke", "Columbia", "Penn", "Rutgers", "Northwestern", "Northeastern",
             "Temple", "Chapman", "Indiana University", "Pitt", "American"}
PATTERNS = [(group[0], re.compile(r"(?<!\w)(?:" + "|".join(
    (re.escape(a) if a.isupper() and len(a) <= 5 else "(?i:" + re.escape(a) + ")")
    for a in group if a not in AMBIGUOUS) + r")(?!\w)"))
    for group in ALIASES if group[0] in SCHOOLS]


def host_school(url):
    hostname = (urlsplit(url or "").hostname or "").lower().rstrip(".")
    while hostname:
        if hostname in DOMAINS:
            return DOMAINS[hostname]
        hostname = hostname.partition(".")[2]
    return None


def campus_sources():
    for name, (hosts, _) in SCHOOLS.items():
        query = " OR ".join("site:" + host for host in hosts.split(","))
        if name == "Indiana University Bloomington":
            query = '(site:iu.edu Bloomington)'
        yield ("美国", name, query)


@lru_cache(maxsize=3000)
def _names(title, source, source_url, url):
    names = {school for school in (host_school(source_url), host_school(url)) if school}
    text = title + " " + source
    names.update(name for name, pattern in PATTERNS if pattern.search(text))
    return tuple(sorted(names))


def campus_tags(article):
    if article.get("region") != "美国":
        return []
    names = set(_names(article.get("title", ""), article.get("source", ""),
                       article.get("source_url", ""), article.get("url", "")))
    names.update(name for name in article.get("research_institutions", []) if name in SCHOOLS)
    for link in article.get("related_sources", []):
        school = host_school(link.get("url"))
        if school:
            names.add(school)
    return [{"name": n, "label": SCHOOLS[n][1], "ivy": n in IVY} for n in sorted(names)]
