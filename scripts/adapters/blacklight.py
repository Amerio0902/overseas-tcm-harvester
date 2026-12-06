"""Universal Blacklight JSON adapter powering Columbia, Cornell, and UPenn libraries.

Supports all three Blacklight JSON response flavors:
  - JSON:API (`data[].attributes`) — UPenn, Princeton
  - Classic Solr (`response.docs[]`) — Columbia CLIO
  - Cornell variant (`response.document[]`) — Cornell Wason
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

BLACKLIGHT_LIBRARIES = {
    "columbia_us": {
        "name": "美国哥伦比亚大学东亚图书馆（Columbia C.V. Starr East Asian Library / CLIO）",
        "country": "美国",
        "api_url": "https://clio.columbia.edu/catalog.json",
        "item_prefix": "https://clio.columbia.edu/catalog/",
        "lang_param": ("f[language_facet][]", "Chinese"),
        "format_param": ("f[format][]", "Book"),
        "date_params": {"range[pub_date_sort][begin]": "1000", "range[pub_date_sort][end]": "1911"},
    },
    "cornell_us": {
        "name": "美国康奈尔大学华生东亚图书馆（Cornell Wason Collection）",
        "country": "美国",
        "api_url": "https://catalog.library.cornell.edu/catalog.json",
        "item_prefix": "https://catalog.library.cornell.edu/catalog/",
        "lang_param": ("f[language_facet][]", "Chinese"),
        "format_param": ("f[format][]", "Book"),
        "date_params": {"range[pub_date_facet][begin]": "1000", "range[pub_date_facet][end]": "1911"},
    },
    "upenn_us": {
        "name": "美国宾夕法尼亚大学图书馆（Univ. of Pennsylvania Libraries）",
        "country": "美国",
        "api_url": "https://find.library.upenn.edu/catalog.json",
        "item_prefix": "https://find.library.upenn.edu/catalog/",
        "lang_param": ("f[language_facet][]", "Chinese"),
        "format_param": ("f[format_facet][]", "Book"),
        "date_params": {"range[publication_date_s][begin]": "1000", "range[publication_date_s][end]": "1911"},
    },
}

TCM_QUERIES = ["本草", "傷寒", "醫方", "醫案", "內經", "脈訣", "外科", "痘疹", "Medicine, Chinese"]


def _flat(val):
    if val is None:
        return ""
    if isinstance(val, dict):
        v = (val.get("attributes") or {}).get("value")
        return _flat(v) if v is not None else ""
    if isinstance(val, list):
        return "; ".join(str(x) for x in val if x)
    return str(val)


def _extract_docs(payload):
    if isinstance(payload.get("data"), list):
        return payload["data"], "jsonapi"
    resp = payload.get("response") or {}
    if isinstance(resp.get("docs"), list):
        return resp["docs"], "solr"
    if isinstance(resp.get("document"), list):
        return resp["document"], "cornell"
    return [], "unknown"


def _parse_doc(raw, kind, code, cfg):
    if kind == "jsonapi":
        bid = str(raw.get("id") or "")
        a = raw.get("attributes") or {}
        title_zh = _flat(a.get("title_vern_display") or a.get("title_vern_a"))
        title_rom = _flat(a.get("title_display") or a.get("title"))
        creator = _flat(a.get("author_display") or a.get("creator_a") or a.get("author_facet"))
        date_orig = _flat(a.get("pub_created_display") or a.get("publication_a") or a.get("pub_date_s"))
        subjs = _flat(a.get("subject_facet") or a.get("subject_a"))
        call_no = _flat(a.get("call_number_display") or a.get("call_number_a"))
    else:
        bid = str(raw.get("id") or raw.get("bib_id") or "")
        title_zh = _flat(raw.get("title_vern_display") or raw.get("title_cjk_display") or raw.get("vern_title_display"))
        title_rom = _flat(raw.get("title_display") or raw.get("title_txt") or raw.get("fulltitle_display"))
        creator = _flat(raw.get("author_vern_display") or raw.get("author_display") or raw.get("author_facet"))
        date_orig = _flat(raw.get("full_publisher_display") or raw.get("pub_date_display") or raw.get("pub_year_display") or raw.get("pub_date_txt"))
        subjs = _flat(raw.get("subject_topic_facet") or raw.get("subject_facet"))
        call_no = _flat(raw.get("call_number_txt") or raw.get("call_number_display"))

    title_orig = title_zh or title_rom
    if not title_zh and any("\u4e00" <= ch <= "\u9fff" for ch in title_rom):
        title_zh = title_rom
    creator_zh = creator if any("\u4e00" <= ch <= "\u9fff" for ch in creator) else ""

    rec = {
        "source_code": code,
        "external_id": bid,
        "title_original": title_orig,
        "title_zh": title_zh,
        "creator_original": creator,
        "creator_zh": creator_zh,
        "holding_institution": cfg["name"],
        "country_region": cfg["country"],
        "shelfmark": call_no or bid,
        "date_original": date_orig,
        "version_type": "古籍善本",
        "classification": subjs[:300] or "Chinese Rare/East Asian Medical Books",
        "condition_note": f"Romanized: {title_rom}"[:250] if title_rom and title_rom != title_orig else "",
        "seals_provenance": "",
        "source_url": cfg["item_prefix"] + bid if bid else cfg["api_url"],
        "iiif_manifest_url": "",
        "cover_url": "",
        "fulltext_ocr_url": "",
        "has_full_images": False,
        "has_ocr_text": False,
        "page_canvas_count": None,
        "language_raw": "Chinese",
    }
    return finalize_record(rec, raw_payload=raw)


def make_harvester(code):
    cfg = BLACKLIGHT_LIBRARIES[code]

    def harvest(limit=30, delay=0.4, max_per_work=1, deep=False):
        seen = set()
        work_counts = {}
        records = []
        raw_items = []
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        max_pages = 10 if deep else 1

        for q in TCM_QUERIES:
            if len(records) >= limit:
                break
            for page in range(1, max_pages + 1):
                if len(records) >= limit:
                    break
                params = {
                    "q": q,
                    cfg["lang_param"][0]: cfg["lang_param"][1],
                    cfg["format_param"][0]: cfg["format_param"][1],
                    **cfg["date_params"],
                    "per_page": 25,
                    "page": page,
                }
                try:
                    r = requests.get(cfg["api_url"], params=params, headers=headers, timeout=20)
                    if not r.ok:
                        params2 = {"q": q, cfg["lang_param"][0]: cfg["lang_param"][1], "per_page": 25, "page": page}
                        r = requests.get(cfg["api_url"], params=params2, headers=headers, timeout=20)
                    if not r.ok:
                        break
                    docs, kind = _extract_docs(r.json())
                except Exception:
                    break
                if not docs:
                    break
                for raw in docs:
                    parsed = _parse_doc(raw, kind, code, cfg)
                    bid = parsed["external_id"]
                    if not bid or bid in seen:
                        continue
                    title = parsed["title_original"]
                    if not title:
                        continue
                    if not is_pre_1912(parsed["date_original"], title):
                        continue
                    if not is_tcm_related(title, parsed["classification"], parsed["condition_note"]):
                        continue
                    if not is_chinese_language_and_author(title, parsed["creator_original"], "Chinese", parsed["condition_note"]):
                        continue
                    base = normalize_base_title(title)
                    if max_per_work and max_per_work > 0 and base and work_counts.get(base, 0) >= max_per_work:
                        continue
                    seen.add(bid)
                    if base:
                        work_counts[base] = work_counts.get(base, 0) + 1
                    records.append(parsed)
                    raw_items.append(raw)
                    if len(records) >= limit:
                        break
                if len(docs) < 25:
                    break
                time.sleep(delay)
        return records, raw_items

    return harvest
