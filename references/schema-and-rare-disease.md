# 32 字段统一元数据映射、质量分级与奇症怪病标注规范

## 一、32 字段标准 Schema (`SCHEMA_FIELDS`)

所有适配器最终必须通过 `common.finalize_record()` 输出以下 32 个固定字段：

| 分组 | 字段名 | 说明 |
| :--- | :--- | :--- |
| **来源标识** | `source_code`, `external_id`, `holding_institution`, `country_region`, `shelfmark` | 数据源编码、馆内唯一 ID、中文馆名、国家/地区、索书号/PPN |
| **书目核心** | `title_original`, `title_zh`, `creator_original`, `creator_zh`, `language_raw` | 原题名、中文题名（可由 `--llm-enrich` 还原）、原著者、中文著者、语种 |
| **年代版本** | `date_original`, `year_start`, `year_end`, `edition_dynasty`, `version_type` | 原始年代字符串、解析起止公元年、朝代/时代（明/清/日本江户等）、版本类型（刻本/抄本/石印本等） |
| **内容与品相** | `classification`, `condition_note`, `seals_provenance` | 分类/主题词、品相与附注、藏印流传线索 |
| **数字资源** | `source_url`, `iiif_manifest_url`, `cover_url`, `fulltext_ocr_url`, `has_full_images`, `has_ocr_text`, `page_canvas_count`, `digital_access_status` | 详情页、IIIF Manifest、封面图、OCR 文本链接、全文图像/OCR 标记、页数、访问状态（`full_iiif_ocr` / `full_iiif` / `thumbnail_only` / `metadata_only`） |
| **质量分级** | `metadata_completeness_score`, `priority_tier` | 9 个核心字段完整度（0–100）与采集优先级（`S` / `A` / `B`） |
| **奇症怪病** | `is_rare_disease_related`, `rare_disease_tier`, `rare_disease_tags` | 是否命中、三级标签（`core_monograph` / `high_relevance` / `symptom_linked` / `none`）、命中的具体词条 |
| **审计时间** | `harvested_at` | UTC ISO-8601 采集时间戳 |

---

## 二、采集优先级分级规则 (`priority_tier`)

| 级别 | 判定条件 | 入库/研究用途 |
| :--- | :--- | :--- |
| **S 级（最高优先）** | `(has_full_images 且 has_ocr_text)` **或** `(has_full_images 且 metadata_completeness_score >= 70)` | 既可看高清全文影印图，又有完整著录或 OCR，最适合直接进入古籍评价与奇症怪病深挖 |
| **A 级（高优先）** | `has_full_images` **或** `metadata_completeness_score >= 65` | 有开放全文图像，或元数据质量优良，适合批量入库与后续补全 |
| **B 级（普通线索）** | 其余符合 1912 年前条件的中医古籍 | 作为馆藏普查目录线索保留 |

---

## 三、1912 年前年代判定 (`parse_year_range` & `is_pre_1912`)

1. 自动识别 4 位公元年份（含 `17th century` 等英文世纪表述）；若同时出现现代数字化年份（如 `2021`）与历史年份（如 `1784`），优先取 `<= 1911` 的历史年份。
2. 内置明、清、日本江户与明治年号表（`ERA_TABLE`，如 `萬曆` → `1573–1620`、`乾隆` → `1736–1795`、`寛永` → `1624–1644`、`明治` → `1868–1911`）及朝代区间（宋/金/元/明/清/江户）。
3. 若原始著录完全无年份，仅当题名/描述包含 `woodblock` / `manuscript` / `刻本` / `抄本` / `寫本` / `線装` / `和装` 等古籍特征词时放行。

---

## 四、奇症怪病 / 罕见病三级标注 (`detect_rare_disease`)

- **`core_monograph`（核心专著/专篇）**：命中 `奇疾`、`怪證/怪证`、`奇症`、`怪病`、`異症`、`奇方`、`奇效`、`怪疾`、`辨疑/釋疑`、`難病`、`奇病`、`秘傳奇`、`稀見` 等。
- **`high_relevance`（高相关）**：未命中专著词，但同时命中 ≥ 2 个疑难怪病证候词。
- **`symptom_linked`（证候关联）**：命中 ≥ 1 个传统疑难怪病证候词（如 `狐惑`、`百合病`、`尸厥`、`鬼疰`、`蠱毒`、`癘風/大麻風`、`痿躄`、`癲狂`、`癇`、`鼓脹`、`痘疹`、`驚風`、`癥瘕`、`勞瘵`、`smallpox`、`epilepsy`、`leprosy` 等）。
- 开启 `--llm-enrich` 时，大模型还会在 `rare_disease_tags` 中追加外文/拼音古籍的奇症怪病补充判定。
