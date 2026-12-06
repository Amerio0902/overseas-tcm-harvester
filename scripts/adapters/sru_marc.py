"""Universal SRU + MARCXML adapter powering BSB Munich (Germany) and ONB Vienna (Austria).

Parses MARC21 XML (`008` language & year, `245`/`880` vernacular Chinese title & author,
`260`/`264` imprint, `856$u` MDZ/IIIF/ABO digital links) with strict pre-1912 Chinese TCM filtering.
"""
import re
import time
import xml.etree.ElementTree as ET
import requests
from common import (
    USER_AGENT,
    finalize_record,
    is_chinese_language_and_author,
    is_pre_1912,
    is_tcm_related,
    normalize_base_title,
)

SRU_LIBRARIES = {
    "bsb_munich_de": {
        "name": "德国巴伐利亚州立图书馆（Bayerische Staatsbibliothek München / MDZ）",
        "country": "德国",
        "api_url": "http://bvbr.bib-bvb.de:5661/bvb01sru",
        "version": "1.1",
        "queries": [
            '"Bencao gangmu"',
            '"Shanghan lun"',
            '"Yizong jinjian"',
            "bencao",
            '"Maijue"',
        ],
        "item_prefix": "https://opacplus.bsb-muenchen.de/title/",
    },
    "onb_at": {
        "name": "奥地利国家图书馆（Österreichische Nationalbibliothek / ONB）",
        "country": "奥地利",
        "api_url": "https://obv-at-oenb.alma.exlibrisgroup.com/view/sru/43ACC_ONB",
        "version": "1.2",
        "queries": [
            "alma.language=chi and alma.all_for_ui=本草",
            "alma.language=chi and alma.all_for_ui=醫",
            "alma.language=chi and alma.all_for_ui=傷寒",
            "alma.language=chi and alma.all_for_ui=脈",
            "alma.language=chi and alma.all_for_ui=針灸",
            "alma.language=chi and alma.all_for_ui=方",
        ],
        "item_prefix": "https://search.onb.ac.at/permalink/f/sb7jdf/",
    },
}

# Exclude Joseon Korean classical-Chinese works like Dongyi baojian (Heo Jun) to keep strictly Chinese authors
SRU_EXTRA_EXCLUDE = ["許浚", "Heo, Jun", "東醫寶鑑", "Dongyi baojian"]


def _get_subfields(df):
    return {s.attrib.get("code", ""): (s.text or "").strip() for s in df if s.tag.endswith("subfield") and s.text}


def _parse_marc_record(rec_el, code, cfg):
    f001, f008 = "", ""
    title_245, title_880 = "", ""
    creator_100, creator_880 = "", ""
    imprint_260, imprint_880 = "", ""
    subjects, urls, call_no = [], [], ""

    for el in rec_el:
        if el.tag.endswith("controlfield"):
            tag = el.attrib.get("tag")
            if tag == "001":
                f001 = (el.text or "").strip()
            elif tag == "008":
                f008 = el.text or ""
        elif el.tag.endswith("datafield"):
            tag = el.attrib.get("tag")
            subs = _get_subfields(el)
            joined = " ".join(v for k, v in subs.items() if k != "6").strip()
            if tag == "245":
                title_245 = joined
            elif tag in ("100", "700") and not creator_100:
                creator_100 = joined
            elif tag in ("260", "264") and not imprint_260:
                imprint_260 = joined
            elif tag == "650":
                subjects.append(joined)
            elif tag in ("090", "852") and not call_no:
                call_no = subs.get("a") or subs.get("h") or joined
            elif tag == "856":
                u = subs.get("u", "")
                if u.startswith("http"):
                    urls.append(u)
            elif tag == "880":
                link = subs.get("6", "")
                if link.startswith("245") and not title_880:
                    title_880 = joined
                elif link.startswith(("100", "700")) and not creator_880:
                    creator_880 = joined
                elif link.startswith(("260", "264")) and not imprint_880:
                    imprint_880 = joined

    lang_008 = f008[35:38].strip().lower() if len(f008) >= 38 else ""
    year_008 = f008[7:11].strip() if len(f008) >= 11 else ""
    date_orig = imprint_880 or imprint_260 or (year_008 if year_008.isdigit() else "")
    if year_008.isdigit() and year_008 not in date_orig:
        date_orig = f"{date_orig} [{year_008}]".strip()

    title_orig = title_880 or title_245
    title_zh = title_880 if any("\u4e00" <= ch <= "\u9fff" for ch in title_880) else (
        title_245 if any("\u4e00" <= ch <= "\u9fff" for ch in title_245) else ""
    )
    creator_orig = creator_880 or creator_100
    creator_zh = creator_880 if any("\u4e00" <= ch <= "\u9fff" for ch in creator_880) else ""

    # Detect MDZ / BSB IIIF or ONB ABO full-image links
    online_url = urls[0] if urls else ""
    iiif_url = ""
    has_full = False
    for u in urls:
        m_bsb = re.search(r"(bsb\d{6,})", u)
        if m_bsb:
            bsb_id = m_bsb.group(1)
            iiif_url = f"https://api.digitale-sammlungen.de/iiif/presentation/v2/{bsb_id}/manifest"
            online_url = f"https://www.digitale-sammlungen.de/en/view/{bsb_id}"
            has_full = True
            break
        if "data.onb.ac.at/abo" in u.lower() or "onb.digital" in u.lower() or "digitale-sammlungen.de" in u.lower() or "mdz-nbn" in u.lower():
            online_url = u
            has_full = True

    rec = {
        "source_code": code,
        "external_id": f001 or normalize_base_title(title_orig),
        "title_original": title_orig,
        "title_zh": title_zh,
        "creator_original": creator_orig,
        "creator_zh": creator_zh,
        "holding_institution": cfg["name"],
        "country_region": cfg["country"],
        "shelfmark": call_no or f001,
        "date_original": date_orig,
        "version_type": "刻本/古籍" if has_full else "古籍善本",
        "classification": "; ".join(subjects[:6])[:300] or "Chinese Rare/East Asian Medical Books",
        "condition_note": f"Romanized: {title_245}"[:250] if title_245 and title_245 != title_orig else "",
        "seals_provenance": "",
        "source_url": online_url or (cfg["item_prefix"] + f001 if f001 else cfg["api_url"]),
        "iiif_manifest_url": iiif_url,
        "cover_url": "",
        "fulltext_ocr_url": "",
        "has_full_images": has_full,
        "has_ocr_text": False,
        "page_canvas_count": None,
        "language_raw": lang_008 or "chi",
    }
    raw_d = {"id": f001, "008": f008, "title_245": title_245, "title_880": title_880, "creator": creator_orig, "date": date_orig, "urls": urls}
    return finalize_record(rec, raw_payload=raw_d), raw_d


def make_harvester(code):
    cfg = SRU_LIBRARIES[code]

    def harvest(limit=30, delay=0.4, max_per_work=1, deep=False):
        seen = set()
        work_counts = {}
        records = []
        raw_items = []
        headers = {"User-Agent": USER_AGENT, "Accept": "application/xml, text/xml"}
        page_size = 25 if deep else 15
        max_pages = 5 if deep else 1

        for q in cfg["queries"]:
            if len(records) >= limit:
                break
            for p_idx in range(max_pages):
                if len(records) >= limit:
                    break
                params = {
                    "version": cfg["version"],
                    "operation": "searchRetrieve",
                    "query": q,
                    "recordSchema": "marcxml",
                    "maximumRecords": page_size,
                    "startRecord": p_idx * page_size + 1,
                }
                try:
                    r = requests.get(cfg["api_url"], params=params, headers=headers, timeout=15)
                    if not r.ok:
                        break
                    root = ET.fromstring(r.text)
                except Exception:
                    break
                marc_recs = [e for e in root.iter() if e.tag.endswith("}record") and any(c.tag.endswith("datafield") for c in e)]
                if not marc_recs:
                    break
                for rec_el in marc_recs:
                    parsed, raw_d = _parse_marc_record(rec_el, code, cfg)
                    eid = parsed["external_id"]
                    if not eid or eid in seen:
                        continue
                    blob_ex = f"{parsed['title_original']} {parsed['creator_original']}"
                    if any(ex in blob_ex for ex in SRU_EXTRA_EXCLUDE):
                        continue
                    if not is_pre_1912(parsed["date_original"], parsed["title_original"]):
                        continue
                    if not is_tcm_related(parsed["title_original"], parsed["classification"], parsed["condition_note"]):
                        continue
                    if not is_chinese_language_and_author(parsed["title_original"], parsed["creator_original"], parsed["language_raw"], parsed["condition_note"]):
                        continue
                    base = normalize_base_title(parsed["title_original"])
                    if max_per_work and max_per_work > 0 and base and work_counts.get(base, 0) >= max_per_work:
                        continue
                    seen.add(eid)
                    if base:
                        work_counts[base] = work_counts.get(base, 0) + 1
                    records.append(parsed)
                    raw_items.append(raw_d)
                    if len(records) >= limit:
                        break
                if len(marc_recs) < page_size:
                    break
                time.sleep(delay)
        return records, raw_items

    return harvest
