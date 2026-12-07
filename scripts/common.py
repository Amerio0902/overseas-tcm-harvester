"""Shared schema, pre-1912 date parser, quality/IIIF scorer, rare-disease tagger, and exporter."""
import csv
import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
import requests

USER_AGENT = "OverseasTCMHarvester/1.0 (Academic Research; TCM Ancient Books Discovery)"

# Chinese & Japanese historical reign eras -> (start_year, end_year, dynasty_label)
ERA_TABLE = {
    # Ming
    "洪武": (1368, 1398, "明"), "建文": (1399, 1402, "明"), "永樂": (1403, 1424, "明"), "永乐": (1403, 1424, "明"),
    "洪熙": (1425, 1425, "明"), "宣德": (1426, 1435, "明"), "正統": (1436, 1449, "明"), "正统": (1436, 1449, "明"),
    "景泰": (1450, 1457, "明"), "天順": (1457, 1464, "明"), "天顺": (1457, 1464, "明"), "成化": (1465, 1487, "明"),
    "弘治": (1488, 1505, "明"), "正德": (1506, 1521, "明"), "嘉靖": (1522, 1566, "明"), "隆慶": (1567, 1572, "明"),
    "隆庆": (1567, 1572, "明"), "萬曆": (1573, 1620, "明"), "万历": (1573, 1620, "明"), "萬暦": (1573, 1620, "明"),
    "泰昌": (1620, 1620, "明"), "天啓": (1621, 1627, "明"), "天啟": (1621, 1627, "明"), "天启": (1621, 1627, "明"),
    "崇禎": (1628, 1644, "明"), "崇祯": (1628, 1644, "明"),
    # Qing
    "順治": (1644, 1661, "清"), "顺治": (1644, 1661, "清"), "康熙": (1662, 1722, "清"),
    "雍正": (1723, 1735, "清"), "乾隆": (1736, 1795, "清"), "嘉慶": (1796, 1820, "清"), "嘉庆": (1796, 1820, "清"),
    "道光": (1821, 1850, "清"), "咸豐": (1851, 1861, "清"), "咸丰": (1851, 1861, "清"),
    "同治": (1862, 1874, "清"), "光緒": (1875, 1908, "清"), "光绪": (1875, 1908, "清"),
    "宣統": (1909, 1911, "清"), "宣统": (1909, 1911, "清"),
    # Japan Edo & Meiji (pre-1912)
    "慶長": (1596, 1615, "日本江户"), "元和": (1615, 1624, "日本江户"), "寛永": (1624, 1644, "日本江户"), "寬永": (1624, 1644, "日本江户"),
    "正保": (1644, 1648, "日本江户"), "慶安": (1648, 1652, "日本江户"), "承應": (1652, 1655, "日本江户"), "承応": (1652, 1655, "日本江户"),
    "明暦": (1655, 1658, "日本江户"), "万治": (1658, 1661, "日本江户"), "萬治": (1658, 1661, "日本江户"),
    "寛文": (1661, 1673, "日本江户"), "寬文": (1661, 1673, "日本江户"), "延宝": (1673, 1681, "日本江户"), "延寶": (1673, 1681, "日本江户"),
    "天和": (1681, 1684, "日本江户"), "貞享": (1684, 1688, "日本江户"), "元禄": (1688, 1704, "日本江户"), "元祿": (1688, 1704, "日本江户"),
    "宝永": (1704, 1711, "日本江户"), "寶永": (1704, 1711, "日本江户"), "正徳": (1711, 1716, "日本江户"), "正德": (1711, 1716, "日本江户"),
    "享保": (1716, 1736, "日本江户"), "元文": (1736, 1741, "日本江户"), "寛保": (1741, 1744, "日本江户"),
    "延享": (1744, 1748, "日本江户"), "寛延": (1748, 1751, "日本江户"), "宝暦": (1751, 1764, "日本江户"), "寶曆": (1751, 1764, "日本江户"),
    "明和": (1764, 1772, "日本江户"), "安永": (1772, 1781, "日本江户"), "天明": (1781, 1789, "日本江户"),
    "寛政": (1789, 1801, "日本江户"), "寬政": (1789, 1801, "日本江户"), "享和": (1801, 1804, "日本江户"),
    "文化": (1804, 1818, "日本江户"), "文政": (1818, 1830, "日本江户"), "天保": (1830, 1844, "日本江户"),
    "弘化": (1844, 1848, "日本江户"), "嘉永": (1848, 1854, "日本江户"), "安政": (1854, 1860, "日本江户"),
    "万延": (1860, 1861, "日本江户"), "文久": (1861, 1864, "日本江户"), "元治": (1864, 1865, "日本江户"),
    "慶応": (1865, 1868, "日本江户"), "慶應": (1865, 1868, "日本江户"), "明治": (1868, 1911, "日本明治"),
}

DYNASTY_RANGES = [
    ("宋", 960, 1279), ("金", 1115, 1234), ("元", 1271, 1368),
    ("明", 1368, 1644), ("清", 1644, 1911),
    ("江戶", 1603, 1868), ("江戸", 1603, 1868), ("江户", 1603, 1868),
    ("Ming", 1368, 1644), ("Qing", 1644, 1911), ("Ch'ing", 1644, 1911),
    ("Yuan", 1271, 1368), ("Song", 960, 1279), ("Sung", 960, 1279),
    ("Edo", 1603, 1868),
]

RARE_MONOGRAPH_TERMS = [
    "奇疾", "怪證", "怪证", "奇症", "怪病", "異症", "异症", "奇方", "奇效",
    "怪疾", "辨疑", "辯疑", "辨疑", "釋疑", "释疑", "難病", "难病", "奇病",
    "奇經", "奇经", "秘傳奇", "秘传奇", "稀見", "罕見",
]

RARE_SYMPTOM_TERMS = [
    "狐惑", "百合病", "尸厥", "鬼疰", "蠱毒", "蛊毒", "癘風", "疠风", "大麻風",
    "痿躄", "痿證", "痿证", "癇", "痫", "癲狂", "癫狂", "鼓脹", "鼓胀",
    "血證", "血证", "痘疹", "天花", "驚風", "惊风", "痓", "痙", "痉",
    "癥瘕", "积聚", "積聚", "勞瘵", "劳瘵", "骨痿", "顫振", "颤振",
    "strange disease", "rare disease", "extraordinary", "unusual", "smallpox", "epilepsy", "leprosy",
]

TCM_POSITIVE_TERMS = [
    "醫", "医", "本草", "傷寒", "伤寒", "金匱", "金匮", "脈學", "脉学", "脈訣", "脉诀", "脈法", "脉法", "脈藥", "脉药",
    "針灸", "针灸", "鍼灸", "藥方", "药方", "藥引", "药引", "藥性", "药性", "本藥", "賣藥", "卖药", "草藥", "草药", "湯藥",
    "醫方", "医方", "良方", "單方", "单方", "奇方", "秘方", "驗方", "验方", "處方", "处方", "方書", "方书", "方劑", "方剂",
    "方論", "方论", "方歌", "千金方", "局方", "痘疹", "幼科", "兒科", "儿科", "婦人", "妇人", "女科", "外科", "瘍科", "疡科",
    "疽圖", "癰疽", "眼科", "喉科", "傷科", "伤科", "養生", "养生", "內經", "内经", "素問", "素问", "靈樞", "灵枢",
    "難經", "难经", "醫案", "医案", "湯液", "汤液", "炮製", "炮制", "診法", "诊法", "診家", "臟腑", "脏腑",
    "奇疾", "怪證", "怪证", "奇症", "怪病", "瘟疫", "溫病", "温病", "霍亂", "瘧疾", "痢疾", "驚風", "疳證",
    "medicine, chinese", "chinese medicine", "materia medica", "acupuncture", "acupunctur", "bencao", "ben cao",
    "shang han", "yi jia", "yi fang", "yi an", "yi xue", "yi zong", "mai jue", "mo jue", "zhen jiu", "dou zhen",
    "medicinae sinicae", "medicinæ sinicæ", "médicine chez les chinois", "médecine et pharmacie chez les chinois",
    "droguier chinois", "漢方", "和方", "古医書", "医書", "医学", "醫學",
]

TCM_NEGATIVE_TERMS = [
    "方略", "藥師壇", "藥師經", "藥師如來", "藥師琉璃", "地方志", "方輿", "職方", "稼方圖",
    "fucihi nomulaha", "manju gisun", "ambarame badaraka",
]

# Reject Western/European treatises about Chinese medicine & Japanese-authored Kampo books
NON_CHINESE_AUTHOR_TERMS = [
    # Japanese Kampo authors, Japanese-authored books & Japanese Wakokubon (日刻本/和刻本) markers
    "大和本草", "本草和名", "Ben cao He ming", "宜禁本草", "Yi jin ben cao", "用藥須知", "袖珍本草雋",
    "和漢三才", "和方", "漢蘭", "蘭方", "日本", "探幽縮図", "奇疾便覧", "和刻", "和版", "和本", "和装",
    "江戸", "江户", "江戶", "大坂", "大阪", "浪華", "東都", "京都", "Tokyo", "Kyoto", "Osaka", "Edo", "Japan",
    "寛永", "寬永", "万治", "萬治", "寛文", "延宝", "元禄", "元祿", "享保", "宝暦", "寶曆", "明和",
    "安永", "天明", "寛政", "寬政", "文化", "文政", "天保", "嘉永", "安政", "慶応", "慶應", "明治",
    "Kansei", "Tenpo", "Bunka", "Bunsei", "Kyoho", "Genroku", "Meiji",
    "曲直瀨", "曲直瀬", "深根輔仁", "松岡玄達", "松岡恕庵", "平住専安", "平住專安", "中西惟忠", "齋宮靜齋",
    "和田東郭", "丹波元胤", "丹波元簡", "多紀元簡", "多紀元堅", "多紀元胤", "中國醫籍考", "中国医籍考",
    "小野蘭山", "本草綱目啓蒙", "本草綱目啟蒙", "貝原篤信", "貝原益軒", "吉益東洞", "吉益南涯",
    "香月牛山", "香川修庵", "香川修德", "後藤艮山", "名古屋玄醫", "名古屋玄医", "岡本一抱", "淺田宗伯", "浅田宗伯",
    "宇田川", "杉田玄白", "華岡青洲", "尾台榕堂", "喜多村", "森立之", "小島寶素", "渋江抽齋", "內藤希哲", "内藤希哲",
    "村井琴山", "津田玄仙", "原南陽", "宇津木", "北尾春圃", "山脇東洋", "永富獨嘯庵", "片倉元周", "桂川",
    "稻生若水", "稲生若水", "寺島良安", "橘南谿", "本間棗軒", "平賀源內", "平賀源内", "岩崎常正", "飯沼慾斎",
    "傷寒論正文解", "傷寒名數解", "傷寒論辨正", "傷寒論特解", "傷寒論存疑", "千金方薬註", "千金方藥註",
    "太政官", "永田調兵衛", "救荒本草通解", "本草通串", "本草図譜", "草木図説", "[日]", "（日）", "(日)",
    # Korean & Vietnamese Hanja/Nom imprints
    "許浚", "Heo, Jun", "東醫寶鑑", "Dongyi baojian", "朝鮮", "Châm Cứu", "quyển", "Việt", "越南",
    # Western / missionary works about China
    "médicine chez les chinois", "médecine et pharmacie", "notes of surgical practice",
    "specimen medicin", "epitome of the reports", "treatise on acupunctur",
    "contributions towards the materia medica", "botanicon sinicum", "droguier chinois",
    "chinese imperial maritime customs", "medical officers", "william osler",
    "daniel hanbury", "dr. parker", "thomas a. wise", "jules cloquet", "p. dabry",
    "a. leroy", "f. porter smith", "g. a. stuart", "catalogue of chinese printed books",
    "ms japanese", "ignipunktura", "electro-puncture", "dissertatio inauguralis",
]


def is_chinese_language_and_author(title, creator="", language_raw="", notes="", allow_kanseki=False):
    """Strict filter: must be Chinese-language (chi/zho/Chinese) and Chinese-authored (not Japanese/Western)."""
    blob = f"{title} {creator} {notes}".lower()
    if any(neg.lower() in blob for neg in NON_CHINESE_AUTHOR_TERMS):
        return False
    # Reject Japanese Hiragana / Katakana in title (Chinese ancient books never contain Kana)
    if re.search(r"[\u3040-\u309f\u30a0-\u30ff]", title or ""):
        return False
    # Language check
    lang = (language_raw or "").lower()
    if lang:
        has_chi = any(k in lang for k in ("chi", "zho", "chinese", "中文", "汉", "漢"))
        has_non_chi = any(k in lang for k in ("eng", "fre", "fra", "lat", "ger", "deu", "rus", "ita", "spa", "jpn", "japanese", "kor", "tib", "mnc", "manchu"))
        if not has_chi:
            return False
        if has_non_chi and not allow_kanseki:
            return False
    # Must have CJK characters OR recognized Chinese romanized medical title
    has_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in (title or ""))
    has_pinyin_tcm = any(k in (title or "").lower() for k in (
        "ben cao", "bencao", "shang han", "yi fang", "yi zong", "yi an", "yi xue", "yi shu",
        "mai jue", "mo jue", "qi zheng", "zhen jiu", "dou zhen", "wai ke", "nei jing", "you you",
    ))
    return has_cjk or has_pinyin_tcm

SCHEMA_FIELDS = [
    "source_code", "external_id", "title_original", "title_zh", "creator_original", "creator_zh",
    "holding_institution", "country_region", "shelfmark",
    "date_original", "year_start", "year_end", "edition_dynasty",
    "version_type", "classification", "condition_note", "seals_provenance",
    "source_url", "iiif_manifest_url", "cover_url", "fulltext_ocr_url",
    "has_full_images", "has_ocr_text", "page_canvas_count", "digital_access_status",
    "metadata_completeness_score", "priority_tier",
    "is_rare_disease_related", "rare_disease_tier", "rare_disease_tags",
    "language_raw", "harvested_at",
]


def parse_year_range(date_text):
    """Return (year_start, year_end, dynasty_label) or (None, None, '')."""
    if not date_text:
        return None, None, ""
    s = unicodedata.normalize("NFKC", str(date_text))
    # 1. Explicit 4-digit years (ignore 20xx modern digitization years if earlier year present)
    years = [int(y) for y in re.findall(r"(?<!\d)(1[0-9]{3}|20[0-2][0-9]|9[6-9][0-9])(?!\d)", s)]
    # Check century expressions like "17th century"
    cent_matches = re.findall(r"(\d{2})(?:th|st|nd|rd)\s*cent", s, re.I)
    for c in cent_matches:
        ci = int(c)
        if 10 <= ci <= 20:
            years.extend([(ci - 1) * 100 + 1, ci * 100])
    # 2. Era names
    dyn = ""
    era_years = []
    for era, (ys, ye, d) in ERA_TABLE.items():
        if era in s:
            dyn = d
            era_years.extend([ys, ye])
            break
    # 3. Dynasty labels
    if not dyn:
        for kw, ys, ye in DYNASTY_RANGES:
            if kw in s:
                dyn = kw if kw in ("宋", "金", "元", "明", "清") else ("日本江户" if "江" in kw or kw == "Edo" else kw)
                if not years and not era_years:
                    era_years.extend([ys, ye])
                break
    all_y = years if years else era_years
    if all_y:
        # Filter out obvious modern catalog/scan years when pre-1912 years exist
        hist = [y for y in all_y if y <= 1911]
        chosen = hist if hist else all_y
        return min(chosen), max(chosen), dyn
    return None, None, dyn


def is_pre_1912(date_text, extra_text=""):
    """True if record is pre-1912 (or undated ancient blockprint/manuscript with historical indicators)."""
    if date_text:
        ys_d, ye_d, _ = parse_year_range(date_text)
        if ys_d is not None:
            return ys_d <= 1911
    ys, ye, dyn = parse_year_range(f"{date_text} {extra_text}")
    if ys is not None:
        return ys <= 1911
    blob = f"{date_text} {extra_text}".lower()
    ancient_cues = ["woodblock", "manuscript", "blockprint", "刻本", "刊本", "抄本", "寫本", "写本", "木活字", "和装", "線装", "线装", "唐本", "古活字"]
    return any(c in blob for c in ancient_cues)


def is_tcm_related(title, subjects="", notes=""):
    blob = f"{title} {subjects} {notes}".lower()
    if any(neg.lower() in blob for neg in TCM_NEGATIVE_TERMS):
        return False
    return any(t.lower() in blob for t in TCM_POSITIVE_TERMS)


def normalize_base_title(title):
    """Strip fascicle/volume numbers & brackets so multi-volume sets don't flood a 30-book pilot."""
    if not title:
        return ""
    s = unicodedata.normalize("NFKC", str(title)).strip()
    # Remove trailing volume/fascicle markers
    s = re.sub(r"[\s_\-:：]*(第?\d+[冊册卷部集篇]|卷[一二三四五六七八九十百\d]+|vol\.?\s*\d+|pt\.?\s*\d+|\d+\s*[冊册卷])$", "", s, flags=re.I)
    s = re.sub(r"[\s\d]+$", "", s)
    s = re.sub(r"[\[\]（）()「」『』《》〈〉\s·・,，。:：;；/]+", "", s)
    return s.lower()[:32]


def detect_rare_disease(title, subjects="", notes=""):
    blob = f"{title} {subjects} {notes}"
    blob_low = blob.lower()
    mono_hits = [t for t in RARE_MONOGRAPH_TERMS if t in blob]
    sym_hits = [t for t in RARE_SYMPTOM_TERMS if t.lower() in blob_low]
    tags = list(dict.fromkeys(mono_hits + sym_hits))
    if mono_hits:
        return True, "core_monograph", "; ".join(tags)
    if len(sym_hits) >= 2:
        return True, "high_relevance", "; ".join(tags)
    if sym_hits:
        return True, "symptom_linked", "; ".join(tags)
    return False, "none", ""


def probe_iiif_manifest(manifest_url, timeout=10):
    """Lightweight IIIF v2/v3 manifest probe: returns (canvas_count, has_ocr, thumb_url)."""
    if not manifest_url:
        return None, False, ""
    try:
        r = requests.get(manifest_url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, timeout=timeout)
        if not r.ok:
            return None, False, ""
        data = r.json()
        # IIIF v3 items vs v2 sequences
        canvases = []
        if isinstance(data.get("items"), list):
            canvases = data["items"]
        elif isinstance(data.get("sequences"), list) and data["sequences"]:
            canvases = data["sequences"][0].get("canvases", [])
        count = len(canvases) if canvases else None
        raw_str = json.dumps(data, ensure_ascii=False)[:20000].lower()
        has_ocr = any(k in raw_str for k in ["alto", "text/plain", "ocr", "searchservice", "fulltext"])
        thumb = ""
        th = data.get("thumbnail")
        if isinstance(th, str):
            thumb = th
        elif isinstance(th, dict):
            thumb = th.get("id") or th.get("@id") or ""
        elif isinstance(th, list) and th and isinstance(th[0], dict):
            thumb = th[0].get("id") or th[0].get("@id") or ""
        return count, has_ocr, thumb
    except Exception:
        return None, False, ""


def score_quality_and_tier(rec):
    """Score metadata completeness (0-100) across 9 core fields and assign priority_tier (S/A/B)."""
    core_keys = [
        "title_original", "creator_original", "holding_institution", "shelfmark",
        "date_original", "version_type", "classification", "condition_note", "source_url",
    ]
    filled = sum(1 for k in core_keys if rec.get(k) and str(rec[k]).strip())
    comp_score = int(round(filled / len(core_keys) * 100))
    has_img = bool(rec.get("has_full_images"))
    has_ocr = bool(rec.get("has_ocr_text"))
    if (has_img and has_ocr) or (has_img and comp_score >= 70):
        tier = "S"
    elif has_img or comp_score >= 65:
        tier = "A"
    else:
        tier = "B"
    if has_img and has_ocr:
        access = "full_iiif_ocr"
    elif has_img:
        access = "full_iiif"
    elif rec.get("cover_url"):
        access = "preview_only"
    else:
        access = "catalog_only"
    return comp_score, tier, access


def finalize_record(rec, raw_payload=None):
    """Fill derived fields (year range, rare disease, quality tier, timestamp)."""
    ys, ye, dyn = parse_year_range(f"{rec.get('date_original','')} {rec.get('version_type','')}")
    if rec.get("year_start") is None:
        rec["year_start"] = ys
    if rec.get("year_end") is None:
        rec["year_end"] = ye
    if not rec.get("edition_dynasty"):
        rec["edition_dynasty"] = dyn
    is_rd, rd_tier, rd_tags = detect_rare_disease(
        rec.get("title_original", "") + " " + rec.get("title_zh", ""),
        rec.get("classification", ""),
        rec.get("condition_note", "") + " " + rec.get("seals_provenance", ""),
    )
    rec["is_rare_disease_related"] = is_rd
    rec["rare_disease_tier"] = rd_tier
    rec["rare_disease_tags"] = rd_tags
    comp, tier, access = score_quality_and_tier(rec)
    rec["metadata_completeness_score"] = comp
    rec["priority_tier"] = tier
    rec["digital_access_status"] = access
    rec["harvested_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {k: rec.get(k, "") for k in SCHEMA_FIELDS}
    if raw_payload is not None:
        raw_str = json.dumps(raw_payload, ensure_ascii=False)
        out["raw_payload_sha256"] = hashlib.sha256(raw_str.encode("utf-8")).hexdigest()[:16]
    return out


def save_harvest(records, raw_items, out_dir, source_code):
    """Save normalized JSONL, CSV, XLSX, and raw JSONL."""
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    # Sort: S > A > B, then has_full_images desc, then completeness desc
    tier_ord = {"S": 0, "A": 1, "B": 2}
    records = sorted(
        records,
        key=lambda r: (tier_ord.get(r.get("priority_tier", "B"), 2), not r.get("has_full_images"), -int(r.get("metadata_completeness_score", 0))),
    )
    norm_jsonl = out_path / f"{source_code}_normalized.jsonl"
    raw_jsonl = out_path / f"{source_code}_raw.jsonl"
    norm_csv = out_path / f"{source_code}_normalized.csv"
    norm_xlsx = out_path / f"{source_code}_normalized.xlsx"

    with open(norm_jsonl, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(raw_jsonl, "w", encoding="utf-8") as f:
        for r in raw_items:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    if records:
        cols = list(records[0].keys())
        with open(norm_csv, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(records)
        try:
            import pandas as pd
            pd.DataFrame(records).to_excel(norm_xlsx, index=False)
        except Exception:
            pass

    tiers = {t: sum(1 for r in records if r.get("priority_tier") == t) for t in ("S", "A", "B")}
    n_img = sum(1 for r in records if r.get("has_full_images"))
    n_rd = sum(1 for r in records if r.get("is_rare_disease_related"))
    return {
        "source_code": source_code,
        "count": len(records),
        "tiers": tiers,
        "with_full_images": n_img,
        "rare_disease_hits": n_rd,
        "csv": str(norm_csv),
        "xlsx": str(norm_xlsx),
        "jsonl": str(norm_jsonl),
    }
