"""Unified CLI for Overseas TCM Ancient Books Harvester Skill (19 verified global libraries)."""
import argparse
import inspect
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import save_harvest
from adapters import loc, princeton, wellcome, japan_search, sbb_berlin, internet_archive, primo_ve, blacklight, sru_marc

ADAPTERS = {
    # --- Dedicated / Specialized Open APIs ---
    "loc_us": ("美国国会图书馆 (Library of Congress - Chinese Rare Books)", loc.harvest),
    "princeton_us": ("美国普林斯顿大学葛思德东亚图书馆 (Princeton Gest Blacklight JSON)", princeton.harvest),
    "sbb_berlin_de": ("德国柏林国家图书馆 (StaBiKat OAI-PMH chi + IIIF)", sbb_berlin.harvest),
    "internet_archive": ("Internet Archive 纯中文开放古籍馆藏 (chi/Chinese + IIIF + OCR)", internet_archive.harvest),
    "japan_search_jp": ("日本数字档案联合库·中国汉籍医书 (内阁文库/NDL/国书)", japan_search.harvest),
    # --- Universal Blacklight JSON Libraries ---
    **{code: (cfg["name"], blacklight.make_harvester(code)) for code, cfg in blacklight.BLACKLIGHT_LIBRARIES.items()},
    # --- Universal Ex Libris Primo VE Libraries ---
    **{code: (cfg["name"], primo_ve.make_harvester(code)) for code, cfg in primo_ve.PRIMO_LIBRARIES.items()},
    # --- Universal SRU-MARCXML Libraries (BSB Munich, ONB Vienna) ---
    **{code: (cfg["name"], sru_marc.make_harvester(code)) for code, cfg in sru_marc.SRU_LIBRARIES.items()},
    # --- Optional Strict-Chinese Subset ---
    "wellcome_uk": ("英国威康图书馆·纯中文古籍 (Wellcome chi-only)", wellcome.harvest),
}

CORE_SOURCES = ["loc_us", "princeton_us", "sbb_berlin_de", "internet_archive", "japan_search_jp"]
GLOBAL_SOURCES = [k for k in ADAPTERS.keys() if k != "wellcome_uk"]


def enrich_with_llm(records, config_path="", model="", batch_size=10):
    """Optionally restore romanized titles to Chinese & refine rare-disease tags via OpenAI-compatible API."""
    import requests

    cfg = {}
    if config_path and Path(config_path).exists():
        cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))
    base_url = cfg.get("base_url") or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1"
    api_key = cfg.get("api_key") or os.environ.get("OPENAI_API_KEY") or ""
    model_name = model or cfg.get("default_model") or os.environ.get("OPENAI_MODEL") or "gpt-4o-mini"
    if not api_key:
        print("[WARN] No LLM API key found (set OPENAI_API_KEY or pass --llm-config); skipping --llm-enrich.")
        return records

    need = [i for i, r in enumerate(records) if not r.get("title_zh")]
    if not need:
        return records
    print(f"[LLM Enrich] Restoring {len(need)} romanized/foreign titles via {model_name}...", flush=True)

    for start in range(0, len(need), batch_size):
        idxs = need[start : start + batch_size]
        items = [
            {
                "idx": i,
                "title": records[i]["title_original"],
                "creator": records[i]["creator_original"],
                "date": records[i]["date_original"],
                "subjects": records[i]["classification"],
            }
            for i in idxs
        ]
        prompt = (
            "你是中医古籍目录学专家。请将下列外文/罗马拼音著录的中医古籍条目还原为规范繁体或简体中文书名与著者，"
            "并判断是否涉及奇症怪病/罕见病。若无法可靠还原，title_zh填原题名并把confidence设为low。\n"
            "仅输出合法JSON数组：[{\"idx\":0,\"title_zh\":\"...\",\"creator_zh\":\"...\",\"confidence\":\"high/medium/low\",\"rare_disease_note\":\"\"}]\n"
            + json.dumps(items, ensure_ascii=False)
        )
        try:
            r = requests.post(
                base_url.rstrip("/") + "/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": model_name, "temperature": 0.1, "max_tokens": 2500, "messages": [{"role": "user", "content": prompt}]},
                timeout=60,
            )
            if not r.ok:
                continue
            txt = (r.json()["choices"][0]["message"]["content"] or "").strip()
            m = re.search(r"\[.*\]", txt, re.S)
            if not m:
                continue
            for obj in json.loads(m.group(0)):
                i = obj.get("idx")
                if isinstance(i, int) and 0 <= i < len(records):
                    if obj.get("title_zh"):
                        records[i]["title_zh"] = obj["title_zh"]
                    if obj.get("creator_zh") and not records[i].get("creator_zh"):
                        records[i]["creator_zh"] = obj["creator_zh"]
                    if obj.get("rare_disease_note"):
                        old = records[i].get("rare_disease_tags", "")
                        records[i]["rare_disease_tags"] = (old + "; " + obj["rare_disease_note"]).strip("; ")
        except Exception as e:
            print(f"[WARN] LLM batch failed: {e}")
    return records


def main():
    parser = argparse.ArgumentParser(description="Harvest pre-1912 Chinese TCM ancient books across 19 global libraries.")
    parser.add_argument("--source", default="core", help="Comma-separated source codes, 'core' (5), 'global' (18), or 'all' (19)")
    parser.add_argument("--list-sources", action="store_true", help="List all supported library source codes and exit")
    parser.add_argument("--limit", type=int, default=30, help="Target records per source")
    parser.add_argument("--deep", action="store_true", help="Enable multi-page deep crawling for bulk harvesting (hundreds/thousands of books)")
    parser.add_argument("--max-per-work", type=int, default=1, help="Max editions per base title per library (0 = unlimited editions)")
    parser.add_argument("--out", default="./output", help="Output directory (default: ./output)")
    parser.add_argument("--llm-enrich", action="store_true", help="Call OpenAI-compatible LLM to restore romanized titles")
    parser.add_argument("--llm-config", default="", help="Optional JSON config with base_url, api_key, default_model")
    parser.add_argument("--llm-model", default="", help="Override LLM model name (default: OPENAI_MODEL or gpt-4o-mini)")
    args = parser.parse_args()

    if args.list_sources:
        print(f"Supported Overseas & Greater-China TCM Libraries ({len(ADAPTERS)}):")
        for code, (label, _) in ADAPTERS.items():
            tag = "[core]" if code in CORE_SOURCES else ""
            print(f"  {code:18s} {tag:6s} {label}")
        return

    if args.source == "all":
        selected = list(ADAPTERS.keys())
    elif args.source == "global":
        selected = list(GLOBAL_SOURCES)
    elif args.source == "core":
        selected = list(CORE_SOURCES)
    else:
        selected = [s.strip() for s in args.source.split(",") if s.strip()]

    summaries = []
    all_records = []

    for code in selected:
        if code not in ADAPTERS:
            print(f"[SKIP] Unknown source: {code}. Use --list-sources to see all {len(ADAPTERS)} libraries.")
            continue
        label, fn = ADAPTERS[code]
        sig = inspect.signature(fn).parameters
        kwargs = {"limit": args.limit}
        if "deep" in sig:
            kwargs["deep"] = args.deep
        if "max_per_work" in sig:
            kwargs["max_per_work"] = args.max_per_work
        print(f"\n>>> Harvesting [{code}] {label} (limit={args.limit}, deep={args.deep}, max_per_work={args.max_per_work})...", flush=True)
        recs, raw = fn(**kwargs)
        if args.llm_enrich and recs:
            recs = enrich_with_llm(recs, args.llm_config, model=args.llm_model)
        summary = save_harvest(recs, raw, args.out, code)
        summaries.append(summary)
        all_records.extend(recs)
        print(f"    Done: {summary['count']} records | tiers={summary['tiers']} | full_img={summary['with_full_images']} | rare_disease={summary['rare_disease_hits']}", flush=True)

    if all_records:
        union_summary = save_harvest(all_records, [], args.out, "all_overseas_tcm_union")
        print(f"\n=== COMBINED UNION: {union_summary['count']} records across {len(summaries)} sources ===")
        print(f"    Excel: {union_summary['xlsx']}")
        print(f"    JSONL: {union_summary['jsonl']}")

    summary_path = Path(args.out) / "harvest_summary.json"
    summary_path.write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
