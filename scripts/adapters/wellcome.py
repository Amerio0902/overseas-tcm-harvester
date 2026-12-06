"""Wellcome Collection (UK) Catalogue API v2 + IIIF adapter."""
import time
import requests
from common import (
    USER_AGENT, finalize_record, is_chinese_language_and_author, is_pre_1912, is_tcm_related, normalize_base_title, probe_iiif_manifest,
)

API_URL = "https://api.wellcomecollection.org/catalogue/v2/works"

# Strictly Chinese-language (languages=chi) books & manuscripts only
QUERIES = [
    {"languages": "chi", "workType": "a,h", "production.dates.to": "1911-12-31"},
    {"languages": "chi", "workType": "a,h", "query": "zhuan"},
    {"languages": "chi", "workType": "a,h", "query": "bian"},
    {"languages": "chi", "workType": "a,h", "query": "juan"},
]


def _extract_iiif_and_cover(work):
    iiif_url = ""
    cover_url = ""
    has_full = False
    th = work.get("thumbnail")
    if isinstance(th, dict):
        cover_url = th.get("url", "")
    for item in work.get("items", []) or []:
        for loc in item.get("locations", []) or []:
            lt = (loc.get("locationType") or {}).get("id", "")
            u = loc.get("url", "")
            if lt == "iiif-presentation" or "iiif" in u.lower():
                iiif_url = u
                has_full = True
                break
        if iiif_url:
            break
    return iiif_url, cover_url, has_full


def _extract_shelfmark(work):
    for item in work.get("items", []) or []:
        for loc in item.get("locations", []) or []:
            sm = loc.get("shelfmark")
            if sm:
                return sm
    return ""


def _parse_work(work, probe_iiif=False):
    wid = work.get("id", "")
    title = (work.get("title") or "").strip()
    alt_titles = [t for t in (work.get("alternativeTitles") or []) if isinstance(t, str)]
    title_zh = ""
    # Prefer CJK title if present in title or alternativeTitles
    for cand in [title] + alt_titles:
        if any("\u4e00" <= ch <= "\u9fff" for ch in cand):
            title_zh = cand
            break

    creators = []
    for c in work.get("contributors", []) or []:
        lbl = (c.get("agent") or {}).get("label", "")
        if lbl:
            creators.append(lbl)
    creator_str = "; ".join(dict.fromkeys(creators))

    prod_dates = []
    prod_places = []
    for p in work.get("production", []) or []:
        for d in p.get("dates", []) or []:
            if d.get("label"):
                prod_dates.append(d["label"])
        if p.get("label"):
            prod_places.append(p["label"])
    date_orig = "; ".join(dict.fromkeys(prod_dates)) or "; ".join(prod_places[:1])

    subjects = "; ".join(s.get("label", "") for s in (work.get("subjects") or []) if s.get("label"))
    phys = work.get("physicalDescription") or ""
    notes = " ".join(
        " ".join(n.get("contents", [])) for n in (work.get("notes") or []) if isinstance(n, dict)
    )[:500]
    work_type = (work.get("workType") or {}).get("label", "")
    langs = "; ".join(l.get("label", "") for l in (work.get("languages") or []) if l.get("label"))

    # Infer version_type
    blob_v = f"{work_type} {phys} {notes}".lower()
    if "manuscript" in blob_v or "抄本" in blob_v or "寫本" in blob_v:
        vtype = "抄本/写本"
    elif "woodblock" in blob_v or "xylograph" in blob_v or "刻本" in blob_v or "刊本" in blob_v:
        vtype = "刻本"
    elif "lithograph" in blob_v or "石印" in blob_v:
        vtype = "石印本"
    elif work_type:
        vtype = work_type
    else:
        vtype = ""

    iiif_url, cover_url, has_full = _extract_iiif_and_cover(work)
    canvas_count, has_ocr = None, False
    if probe_iiif and iiif_url:
        canvas_count, has_ocr, th2 = probe_iiif_manifest(iiif_url)
        if not cover_url and th2:
            cover_url = th2

    rec = {
        "source_code": "wellcome_uk",
        "external_id": wid,
        "title_original": title,
        "title_zh": title_zh,
        "creator_original": creator_str,
        "creator_zh": creator_str if any("\u4e00" <= ch <= "\u9fff" for ch in creator_str) else "",
        "holding_institution": "英国威康图书馆（Wellcome Collection）",
        "country_region": "英国",
        "shelfmark": _extract_shelfmark(work),
        "date_original": date_orig,
        "version_type": vtype,
        "classification": subjects[:300],
        "condition_note": (phys + (" | " + notes[:200] if notes else "")).strip(" |"),
        "seals_provenance": "",
        "source_url": f"https://wellcomecollection.org/works/{wid}",
        "iiif_manifest_url": iiif_url,
        "cover_url": cover_url,
        "fulltext_ocr_url": "",
        "has_full_images": has_full,
        "has_ocr_text": has_ocr,
        "page_canvas_count": canvas_count,
        "language_raw": langs,
    }
    return finalize_record(rec, raw_payload=work)


def harvest(limit=30, probe_iiif=False, delay=0.35, max_per_work=1):
    seen = set()
    work_counts = {}
    records = []
    raw_items = []
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    for q in QUERIES:
        if len(records) >= limit:
            break
        page = 1
        while len(records) < limit and page <= 8:
            params = {
                **q,
                "include": "items,subjects,notes,production,contributors,languages,identifiers",
                "pageSize": 25,
                "page": page,
            }
            r = requests.get(API_URL, params=params, headers=headers, timeout=25)
            if not r.ok:
                break
            data = r.json()
            results = data.get("results", [])
            if not results:
                break
            for w in results:
                wid = w.get("id")
                if not wid or wid in seen:
                    continue
                # Filter out standalone paintings/prints unless medical book/manuscript
                wt = ((w.get("workType") or {}).get("id") or "").lower()
                if wt in ("k", "q", "v"):  # pictures/objects/films
                    continue
                date_blob = " ".join(
                    d.get("label", "") for p in (w.get("production") or []) for d in (p.get("dates") or [])
                )
                extra = f"{w.get('physicalDescription','')} {w.get('title','')}"
                if not is_pre_1912(date_blob, extra):
                    continue
                subj = " ".join(s.get("label", "") for s in (w.get("subjects") or []))
                langs = "; ".join(l.get("id", "") or l.get("label", "") for l in (w.get("languages") or []))
                creators = "; ".join((c.get("agent") or {}).get("label", "") for c in (w.get("contributors") or []))
                if not is_tcm_related(w.get("title", ""), subj, extra):
                    continue
                if not is_chinese_language_and_author(w.get("title", ""), creators, langs, extra):
                    continue
                base = normalize_base_title(w.get("title", ""))
                if base and work_counts.get(base, 0) >= max_per_work:
                    continue
                seen.add(wid)
                if base:
                    work_counts[base] = work_counts.get(base, 0) + 1
                rec = _parse_work(w, probe_iiif=probe_iiif)
                records.append(rec)
                raw_items.append(w)
                if len(records) >= limit:
                    break
            if page >= data.get("totalPages", 1):
                break
            page += 1
            time.sleep(delay)
    return records, raw_items
