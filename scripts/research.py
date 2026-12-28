"""Look for specific university participation when a research feed omits the institution."""
import re
from urllib.parse import urlsplit

from scripts.campuses import SCHOOLS, ALIASES
from scripts.deduplicate import clean_title, similar
from scripts.newsrooms import publisher_page

SCIENCE_HOSTS = {"scitechdaily.com", "sciencedaily.com", "phys.org", "earth.com", "psypost.org", "medicalxpress.com", "neurosciencenews.com"}
# Accept distinctive campus abbreviations, including publisher spellings with
# commas and en dashes. Bare locations and surnames remain excluded.
_SHORT = {"MIT","NYU","UCLA","UCSD","UPenn","Caltech","UChicago","UConn",
          "UCSB","WashU","UMass Amherst","Georgia Tech","UT Austin","Penn State",
          "UW-Madison","UW Madison","UNC Chapel Hill","UCSF","UIUC","NJIT"}
def school_pattern(name):
    aliases = next((group[1:] for group in ALIASES if group[0] == name), [])
    names = [name] + [a for a in aliases if a in _SHORT or a.startswith("UC ")]
    variants = []
    for label in names:
        pattern = r"[,\s–—-]+".join(re.escape(word) for word in re.split(r"[-\s]+",label))
        variants.append(pattern if label.isupper() else "(?i:" + pattern + ")")
    # Avoid matching the end of a hyphenated or foreign university name.
    return re.compile(r"(?<![\w‐‑–—-])(?:" + "|".join(variants) + r")(?!\w)")

_SCHOOLS = {name: school_pattern(name) for name in SCHOOLS}
_ACTIVITY = re.compile(
    r"\b(?:research(?:ers?)?|scientists?|investigators?|physicists?|engineers?|team|study|paper|"
    r"published|professors?|co-authors?|co-led|discovery|experiments?|findings?|led by)\b", re.I)
_FINDING = re.compile(
    r"\b(?:discover\w*|find\w*|found|reveal\w*|report\w*|measur\w*|identif\w*|"
    r"develop\w*|demonstrat\w*|published|detect\w*|captured|created|built|timed|"
    r"study|research shows|observed|designed|documented|uncover\w*)\b", re.I)


def domain(url):
    return (urlsplit(url).hostname or "").removeprefix("www.")


def clear_identity(name, text):
    if name != "American University":
        return True
    # Numerous institutions outside the US contain these two words.
    return bool(re.search(r"(?<![\w‐‑–—-])American University(?:'s|’s)?[ ,]+(?:in |of |based in )?"
                          r"Washington,?\s*D\.?\s*C\.?\b|Washington,?\s*D\.?\s*C\.?.{0,18}?"
                          r"(?<![\w‐‑–—-])American University\b",text,re.I))


def supported_participants(row):
    # Recheck stored evidence as well as new rows on every incremental run.
    return [name for name in row.get("research_institutions", [])
            if name in SCHOOLS and clear_identity(name, row.get("summary",""))]


def affiliations(text):
    # Use institutional names or distinctive campus abbreviations in research context.
    names = []
    for name, pattern in _SCHOOLS.items():
        match = pattern.search(text)
        if not match or not clear_identity(name, text):
            continue
        context = text[max(0,match.start()-180):match.end()+180]
        if re.search(r"(?:not (?:involved|part of)|independent (?:expert|commentator)|unaffiliated with)",context,re.I):
            continue
        if _ACTIVITY.search(context) and _FINDING.search(text):
            names.append(name)
    return names


def check_research(row, read, date_fields):
    url = row["url"]
    if domain(url) != domain(row["source_url"]) or urlsplit(url).scheme != "https":
        return False
    article = publisher_page(read(url))
    title, stamp, _, doi = article.article_fields(url)
    if not isinstance(title, str) or not similar(row["title"], clean_title(title,row["source"])):
        return False
    # A conflict with the story itself overrides its feed. Never copy search-index dates.
    if stamp and date_fields(stamp, "美国").get("publication_date") != row["publication_date"]:
        return False
    body = []
    for para in article.paragraphs:
        text = " ".join(para.split())
        if re.match(r"(?:references?:|related (?:stories|articles)|more information:|journal reference:)",text,re.I):
            break
        if len(text) > 40:
            body.append(text)
        if len(body) == 12:
            break
    names = affiliations(" ".join([row["title"], *body])[:4800])
    if not names:
        return False
    row["research_institutions"] = names
    if doi:
        row["research_doi"] = doi.lower()
    if stamp:
        row["date_evidence"] = "publisher_page"
    # Quote only a short lead naming the participating institution.
    for para in body:
        if any(_SCHOOLS[name].search(para) for name in names):
            row["summary"] = para if len(para)<=220 else para[:217]+"…"
            row["summary_kind"] = "source_excerpt"
            break
    return True
