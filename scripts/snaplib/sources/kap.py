"""KAP (Public Disclosure Platform, kap.org.tr; no key): recent disclosures and the
expected-disclosure calendar for a BIST company. Read from KAP's public web pages."""
import json
import re
from datetime import datetime, timedelta

from .. import http

NAME = "KAP"
HDR = {"Accept-Language": "tr", "Referer": "https://www.kap.org.tr/tr/bist-sirketler"}

_OID_RE = re.compile(
    r'\\"mkkMemberOid\\":\\"([^\\"]+)\\",\\"kapMemberTitle\\":\\"[^\\"]+\\",'
    r'\\"relatedMemberTitle\\":\\"[^\\"]*\\",\\"stockCode\\":\\"([^\\"]+)\\"')
# Fields of one disclosure sit close together; the bounded gaps stop a match from
# pairing one record's date with another record's title.
_DISC_RE = re.compile(
    r'publishDate\\":\\"([^\\"]+)\\".{0,400}?disclosureIndex\\":(\d+).{0,800}?title\\":\\"(.*?)\\"', re.S)


def parse_oid_map(html):
    out = {}
    for oid, codes in _OID_RE.findall(html):
        for c in codes.split(","):
            if c.strip():
                out[c.strip().upper()] = oid
    return out


def member_oid(sym):
    html = http.request("https://www.kap.org.tr/tr/bist-sirketler", headers=HDR, ttl=http.TTL_STATIC)
    return parse_oid_map(html).get(sym.upper())


def parse_disclosures(html, limit):
    seen, out = set(), []
    for date, idx, title in _DISC_RE.findall(html):
        if idx in seen:
            continue
        seen.add(idx)
        try:
            title = json.loads('"' + title + '"')
        except ValueError:
            pass
        out.append({"date": date, "title": title,
                    "url": f"https://www.kap.org.tr/tr/Bildirim/{idx}"})
        if len(out) >= limit:
            break
    return out


def fetch(sym, limit=8):
    oid = member_oid(sym)
    if not oid:
        raise http.FetchError(f"KAP: company {sym} not found")
    result = {"source": NAME, "recent": [], "upcoming": [],
              "url": f"https://www.kap.org.tr/tr/bildirim-sorgu-sonuc?member={oid}"}
    html = http.request(result["url"], headers=HDR, ttl=http.TTL_QUOTE)
    result["recent"] = parse_disclosures(html, limit)
    try:
        now = datetime.now()
        cal = http.post_json(
            "https://kap.org.tr/tr/api/expected-disclosure-inquiry/company",
            {"startDate": now.strftime("%Y-%m-%d"),
             "endDate": (now + timedelta(days=180)).strftime("%Y-%m-%d"),
             "memberTypes": ["IGS"], "mkkMemberOidList": [oid], "disclosureClass": "",
             "subjects": [], "mainSector": "", "sector": "", "subSector": "", "market": "",
             "index": "", "year": "", "term": "", "ruleType": ""},
            headers={"Origin": "https://kap.org.tr",
                     "Referer": "https://kap.org.tr/tr/beklenen-bildirim-sorgu"},
            ttl=http.TTL_DAILY)
        for it in (cal if isinstance(cal, list) else [])[:6]:
            result["upcoming"].append({
                "window_start": it.get("startDate"), "window_end": it.get("endDate"),
                "subject": it.get("subject"), "period": it.get("ruleTypeTerm"),
                "year": it.get("year")})
    except http.FetchError:
        pass  # calendar is optional
    return result
