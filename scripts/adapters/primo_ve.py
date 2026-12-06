"""Universal Ex Libris Primo VE JSON adapter powering 11 verified global libraries.

Every library below has been live-verified (200 OK application/json) for pre-1912 Chinese-language
(chi) TCM ancient books. Automatically cleans Primo `$$Q` subfield markers and extracts online links.
"""
import re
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

TCM_KEYWORDS = [
    "本草",
    "傷寒",
    "醫方",
    "醫案",
    "內經",
    "金匱",
    "脈訣",
    "千金方",
    "針灸",
    "外科",
    "痘疹",
    "幼科",
    "奇疾",
    "Medicine, Chinese",
]

PRIMO_LIBRARIES = {
    "harvard_us": {
        "name": "美国哈佛大学哈佛燕京图书馆（Harvard-Yenching Library / HOLLIS）",
        "country": "美国",
        "api_url": "https://hollis.harvard.edu/primaws/rest/pub/pnxs",
        "vid": "01HVD_INST:HVD2",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://hollis.harvard.edu/primo-explore/fulldisplay?vid=HVD2&docid=",
    },
    "berkeley_us": {
        "name": "美国加州大学伯克利分校东亚图书馆（UC Berkeley C.V. Starr East Asian Library）",
        "country": "美国",
        "api_url": "https://search.library.berkeley.edu/primaws/rest/pub/pnxs",
        "vid": "01UCS_BER:UCB",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://search.library.berkeley.edu/permalink/01UCS_BER/1thj5n5/",
    },
    "oxford_uk": {
        "name": "英国牛津大学博德利图书馆（Oxford Bodleian Libraries / SOLO）",
        "country": "英国",
        "api_url": "https://solo.bodleian.ox.ac.uk/primaws/rest/pub/pnxs",
        "vid": "44OXF_INST:SOLO",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://solo.bodleian.ox.ac.uk/permalink/44OXF_INST/35n82s/",
    },
    "cambridge_uk": {
        "name": "英国剑桥大学图书馆（Cambridge University Library / iDiscover）",
        "country": "英国",
        "api_url": "https://idiscover.lib.cam.ac.uk/primaws/rest/pub/pnxs",
        "vid": "44CAM_INST:44CAM_PROD",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://idiscover.lib.cam.ac.uk/permalink/f/t9gok8/",
    },
    "leiden_nl": {
        "name": "荷兰莱顿大学汉学研究院图书馆（Leiden University Libraries）",
        "country": "荷兰",
        "api_url": "https://catalogue.leidenuniv.nl/primaws/rest/pub/pnxs",
        "vid": "31UKB_LEU:UBL_V1",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://catalogue.leidenuniv.nl/permalink/31UKB_LEU/18s393l/",
    },
    "toronto_ca": {
        "name": "加拿大多伦多大学郑裕彤东亚图书馆（Univ. of Toronto Cheng Yu Tung East Asian Library）",
        "country": "加拿大",
        "api_url": "https://utoronto.primo.exlibrisgroup.com/primaws/rest/pub/pnxs",
        "vid": "01UTORONTO_INST:UTORONTO",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://utoronto.primo.exlibrisgroup.com/permalink/01UTORONTO_INST/1cbk289/",
    },
    "ubc_ca": {
        "name": "加拿大不列颠哥伦比亚大学亚洲图书馆（UBC Asian Library / 蒲坂藏书）",
        "country": "加拿大",
        "api_url": "https://ubc.primo.exlibrisgroup.com/primaws/rest/pub/pnxs",
        "vid": "01UBC_INST:UBC",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://ubc.primo.exlibrisgroup.com/permalink/01UBC_INST/149b17m/",
    },
    "sydney_au": {
        "name": "澳大利亚悉尼大学善本特藏图书馆（USYD Rare Books & Special Collections）",
        "country": "澳大利亚",
        "api_url": "https://sydney.primo.exlibrisgroup.com/primaws/rest/pub/pnxs",
        "vid": "61USYD_INST:sydney",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://sydney.primo.exlibrisgroup.com/permalink/61USYD_INST/1c0ug48/",
        "require_library_code": "RBSC",
    },
    "anu_au": {
        "name": "澳大利亚国立大学图书馆（Australian National University Library）",
        "country": "澳大利亚",
        "api_url": "https://anu.primo.exlibrisgroup.com/primaws/rest/pub/pnxs",
        "vid": "61ANU_INST:ANU",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://anu.primo.exlibrisgroup.com/permalink/61ANU_INST/1a6091v/",
    },
    "cuhk_hk": {
        "name": "中国香港中文大学图书馆（CUHK Library）",
        "country": "中国香港",
        "api_url": "https://julac-cuhk.primo.exlibrisgroup.com/primaws/rest/pub/pnxs",
        "vid": "852JULAC_CUHK:CUHK",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://julac-cuhk.primo.exlibrisgroup.com/permalink/852JULAC_CUHK/1g9h2e7/",
    },
    "ntu_tw": {
        "name": "中国台湾大学图书馆（National Taiwan University Library）",
        "country": "中国台湾",
        "api_url": "https://ntu.primo.exlibrisgroup.com/primaws/rest/pub/pnxs",
        "vid": "886NTU_INST:886NTU_INST",
        "scope": "MyInstitution",
        "tab": "LibraryCatalog",
        "permalink_prefix": "https://ntu.primo.exlibrisgroup.com/permalink/886NTU_INST/17t295c/",
    },
}

EXTRA_EXCLUDE = ["合信", "製火藥法", "火藥", "金匱玉衡經", "春秋經傳"]


def _clean_primo_val(s):
    if not s:
        return ""
    s = re.sub(r"\$\$[A-Za-z0-9][^$]*", "", str(s))
    return re.sub(r"\s+", " ", s).strip(" .;:/")


def _extract_online_url(doc):
    pnx = doc.get("pnx") or {}
    links = pnx.get("links") or {}
    for key in ("linktorsrc", "openurlfulltext", "backlink"):
        for val in links.get(key) or []:
            m = re.search(r"https?://[^\s$]+", str(val))
            if m:
                u = m.group(0)
                if not any(x in u.lower() for x in ("worldcat", "syndetics", "google.com/books")):
                    return u
    return ""


def _parse_doc(doc, code, cfg, loc):
    pnx = doc.get("pnx") or {}
    ctrl = pnx.get("control") or {}
    disp = pnx.get("display") or {}
    rid = (ctrl.get("recordid") or [""])[0]

    vertitle = _clean_primo_val((disp.get("vertitle") or [""])[0])
    title_rom = _clean_primo_val((disp.get("title") or [""])[0])
    title_orig = vertitle or title_rom
    title_zh = vertitle if any("\u4e00" <= ch <= "\u9fff" for ch in vertitle) else (
        title_rom if any("\u4e00" <= ch <= "\u9fff" for ch in title_rom) else ""
    )

    creators = [_clean_primo_val(c) for c in (disp.get("creator") or disp.get("contributor") or []) if c]
    creator_orig = "; ".join(dict.fromkeys(c for c in creators if c))
    creator_zh = next((c for c in creators if any("\u4e00" <= ch <= "\u9fff" for ch in c)), "")
    if not creator_zh and "/" in vertitle:
        creator_zh = vertitle.split("/", 1)[1].strip(" .")

    date_orig = "; ".join(_clean_primo_val(d) for d in (disp.get("creationdate") or []) if d)
    pubs = "; ".join(_clean_primo_val(p) for p in (disp.get("publisher") or []) if p)
    subjs = "; ".join(_clean_primo_val(s) for s in (disp.get("subject") or []) if s)
    fmt = "; ".join(_clean_primo_val(f) for f in (disp.get("format") or []) if f)
    langs = "; ".join(disp.get("language") or ["chi"])

    subloc = (loc or {}).get("subLocation") or ""
    call_no = (loc or {}).get("callNumber") or ""

    online_url = _extract_online_url(doc)
    has_full = bool(online_url) and any(
        k in online_url.lower() for k in ("iiif", "nrs.harvard.edu", "digital", "hathitrust", "archive.org", "hdl.handle.net", "ark:")
    )

    vtype = "古籍善本"
    blob_v = f"{fmt} {subloc} {title_orig}".lower()
    if "manuscript" in blob_v or "抄本" in blob_v or "寫本" in blob_v:
        vtype = "抄本/写本"
    elif "double leaves" in blob_v or "stringbound" in blob_v or "線裝" in blob_v or "线装" in blob_v:
        vtype = "线装古籍"
    elif "刻本" in blob_v or "刊" in blob_v or "版" in blob_v:
        vtype = "刻本"

    src_url = online_url or (cfg["permalink_prefix"] + rid)
    inst = cfg["name"] + (f" [{subloc}]" if subloc and subloc not in cfg["name"] else "")

    rec = {
        "source_code": code,
        "external_id": rid,
        "title_original": title_orig,
        "title_zh": title_zh,
        "creator_original": creator_orig or creator_zh,
        "creator_zh": creator_zh,
        "holding_institution": inst,
        "country_region": cfg["country"],
        "shelfmark": call_no or rid,
        "date_original": date_orig,
        "version_type": vtype,
        "classification": subjs[:300] or "Chinese Rare/East Asian Medical Books",
        "condition_note": f"{fmt} | {pubs}".strip(" |")[:300],
        "seals_provenance": "",
        "source_url": src_url,
        "iiif_manifest_url": online_url if "iiif" in online_url.lower() else "",
        "cover_url": "",
        "fulltext_ocr_url": "",
        "has_full_images": has_full,
        "has_ocr_text": False,
        "page_canvas_count": None,
        "language_raw": langs or "chi",
    }
    return finalize_record(rec, raw_payload=doc)


def make_harvester(code):
    cfg = PRIMO_LIBRARIES[code]

    def harvest(limit=30, delay=0.35, max_per_work=1, deep=False):
        seen = set()
        work_counts = {}
        records = []
        raw_items = []
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
        req_lib = cfg.get("require_library_code")
        page_size = 50 if deep else 25
        max_pages = 10 if deep else 1

        for kw in TCM_KEYWORDS:
            if len(records) >= limit:
                break
            for page_idx in range(max_pages):
                if len(records) >= limit:
                    break
                params = {
                    "q": f"any,contains,{kw}",
                    "vid": cfg["vid"],
                    "scope": cfg["scope"],
                    "tab": cfg["tab"],
                    "qInclude": "facet_lang,exact,chi",
                    "sort": "date_a",
                    "limit": page_size,
                    "offset": page_idx * page_size,
                }
                try:
                    r = requests.get(cfg["api_url"], params=params, headers=headers, timeout=20)
                    if not r.ok:
                        break
                    docs = r.json().get("docs") or []
                except Exception:
                    break
                if not docs:
                    break
                for doc in docs:
                    deliv = doc.get("delivery") or {}
                    bl = deliv.get("bestlocation") or {}
                    loc = bl
                    if req_lib:
                        matched = bl if bl.get("libraryCode") == req_lib else next(
                            (h for h in (deliv.get("holding") or []) if h.get("libraryCode") == req_lib), None
                        )
                        if not matched:
                            continue
                        loc = matched
                    pnx = doc.get("pnx") or {}
                    rid = ((pnx.get("control") or {}).get("recordid") or [""])[0]
                    if not rid or rid in seen:
                        continue
                    disp = pnx.get("display") or {}
                    title = _clean_primo_val((disp.get("vertitle") or disp.get("title") or [""])[0])
                    if not title or any(ex in title for ex in EXTRA_EXCLUDE):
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
                    if max_per_work and max_per_work > 0 and base and work_counts.get(base, 0) >= max_per_work:
                        continue
                    seen.add(rid)
                    if base:
                        work_counts[base] = work_counts.get(base, 0) + 1
                    records.append(_parse_doc(doc, code, cfg, loc))
                    raw_items.append(doc)
                    if len(records) >= limit:
                        break
                if len(docs) < page_size:
                    break
                time.sleep(delay)
        return records, raw_items

    return harvest
