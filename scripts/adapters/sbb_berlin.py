"""Staatsbibliothek zu Berlin (Germany) OAI-PMH (ostasiatica & ostasiatische.handschriften) + IIIF adapter."""
import re
import time
import xml.etree.ElementTree as ET
import requests
from common import USER_AGENT, finalize_record, is_chinese_language_and_author, is_pre_1912, is_tcm_related, normalize_base_title

OAI_URL = "https://oai.sbb.berlin/"
NS = {
    "oai": "http://www.openarchives.org/OAI/2.0/",
    "dc": "http://purl.org/dc/elements/1.1/",
}

SETS = ["ostasiatica", "ostasiatische.handschriften"]


def _parse_oai_record(rec_el, set_name):
    header = rec_el.find("oai:header", NS)
    oai_id = header.findtext("oai:identifier", "", NS) if header is not None else ""
    titles = [e.text.strip() for e in rec_el.findall(".//dc:title", NS) if e.text and e.text.strip()]
    creators = [e.text.strip() for e in rec_el.findall(".//dc:creator", NS) if e.text and e.text.strip()]
    dates = [e.text.strip() for e in rec_el.findall(".//dc:date", NS) if e.text and e.text.strip()]
    subjects = [e.text.strip() for e in rec_el.findall(".//dc:subject", NS) if e.text and e.text.strip()]
    descs = [e.text.strip() for e in rec_el.findall(".//dc:description", NS) if e.text and e.text.strip()]
    langs = [e.text.strip() for e in rec_el.findall(".//dc:language", NS) if e.text and e.text.strip()]
    idents = [e.text.strip() for e in rec_el.findall(".//dc:identifier", NS) if e.text and e.text.strip()]
    types = [e.text.strip() for e in rec_el.findall(".//dc:type", NS) if e.text and e.text.strip()]

    title_orig = " ; ".join(titles[:2])
    title_zh = next((t for t in titles if any("\u4e00" <= ch <= "\u9fff" for ch in t)), "")
    creator_orig = "; ".join(creators[:4])
    date_orig = "; ".join(dates[:2])
    subj_str = "; ".join(subjects[:8])
    desc_str = " | ".join(descs[:3])[:350]

    ppn = next((i for i in idents if i.startswith("PPN")), "")
    if not ppn:
        m = re.search(r"(PPN\d+)", oai_id)
        ppn = m.group(1) if m else oai_id
    src_url = next((i for i in idents if i.startswith("http")), f"https://digital.staatsbibliothek-berlin.de/werkansicht/?PPN={ppn}")
    iiif_url = f"https://content.staatsbibliothek-berlin.de/dc/{ppn}/manifest" if ppn.startswith("PPN") else ""
    cover_url = f"https://content.staatsbibliothek-berlin.de/dc/{ppn}-00000001/full/300,/0/default.jpg" if ppn.startswith("PPN") else ""

    vtype = "抄本/写本" if "handschriften" in set_name else "刻本/古籍"
    raw_dict = {
        "oai_id": oai_id, "set": set_name, "titles": titles, "creators": creators,
        "dates": dates, "subjects": subjects, "descriptions": descs, "identifiers": idents,
    }
    rec = {
        "source_code": "sbb_berlin_de",
        "external_id": ppn or oai_id,
        "title_original": title_orig,
        "title_zh": title_zh,
        "creator_original": creator_orig,
        "creator_zh": creator_orig if any("\u4e00" <= ch <= "\u9fff" for ch in creator_orig) else "",
        "holding_institution": "德国柏林国家图书馆（Staatsbibliothek zu Berlin）",
        "country_region": "德国",
        "shelfmark": ppn,
        "date_original": date_orig,
        "version_type": vtype,
        "classification": f"set:{set_name}; {subj_str}"[:300],
        "condition_note": desc_str,
        "seals_provenance": "",
        "source_url": src_url,
        "iiif_manifest_url": iiif_url,
        "cover_url": cover_url,
        "fulltext_ocr_url": "",
        "has_full_images": bool(iiif_url),
        "has_ocr_text": False,
        "page_canvas_count": None,
        "language_raw": "; ".join(langs) or "zho",
    }
    return finalize_record(rec, raw_payload=raw_dict), raw_dict


def harvest(limit=30, max_pages_per_set=30, delay=0.3, max_per_work=2, deep=False):
    if deep:
        max_pages_per_set = max(max_pages_per_set, 150)
    seen = set()
    work_counts = {}
    records = []
    raw_items = []
    headers = {"User-Agent": USER_AGENT, "Accept": "application/xml, text/xml"}

    for set_name in SETS:
        if len(records) >= limit:
            break
        token = None
        for page in range(max_pages_per_set):
            if len(records) >= limit:
                break
            params = {"verb": "ListRecords", "resumptionToken": token} if token else {"verb": "ListRecords", "metadataPrefix": "oai_dc", "set": set_name}
            try:
                r = requests.get(OAI_URL, params=params, headers=headers, timeout=25)
                if not r.ok:
                    break
                root = ET.fromstring(r.text)
            except Exception:
                break
            recs = root.findall(".//oai:record", NS)
            if not recs:
                break
            for rec_el in recs:
                header = rec_el.find("oai:header", NS)
                if header is not None and header.attrib.get("status") == "deleted":
                    continue
                titles = " ".join(e.text or "" for e in rec_el.findall(".//dc:title", NS))
                creators = " ".join(e.text or "" for e in rec_el.findall(".//dc:creator", NS))
                subjs = " ".join(e.text or "" for e in rec_el.findall(".//dc:subject", NS))
                descs = " ".join(e.text or "" for e in rec_el.findall(".//dc:description", NS))
                dates = " ".join(e.text or "" for e in rec_el.findall(".//dc:date", NS))
                langs = " ".join(e.text or "" for e in rec_el.findall(".//dc:language", NS))
                if not is_tcm_related(titles, subjs, descs):
                    continue
                if not is_chinese_language_and_author(titles, creators, langs, descs):
                    continue
                if dates and not is_pre_1912(dates, f"{titles} {descs}"):
                    continue
                parsed, raw_d = _parse_oai_record(rec_el, set_name)
                eid = parsed["external_id"]
                if eid in seen:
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
            tok_el = root.find(".//oai:resumptionToken", NS)
            token = tok_el.text.strip() if (tok_el is not None and tok_el.text and tok_el.text.strip()) else None
            if not token:
                break
            time.sleep(delay)
    return records, raw_items
