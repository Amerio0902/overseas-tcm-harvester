"""Princeton University Library (Gest East Asian Library) Blacklight JSON API adapter.

Discovered via the Blacklight `.json` convention:
  https://catalog.princeton.edu/catalog.json?f[language_facet][]=Chinese&f[format][]=Book
Filters strictly to pre-1912 Chinese-language, Chinese-authored TCM ancient books.
"""
import json
import time
import requests
from common import (
    USER_AGENT,
    finalize_record,
    is_chinese_language_and_author,
    is_pre_1912,
    is_tcm_related,
    normalize_base_title,
)

API_URL = "https://catalog.princeton.edu/catalog.json"

QUERIES = [
    {"q": "Medicine, Chinese", "f[language_facet][]": "Chinese", "f[format][]": "Book", "f[access_facet][]": "Online", "range[pub_date_start_sort][begin]": "1000", "range[pub_date_start_sort][end]": "1911"},
    {"q": "本草", "f[language_facet][]": "Chinese", "f[format][]": "Book", "range[pub_date_start_sort][begin]": "1000", "range[pub_date_start_sort][end]": "1911"},
    {"q": "傷寒", "f[language_facet][]": "Chinese", "f[format][]": "Book", "range[pub_date_start_sort][begin]": "1000", "range[pub_date_start_sort][end]": "1911"},
    {"q": "醫方", "f[language_facet][]": "Chinese", "f[format][]": "Book", "range[pub_date_start_sort][begin]": "1000", "range[pub_date_start_sort][end]": "1911"},
    {"q": "脈訣", "f[language_facet][]": "Chinese", "f[format][]": "Book", "range[pub_date_start_sort][begin]": "1000", "range[pub_date_start_sort][end]": "1911"},
    {"q": "奇疾 OR 怪證 OR 痘疹 OR 醫案", "f[language_facet][]": "Chinese", "f[format][]": "Book", "range[pub_date_start_sort][begin]": "1000", "range[pub_date_start_sort][end]": "1911"},
    {"q": "Medicine, Chinese", "f[language_facet][]": "Chinese", "f[format][]": "Book", "range[pub_date_start_sort][begin]": "1000", "range[pub_date_start_sort][end]": "1911"},
]


def _attr_val(attrs, key):
    obj = attrs.get(key)
    if isinstance(obj, dict):
        v = (obj.get("attributes") or {}).get("value")
        return v
    return obj


def _to_str(val):
    if val is None:
        return ""
    if isinstance(val, list):
        return "; ".join(str(x) for x in val if x)
    return str(val)


def _extract_online_url(attrs):
    elec = _attr_val(attrs, "electronic_access_1display")
    if isinstance(elec, str):
        try:
            elec = json.loads(elec)
        except Exception:
            elec = {}
    if isinstance(elec, dict):
        for url in elec.keys():
            if isinstance(url, str) and url.startswith("http"):
                return url
    return ""


def _extract_shelfmark(attrs):
    hold = _attr_val(attrs, "holdings_1display")
    if isinstance(hold, str):
        try:
            hold = json.loads(hold)
        except Exception:
            hold = {}
    if isinstance(hold, dict):
        for _, info in hold.items():
            if isinstance(info, dict) and info.get("call_number"):
                return str(info["call_number"])
    return ""


def _parse_item(item):
    bid = str(item.get("id") or "")
    attrs = item.get("attributes") or {}

    title_vern = _to_str(_attr_val(attrs, "title_vern_display")).strip()
    title_rom = _to_str(_attr_val(attrs, "title_display") or attrs.get("title")).strip()
    title_orig = title_vern or title_rom
    title_zh = title_vern if any("\u4e00" <= ch <= "\u9fff" for ch in title_vern) else ""

    auth_list = _attr_val(attrs, "author_display") or []
    if isinstance(auth_list, str):
        auth_list = [auth_list]
    creator_orig = "; ".join(str(a) for a in auth_list if a)
    creator_zh = next((str(a) for a in auth_list if any("\u4e00" <= ch <= "\u9fff" for ch in str(a))), "")

    pub_list = _attr_val(attrs, "pub_created_display") or []
    date_orig = _to_str(pub_list)

    online_url = _extract_online_url(attrs)
    iiif_url = ""
    has_full = False
    if online_url:
        # Princeton Figgy / HathiTrust / PUL digital links
        if "dpul.princeton.edu" in online_url or "figgy.princeton.edu" in online_url or "ark:/88435" in online_url or "catalog.hathitrust.org" in online_url:
            has_full = True
            if "figgy.princeton.edu" in online_url and "/manifest" in online_url:
                iiif_url = online_url

    vtype = "古籍善本"
    blob_v = f"{title_orig} {date_orig}".lower()
    if "microform" in blob_v:
        vtype = "古籍微缩胶卷/影印"
    elif "抄本" in blob_v or "寫本" in blob_v or "manuscript" in blob_v:
        vtype = "抄本/写本"
    elif "刻本" in blob_v or "刊" in blob_v or "版" in blob_v or "清" in blob_v or "明" in blob_v:
        vtype = "刻本"

    rec = {
        "source_code": "princeton_us",
        "external_id": bid,
        "title_original": title_orig,
        "title_zh": title_zh,
        "creator_original": creator_orig,
        "creator_zh": creator_zh,
        "holding_institution": "美国普林斯顿大学葛思德东亚图书馆（Princeton Gest Library）",
        "country_region": "美国",
        "shelfmark": _extract_shelfmark(attrs) or bid,
        "date_original": date_orig,
        "version_type": vtype,
        "classification": "Chinese Rare/East Asian Medical Books",
        "condition_note": f"Romanized: {title_rom}"[:250] if title_rom and title_rom != title_orig else "",
        "seals_provenance": "",
        "source_url": online_url or f"https://catalog.princeton.edu/catalog/{bid}",
        "iiif_manifest_url": iiif_url,
        "cover_url": "",
        "fulltext_ocr_url": "",
        "has_full_images": has_full,
        "has_ocr_text": False,
        "page_canvas_count": None,
        "language_raw": "Chinese",
    }
    return finalize_record(rec, raw_payload=item)


def harvest(limit=30, delay=0.4, max_per_work=1, deep=False):
    seen = set()
    work_counts = {}
    records = []
    raw_items = []
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    max_pages = 15 if deep else 4

    for q in QUERIES:
        if len(records) >= limit:
            break
        for page in range(1, max_pages + 1):
            if len(records) >= limit:
                break
            params = {**q, "per_page": 25, "page": page}
            try:
                r = requests.get(API_URL, params=params, headers=headers, timeout=25)
                if not r.ok:
                    break
                items = r.json().get("data") or []
            except Exception:
                break
            if not items:
                break
            for item in items:
                bid = str(item.get("id") or "")
                if not bid or bid in seen:
                    continue
                attrs = item.get("attributes") or {}
                title_vern = _to_str(_attr_val(attrs, "title_vern_display")).strip()
                title_rom = _to_str(_attr_val(attrs, "title_display") or attrs.get("title")).strip()
                title = title_vern or title_rom
                if not title:
                    continue
                date_str = _to_str(_attr_val(attrs, "pub_created_display"))
                creator = _to_str(_attr_val(attrs, "author_display"))
                if not is_pre_1912(date_str, title):
                    continue
                if not is_tcm_related(title, title_rom, date_str):
                    continue
                if not is_chinese_language_and_author(title, creator, "Chinese", date_str):
                    continue
                base = normalize_base_title(title)
                if max_per_work and max_per_work > 0 and base and work_counts.get(base, 0) >= max_per_work:
                    continue
                seen.add(bid)
                if base:
                    work_counts[base] = work_counts.get(base, 0) + 1
                records.append(_parse_item(item))
                raw_items.append(item)
                if len(records) >= limit:
                    break
            time.sleep(delay)
    return records, raw_items
