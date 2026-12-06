"""Lightweight CLI tool to discover and verify open APIs (REST/Blacklight/OAI-PMH/SRU/IIIF) for any new library."""
import argparse
import json
import re
import requests

UA = "OverseasTCMHarvester/1.0 (Academic Research; Open API Discovery)"


def probe_url(url, params=None, label=""):
    try:
        r = requests.get(url, params=params, headers={"User-Agent": UA, "Accept": "application/json, application/xml, text/xml"}, timeout=15)
        ct = r.headers.get("content-type", "")
        low = r.text[:400].lower()
        blocked = (r.status_code in (401, 403, 429)) or ("cloudflare" in low) or ("just a moment" in low) or ("captcha" in low)
        is_struct = any(k in ct.lower() for k in ("json", "xml")) or r.text.lstrip().startswith(("{", "[", "<?xml"))
        status_tag = "BLOCKED/WAF" if blocked else ("OK_STRUCTURED" if (r.ok and is_struct) else "HTML_OR_ERR")
        print(f"[{status_tag:13s}] {label or url} | HTTP {r.status_code} | {ct.split(';')[0]}")
        if r.ok and is_struct:
            print(f"    sample: {r.text[:200].replace(chr(10), ' ')}")
        return r.status_code, ct, r.text
    except Exception as e:
        print(f"[TIMEOUT/ERR  ] {label or url} | {type(e).__name__}: {str(e)[:90]}")
        return None, "", ""


def probe_domain(base_url):
    base = base_url.rstrip("/")
    print(f"\n=== Auto-probing open protocols for: {base} ===")
    # 1. Blacklight JSON (standard across US/EU university libraries)
    probe_url(f"{base}/catalog.json", {"q": "本草", "f[language_facet][]": "Chinese", "per_page": 3}, "Blacklight /catalog.json (Chinese)")
    # 2. Generic JSON search
    probe_url(f"{base}/books/", {"fo": "json", "q": "本草", "c": 3}, "LOC-style ?fo=json")
    # 3. OAI-PMH Identify & ListSets
    st, _, txt = probe_url(f"{base}/", {"verb": "Identify"}, "OAI-PMH ?verb=Identify")
    if st == 200 and "OAI-PMH" in txt:
        _, _, sets_xml = probe_url(f"{base}/", {"verb": "ListSets"}, "OAI-PMH ?verb=ListSets")
        specs = re.findall(r"<setSpec>([^<]+)</setSpec>", sets_xml)
        east_asia = [s for s in specs if any(k in s.lower() for k in ("asia", "chin", "sin", "orient", "ost", "rare", "med"))]
        print(f"    Total OAI sets: {len(specs)} | East-Asia/Med candidates: {east_asia[:15]}")
    # 4. SRU explain
    probe_url(f"{base}/", {"version": "1.1", "operation": "explain"}, "SRU 1.1 explain")


def main():
    p = argparse.ArgumentParser(description="Discover & verify open APIs for an overseas library.")
    p.add_argument("--url", required=True, help="Library catalog base URL or exact API endpoint")
    p.add_argument("--mode", choices=["auto", "exact", "oai", "blacklight", "iiif"], default="auto")
    p.add_argument("--query", default="本草", help="Test query keyword")
    args = p.parse_args()

    if args.mode == "auto":
        probe_domain(args.url)
    elif args.mode == "exact":
        probe_url(args.url, label="Exact URL")
    elif args.mode == "blacklight":
        u = args.url if args.url.endswith(".json") else args.url.rstrip("/") + "/catalog.json"
        probe_url(u, {"q": args.query, "f[language_facet][]": "Chinese", "per_page": 3}, "Blacklight JSON")
    elif args.mode == "oai":
        probe_url(args.url, {"verb": "Identify"}, "OAI-PMH Identify")
        _, _, xml = probe_url(args.url, {"verb": "ListSets"}, "OAI-PMH ListSets")
        specs = re.findall(r"<setSpec>([^<]+)</setSpec>", xml)
        print("Sets:", specs[:30])
    elif args.mode == "iiif":
        st, _, txt = probe_url(args.url, label="IIIF Manifest")
        if st == 200:
            try:
                d = json.loads(txt)
                canvases = d.get("items") or (d.get("sequences", [{}])[0].get("canvases") if d.get("sequences") else [])
                print(f"    IIIF canvases: {len(canvases)} | label: {d.get('label')}")
            except Exception:
                pass


if __name__ == "__main__":
    main()
