"""Japan Search REST API adapter (covers Naikaku Bunko najda, NDL dignl, NIJL Kokusho nij*, UTokyo, etc.)."""
import time
import requests
from common import USER_AGENT, finalize_record, is_chinese_language_and_author, is_pre_1912, is_tcm_related, normalize_base_title

API_URL = "https://jpsearch.go.jp/api/item/search/jps-cross"

DB_NAME_MAP = {
    "najda": "日本国立公文书馆（内阁文库）",
    "dignl": "日本国立国会图书馆（NDL）",
    "nij19": "日本国文学研究资料馆（国书数据库）",
    "nij16": "日本国文学研究资料馆（国书数据库）",
    "nij21": "日本国文学研究资料馆（国书数据库）",
    "nij11": "日本国文学研究资料馆（国书数据库）",
    "nij15": "日本国文学研究资料馆（国书数据库）",
    "utokyo_da": "日本东京大学图书馆",
    "kyudai": "日本九州大学图书馆",
    "arc_books": "日本立命馆大学ARC古典籍库",
    "THERS_da": "日本东海国立大学机构数字档案",
    "keioobjecthub": "日本庆应义塾大学图书馆",
}

# Strictly target Chinese-authored TCM classical works (汉籍/唐本/和刻汉籍) preserved in Japanese libraries
QUERIES = [
    {"keyword": "本草綱目", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "傷寒論", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "金匱要略", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "千金方", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "黃帝內經", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "外臺秘要", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "景岳全書", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "醫宗金鑒", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "萬病回春", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "醫學入門", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "奇效良方", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "壽世保元", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "丹溪心法", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "證治準繩", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "名醫類案", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "外科正宗", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "瀕湖脈學", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "和劑局方", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "聖濟總錄", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "本草備要", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "本草綱目", "f-db": "dignl", "f-type": "ancdoc", "f-contents": "internet"},
    {"keyword": "傷寒論", "f-db": "dignl", "f-type": "ancdoc", "f-contents": "internet"},
    {"keyword": "千金方", "f-db": "dignl", "f-type": "ancdoc", "f-contents": "internet"},
    {"keyword": "萬病回春", "f-db": "dignl", "f-type": "ancdoc", "f-contents": "internet"},
    {"keyword": "醫學入門", "f-db": "dignl", "f-type": "ancdoc", "f-contents": "internet"},
    {"keyword": "本草拾遺", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "脈經", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "難經", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "素問", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "靈樞", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "儒門事親", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "脾胃論", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "格致餘論", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "世醫得效方", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "普濟方", "f-db": "najda", "f-contents": "internet"},
    {"keyword": "溫病條辨", "f-db": "najda", "f-contents": "internet"},
]


def _parse_item(it):
    common = it.get("common") or {}
    item_id = it.get("id") or common.get("id") or ""
    db_code = common.get("database") or ""
    inst = DB_NAME_MAP.get(db_code, f"日本数字档案（{db_code}）")

    title = (common.get("title") or "").strip()
    contribs = common.get("contributor") or []
    creator_str = "; ".join(str(c) for c in contribs if c)

    temp = common.get("temporal") or {}
    date_orig = ""
    if isinstance(temp, dict):
        date_orig = str(temp.get("label") or "")
        if not date_orig and temp.get("gte"):
            date_orig = f"{temp.get('gte')}–{temp.get('lte', '')}".strip("–")
    elif isinstance(temp, str):
        date_orig = temp

    cats = common.get("category") or []
    subj = "; ".join(str(c) for c in cats if c)
    desc = ""
    if isinstance(common.get("description"), list):
        desc = " ".join(str(x) for x in common["description"])[:300]
    elif isinstance(common.get("description"), str):
        desc = common["description"][:300]

    link_url = common.get("linkUrl") or f"https://jpsearch.go.jp/item/{item_id}"
    thumbs = common.get("thumbnailUrl") or []
    cover_url = thumbs[0] if isinstance(thumbs, list) and thumbs else (thumbs if isinstance(thumbs, str) else "")
    contents_urls = common.get("contentsUrl") or []
    iiif_url = ""
    for u in contents_urls if isinstance(contents_urls, list) else [contents_urls]:
        if isinstance(u, str) and "iiif" in u.lower():
            iiif_url = u
            break
    # NDL & NIJL items often have standard IIIF manifests even when contentsUrl is viewer URL
    if not iiif_url and db_code == "dignl" and item_id.startswith("dignl-"):
        pid = item_id.split("dignl-", 1)[1]
        iiif_url = f"https://dl.ndl.go.jp/api/iiif/{pid}/manifest.json"

    has_full = (common.get("contentsAccess") == "internet") and (bool(contents_urls) or bool(iiif_url) or bool(cover_url))
    has_ocr = (db_code == "dignl")  # NDL Koten OCR text is openly available via NDL Digital Collections

    vtype = "古籍（和刻/汉籍）"
    blob_v = f"{title} {desc}"
    if "写本" in blob_v or "寫本" in blob_v or "抄本" in blob_v:
        vtype = "抄本/写本"
    elif "刊" in blob_v or "刻" in blob_v or "版" in blob_v:
        vtype = "刻本"

    rec = {
        "source_code": "japan_search_jp",
        "external_id": item_id,
        "title_original": title,
        "title_zh": title,
        "creator_original": creator_str,
        "creator_zh": creator_str,
        "holding_institution": inst,
        "country_region": "日本",
        "shelfmark": item_id,
        "date_original": date_orig,
        "version_type": vtype,
        "classification": f"db:{db_code}; {subj}"[:300],
        "condition_note": desc,
        "seals_provenance": "",
        "source_url": link_url,
        "iiif_manifest_url": iiif_url,
        "cover_url": cover_url,
        "fulltext_ocr_url": f"https://dl.ndl.go.jp/pid/{item_id.split('dignl-',1)[1]}" if db_code == "dignl" and "dignl-" in item_id else "",
        "has_full_images": has_full,
        "has_ocr_text": has_ocr,
        "page_canvas_count": None,
        "language_raw": "chi (汉籍/和刻汉籍)",
    }
    return finalize_record(rec, raw_payload=it)


def harvest(limit=30, delay=0.35, max_per_work=1, deep=False):
    seen = set()
    work_counts = {}
    records = []
    raw_items = []
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    per_query_cap = limit if deep else (2 if limit <= 40 else max(4, limit // 10))
    page_size = 50 if deep else 30
    max_pages = 5 if deep else 1

    for q in QUERIES:
        if len(records) >= limit:
            break
        q_added = 0
        for p_idx in range(max_pages):
            if len(records) >= limit or q_added >= per_query_cap:
                break
            params = {**q, "size": page_size, "from": p_idx * page_size}
            try:
                r = requests.get(API_URL, params=params, headers=headers, timeout=25)
                if not r.ok:
                    break
                items = r.json().get("list") or []
            except Exception:
                break
            if not items:
                break
            for it in items:
                iid = it.get("id")
                if not iid or iid in seen:
                    continue
                common = it.get("common") or {}
                title = str(common.get("title") or "")
                if not title:
                    continue
                base = normalize_base_title(title)
                if max_per_work and max_per_work > 0 and base and work_counts.get(base, 0) >= max_per_work:
                    continue
                temp = common.get("temporal") or {}
                date_str = str(temp.get("label") or temp.get("gte") or "") if isinstance(temp, dict) else str(temp)
                if date_str and not is_pre_1912(date_str, title):
                    continue
                if not is_tcm_related(title, str(common.get("category") or ""), str(common.get("description") or "")):
                    continue
                contrib_str = " ".join(str(c) for c in (common.get("contributor") or []))
                if not is_chinese_language_and_author(title, contrib_str, "chi", str(common.get("description") or ""), allow_kanseki=True):
                    continue
                seen.add(iid)
                if base:
                    work_counts[base] = work_counts.get(base, 0) + 1
                records.append(_parse_item(it))
                raw_items.append(it)
                q_added += 1
                if len(records) >= limit or q_added >= per_query_cap:
                    break
            if len(items) < page_size:
                break
            time.sleep(delay)
    return records, raw_items
