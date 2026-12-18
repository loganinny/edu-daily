import html,re
def extract(item,title,publisher):
    for tag in ("{http://purl.org/rss/1.0/modules/content/}encoded","summary","description"):
        raw=item.findtext(tag) or ""
        t=html.unescape(re.sub(r"<[^>]+>"," ",raw))
        t=re.sub(r"\s+"," ",t).strip()
        if len(t)<80 or title.casefold() in t.casefold() or t.casefold().startswith("请阅读原文"):continue
        return t[:240]
    return ""
