"""University of Sydney Library — Rare Books & Special Collections (RBSC) Primo VE JSON adapter.

Uses Ex Libris Primo VE public REST endpoint:
  https://sydney.primo.exlibrisgroup.com/primaws/rest/pub/pnxs
Filters strictly to Rare Books & Special Collections (libraryCode == 'RBSC'),
Chinese language (chi), Chinese authors, pre-1912 TCM ancient books.
"""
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

API_URL = "https://sydney.primo.exlibrisgroup.com/primaws/rest/pub/pnxs"
VID = "61USYD_INST:sydney"

KEYWORDS = [
    "Medicine, Chinese",
    "醫",
    "本草",
    "傷寒",
    "醫案",
    "良方",
    "醫方",
    "千金",
    "內經",
    "素問",
    "金匱",
    "脈訣",
    "幼科",
    "外科",
    "女科",
    "針灸",
    "痘疹",
    "中藏經",
    "勿藥",
    "奇疾",
    "怪疴",
]

# Extra non-Chinese missionary / non-medical exclusions specific to USYD RBSC
USYD_EXCLUDE = ["合信", "製火藥法", "火藥", "金匱玉衡經"]


def _is_rbsc(doc):
    deliv = doc.get("delivery") or {}
    bl = deliv.get("bestlocation") or {}
    if bl.get("libraryCode") == "RBSC":
        return True, bl
    for h in deliv.get("holding") or []:
        if h.get("libraryCode") == "RBSC":
            return True, h
    return False, bl


def _parse_doc(doc, loc):
    pnx = doc.get("pnx") or {}
    ctrl = pnx.get("control") or {}
    disp = pnx.get("display") or {}
    rid = (ctrl.get("recordid") or [""])[0]

    vertitle = (disp.get("vertitle") or [""])[0].strip()
    title_rom = (disp.get("title") or [""])[0].strip()
    title_orig = vertitle or title_rom
    title_zh = vertitle if any("\u4e00" <= ch <= "\u9fff" for ch in vertitle) else ""

    creators = disp.get("creator") or disp.get("contributor") or []
    creator_orig = "; ".join(str(c) for c in creators if c)
    creator_zh = next((str(c) for c in creators if any("\u4e00" <= ch <= "\u9fff" for ch in str(c))), "")
    if not creator_zh and "/" in vertitle:
        creator_zh = vertitle.split("/", 1)[1].strip(" .")

    date_orig = "; ".join(disp.get("creationdate") or [])
    pubs = "; ".join(disp.get("publisher") or [])
    subjs = "; ".join(disp.get("subject") or [])
    fmt = "; ".join(disp.get("format") or [])
    langs = "; ".join(disp.get("language") or ["chi"])

    subloc = loc.get("subLocation") or "Rare Books & Special Collections"
    call_no = loc.get("callNumber") or ""

    vtype = "线装古籍" if ("double leaves" in fmt.lower() or "Stringbound" in subloc) else "善本古籍"
    src_url = f"https://sydney.primo.exlibrisgroup.com/permalink/61USYD_INST/1c0ug48/{rid}"

    rec = {
        "source_code": "sydney_au",
        "external_id": rid,
        "title_original": title_orig,
        "title_zh": title_zh,
        "creator_original": creator_orig or creator_zh,
        "creator_zh": creator_zh,
        "holding_institution": f"澳大利亚悉尼大学善本特藏图书馆（USYD RBSC - {subloc}）",
        "country_region": "澳大利亚",
        "shelfmark": call_no or rid,
        "date_original": date_orig,
        "version_type": vtype,
        "classification": subjs[:300] or "East Asian Rare Books (RBSC)",
        "condition_note": f"{fmt} | {pubs}".strip(" |")[:300],
        "seals_provenance": "",
        "source_url": src_url,
        "iiif_manifest_url": "",
        "cover_url": "",
        "fulltext_ocr_url": "",
        "has_full_images": False,
        "has_ocr_text": False,
        "page_canvas_count": None,
        "language_raw": langs or "chi",
    }
    return finalize_record(rec, raw_payload=doc)


def harvest(limit=30, delay=0.35, max_per_work=1):
    seen = set()
    work_counts = {}
    records = []
    raw_items = []
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    for kw in KEYWORDS:
        if len(records) >= limit:
            break
        params = {
            "q": f"any,contains,{kw}",
            "vid": VID,
            "scope": "MyInstitution",
            "tab": "LibraryCatalog",
            "qInclude": "facet_lang,exact,chi",
            "sort": "date_a",
            "limit": 30,
            "offset": 0,
        }
        try:
            r = requests.get(API_URL, params=params, headers=headers, timeout=20)
            if not r.ok:
                continue
            docs = r.json().get("docs") or []
        except Exception:
            continue
        for doc in docs:
            is_rbsc, loc = _is_rbsc(doc)
            if not is_rbsc:
                continue
            pnx = doc.get("pnx") or {}
            rid = ((pnx.get("control") or {}).get("recordid") or [""])[0]
            if not rid or rid in seen:
                continue
            disp = pnx.get("display") or {}
            title = (disp.get("vertitle") or disp.get("title") or [""])[0].strip()
            if not title or any(ex in title for ex in USYD_EXCLUDE):
                continue
            date_str = " ".join(disp.get("creationdate") or [])
            subjs = " ".join(disp.get("subject") or [])
            creator = " ".join(disp.get("creator") or [])
            langs = "; ".join(disp.get("language") or ["chi"])
            if not is_pre_1912(date_str, title):
                continue
            if not is_tcm_related(title, subjs, ""):
                continue
            if not is_chinese_language_and_author(title, creator, langs, subjs):
                continue
            base = normalize_base_title(title)
            if base and work_counts.get(base, 0) >= max_per_work:
                continue
            seen.add(rid)
            if base:
                work_counts[base] = work_counts.get(base, 0) + 1
            records.append(_parse_doc(doc, loc))
            raw_items.append(doc)
            if len(records) >= limit:
                break
        time.sleep(delay)
    return records, raw_items
