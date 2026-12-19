import html,re
def extract(item,title,publisher):
    for tag in ("{http://purl.org/rss/1.0/modules/content/}encoded","{http://www.w3.org/2005/Atom}summary","{http://www.w3.org/2005/Atom}content","summary","description"):
        raw=item.findtext(tag) or ""
        if re.search(r"<(?:ol|ul)\b|news\.google\.com/rss/articles",raw,re.I):continue
        t=html.unescape(re.sub(r"<[^>]+>"," ",raw))
        t=re.sub(r"\s+"," ",t).strip()
        t=re.sub(r"^"+re.escape(title)+r"\s*[-–—:：]?\s*","",t,flags=re.I)
        if publisher and t.casefold().endswith(publisher.casefold()):t=t[:-len(publisher)].strip(" -–—")
        if len(t)<(35 if re.search(r"[\u4e00-\u9fff]",t) else 65) or t.casefold().startswith(("请阅读原文","read more","click here")):continue
        if len(t)>240:
            cut=max(t.rfind(c,0,240) for c in "。！？.!?")
            t=t[:cut+1] if cut>=90 else t[:237]+"…"
        return t
    return ""
