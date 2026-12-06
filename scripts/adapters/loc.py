"""Library of Congress (US) Chinese Rare Book Collection JSON + IIIF adapter."""
import re
import time
import requests
from common import USER_AGENT, finalize_record, is_pre_1912, is_tcm_related

API_URL = "https://www.loc.gov/books/"

QUERIES = [
    {"q": "yi jia lei", "fa": "partof:chinese rare book collection", "c": 40},
    {"q": "本草", "fa": "language:chinese", "c": 40},
    {"q": "醫", "fa": "partof:chinese rare book collection", "c": 40},
    {"q": "傷寒 OR 脈訣 OR 針灸 OR 痘疹 OR 奇方 OR 怪證", "fa": "language:chinese", "c": 40},
]


def _extract_item(it):
    url = it.get("id") or it.get("url") or ""
    lccn_list = it.get("number_lccn") or []
    ext_id = lccn_list[0] if lccn_list else url.rstrip("/").split("/")[-1]
    title = (it.get("title") or "").strip()
    title_zh = ""
    for alt in (it.get("aka") or []) + (it.get("other_title") or []) + [title]:
        if isinstance(alt, str) and any("\u4e00" <= ch <= "\u9fff" for ch in alt):
            title_zh = alt
            break

    contribs = [c for c in (it.get("contributor") or []) if isinstance(c, str) and "library of congress" not in c.lower()]
    creator_str = "; ".join(contribs[:4])

    date_orig = str(it.get("date") or "")
    subjects = "; ".join(s for s in (it.get("subject") or []) if isinstance(s, str))
    desc = " ".join(d for d in (it.get("description") or []) if isinstance(d, str))[:400]
    langs = "; ".join(l for l in (it.get("language") or []) if isinstance(l, str))

    imgs = [u for u in (it.get("image_url") or []) if isinstance(u, str)]
    cover_url = imgs[0].split("#")[0] if imgs else ""
    has_full = bool(imgs) or bool(it.get("digitized"))
    # LOC IIIF presentation manifest pattern when digitized item URL is /item/<id>/
    iiif_url = ""
    m = re.search(r"/item/([^/]+)/?", url)
    if m and has_full:
        iiif_url = f"https://www.loc.gov/item/{m.group(1)}/manifest.json"

    blob_v = f"{title} {desc} {subjects}".lower()
    if "manuscript" in blob_v or "抄本" in blob_v or "稿本" in blob_v:
        vtype = "抄本/稿本"
    elif "movable type" in blob_v or "活字" in blob_v:
        vtype = "活字本"
    else:
        vtype = "刻本"

    rec = {
        "source_code": "loc_us",
        "external_id": str(ext_id),
        "title_original": title,
        "title_zh": title_zh,
        "creator_original": creator_str,
        "creator_zh": creator_str if any("\u4e00" <= ch <= "\u9fff" for ch in creator_str) else "",
        "holding_institution": "美国国会图书馆（Library of Congress）",
        "country_region": "美国",
        "shelfmark": it.get("shelf_id") or (f"LCCN {lccn_list[0]}" if lccn_list else ""),
        "date_original": date_orig,
        "version_type": vtype,
        "classification": subjects[:300],
        "condition_note": desc[:300],
        "seals_provenance": "",
        "source_url": url,
        "iiif_manifest_url": iiif_url,
        "cover_url": cover_url,
        "fulltext_ocr_url": "",
        "has_full_images": has_full,
        "has_ocr_text": False,
        "page_canvas_count": None,
        "language_raw": langs,
    }
    return finalize_record(rec, raw_payload=it)


def harvest(limit=30, probe_iiif=False, delay=0.6):
    seen = set()
    records = []
    raw_items = []
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    for q in QUERIES:
        if len(records) >= limit:
            break
        page = 1
        while len(records) < limit and page <= 3:
            params = {**q, "fo": "json", "sp": page}
            try:
                r = requests.get(API_URL, params=params, headers=headers, timeout=30)
                if not r.ok:
                    break
                data = r.json()
            except Exception:
                break
            results = data.get("results") or []
            if not results:
                break
            for it in results:
                uid = it.get("id") or ""
                if not uid or uid in seen:
                    continue
                langs = " ".join(it.get("language") or []).lower()
                if "chinese" not in langs and "chi" not in langs:
                    continue
                date_str = str(it.get("date") or "")
                subj = " ".join(it.get("subject") or [])
                desc = " ".join(it.get("description") or [])
                if not is_pre_1912(date_str, f"{subj} {desc}"):
                    continue
                if not is_tcm_related(it.get("title", ""), subj, desc):
                    continue
                seen.add(uid)
                rec = _extract_item(it)
                records.append(rec)
                raw_items.append(it)
                if len(records) >= limit:
                    break
            next_url = (data.get("pagination") or {}).get("next")
            if not next_url:
                break
            page += 1
            time.sleep(delay)
    return records, raw_items
