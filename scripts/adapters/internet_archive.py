"""Internet Archive open digitized Chinese medical ancient books (IIIF + OCR) adapter."""
import time
import requests
from common import USER_AGENT, finalize_record, is_chinese_language_and_author, is_pre_1912, is_tcm_related, normalize_base_title

API_URL = "https://archive.org/advancedsearch.php"

QUERIES = [
    '(title:本草 OR title:傷寒 OR title:醫方 OR title:脈訣 OR title:針灸 OR title:痘疹 OR title:奇疾 OR title:怪證 OR title:奇效良方 OR title:醫宗金鑒 OR title:內經) AND language:(chi OR Chinese) AND mediatype:texts',
    '(subject:"Medicine, Chinese" OR subject:"Materia medica") AND language:(chi OR Chinese) AND mediatype:texts',
]


def _parse_doc(doc):
    ident = doc.get("identifier", "")
    title = doc.get("title", "")
    if isinstance(title, list):
        title = " ; ".join(str(x) for x in title)
    creator = doc.get("creator", "")
    if isinstance(creator, list):
        creator = "; ".join(str(x) for x in creator)
    date_orig = str(doc.get("date") or doc.get("year") or "")
    subj = doc.get("subject", "")
    if isinstance(subj, list):
        subj = "; ".join(str(x) for x in subj)
    desc = doc.get("description", "")
    if isinstance(desc, list):
        desc = " ".join(str(x) for x in desc)
    cols = doc.get("collection", [])
    if isinstance(cols, str):
        cols = [cols]
    col_str = ", ".join(cols[:4])
    langs = doc.get("language", "")
    if isinstance(langs, list):
        langs = "; ".join(str(x) for x in langs)

    # Identify source institution from collection/identifier
    inst = "Internet Archive 开放古籍馆藏"
    country = "美国（国际开放数字库）"
    low_col = (col_str + " " + ident).lower()
    if "harvard" in low_col:
        inst = "美国哈佛大学燕京图书馆（经 Internet Archive 开放）"
        country = "美国"
    elif "princeton" in low_col:
        inst = "美国普林斯顿大学东亚图书馆（经 Internet Archive 开放）"
        country = "美国"
    elif "berkeley" in low_col or "california" in low_col:
        inst = "美国加州大学伯克利分校（经 Internet Archive 开放）"
        country = "美国"
    elif "wellcome" in low_col:
        inst = "英国威康图书馆（经 Internet Archive 开放）"
        country = "英国"
    elif "national-library-china" in low_col or ident.startswith("nlc-"):
        inst = "中国国家图书馆善本数字镜像（Internet Archive 开放）"
        country = "中国/国际镜像"

    title_zh = title if any("\u4e00" <= ch <= "\u9fff" for ch in title) else ""
    rec = {
        "source_code": "internet_archive",
        "external_id": ident,
        "title_original": title,
        "title_zh": title_zh,
        "creator_original": creator,
        "creator_zh": creator if any("\u4e00" <= ch <= "\u9fff" for ch in creator) else "",
        "holding_institution": inst,
        "country_region": country,
        "shelfmark": ident,
        "date_original": date_orig,
        "version_type": "刻本/抄本（数字化全文）",
        "classification": f"{subj} | collections: {col_str}"[:300],
        "condition_note": str(desc)[:300],
        "seals_provenance": "",
        "source_url": f"https://archive.org/details/{ident}",
        "iiif_manifest_url": f"https://iiif.archive.org/iiif/{ident}/manifest.json",
        "cover_url": f"https://archive.org/services/img/{ident}",
        "fulltext_ocr_url": f"https://archive.org/stream/{ident}/{ident}_djvu.txt",
        "has_full_images": True,
        "has_ocr_text": True,
        "page_canvas_count": int(doc["imagecount"]) if str(doc.get("imagecount", "")).isdigit() else None,
        "language_raw": langs or "chi",
    }
    return finalize_record(rec, raw_payload=doc)


def harvest(limit=30, delay=0.4, max_per_work=1, deep=False):
    seen = set()
    work_counts = {}
    records = []
    raw_items = []
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    fl = ["identifier", "title", "creator", "date", "year", "subject", "description", "collection", "language", "imagecount"]
    max_pages = 20 if deep else 6

    for q in QUERIES:
        if len(records) >= limit:
            break
        page = 1
        while len(records) < limit and page <= max_pages:
            params = {"q": q, "fl[]": fl, "rows": 50, "page": page, "output": "json"}
            try:
                r = requests.get(API_URL, params=params, headers=headers, timeout=25)
                if not r.ok:
                    break
                docs = r.json().get("response", {}).get("docs", [])
            except Exception:
                break
            if not docs:
                break
            for doc in docs:
                ident = doc.get("identifier")
                if not ident or ident in seen:
                    continue
                date_str = str(doc.get("date") or doc.get("year") or "")
                title = str(doc.get("title") or "")
                creator = str(doc.get("creator") or "")
                subj = str(doc.get("subject") or "")
                langs = doc.get("language") or ""
                if isinstance(langs, list):
                    langs = "; ".join(str(x) for x in langs)
                base = normalize_base_title(title)
                if max_per_work and max_per_work > 0 and base and work_counts.get(base, 0) >= max_per_work:
                    continue
                if not is_pre_1912(date_str, title):
                    continue
                if not is_tcm_related(title, subj):
                    continue
                if not is_chinese_language_and_author(title, creator, langs, subj):
                    continue
                seen.add(ident)
                if base:
                    work_counts[base] = work_counts.get(base, 0) + 1
                records.append(_parse_doc(doc))
                raw_items.append(doc)
                if len(records) >= limit:
                    break
            page += 1
            time.sleep(delay)
    return records, raw_items
