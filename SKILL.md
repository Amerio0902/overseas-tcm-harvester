---
name: overseas-tcm-harvester
description: |
  发现海外图书馆开放接口（Blacklight JSON / Ex Libris Primo VE / REST API / OAI-PMH / SRU / IIIF），并批量采集 1912 年以前（民国以前）、中文语种（chi/zho/Chinese）、中国医家所著的海外流散中医古籍元数据与全文图像/OCR线索，内置全球 19 家已实网验证可用的海外及港澳台知名图书馆适配器，统一映射到 32 字段标准结构并标注质量分级（S/A/B）与奇症怪病/罕见病标签，输出 JSONL、CSV、Excel 与原始报文归档。
  当用户提到“找海外图书馆开放接口”“探测某图书馆API”“采集海外中医古籍”“抓海外图书馆古籍”“扩充中医古籍库”“调用国会图书馆/哈佛燕京/普林斯顿/伯克利/哥伦比亚/康奈尔/牛津/剑桥/柏林/莱顿/多伦多/UBC/悉尼/澳国立/Japan Search/港中大/台大/Internet Archive 采集古籍”“新增海外图书馆适配器”“筛选中文中医古籍/奇症怪病古籍”或“跑采集脚本/harvest.py”时，务必使用此 skill。
---

# 全球海外中文中医古籍接口发现与采集技能 (`overseas-tcm-harvester`)

本技能覆盖两大核心能力：
1. **开放接口发现与实网探测**：内置 Blacklight `.json`、Ex Libris Primo VE `/primaws/rest/pub/pnxs`、REST API、OAI-PMH 2.0、SRU 1.1 与 IIIF 五大协议探测方法论与 5 秒自动体检脚本 [scripts/probe_api.py](scripts/probe_api.py)。
2. **全球 19 家已验证图书馆一键纯中文采集**：严格限定 **中文语种（`chi`/`zho`/`Chinese`）+ 中国医家所著 + 1912 年以前（民国以前）**，自动剔除欧美外文汉学论著与日本医家和方书，标注质量分级（`S/A/B`）与**奇症怪病/罕见病**标签，输出统一 32 字段 `.jsonl` / `.csv` / `.xlsx` 及原始报文归档。

> **合规与边界原则**：只使用各馆公开开放 API、Primo VE、Blacklight JSON、OAI-PMH 与 IIIF 接口；严禁绕过 Cloudflare/WAF/登录墙。遇受限站点（如 Yale 403、BnF Gallica Cloudflare、Harvard LibraryCloud 403）应切换合法替代接口（如哈佛已改用公开 HOLLIS Primo VE）。

---

## 1. 如何发现与验证任意新图书馆的开放接口（接入新馆必读）

接入列表外的新图书馆时，按以下 **协议优先级阶梯** 排查（完整实战指南见 [references/api-discovery-playbook.md](references/api-discovery-playbook.md)）：

1. **Ex Libris Primo VE（澳/英/美/加/港/台高校杀手锏）**：`https://<host>/primaws/rest/pub/pnxs?vid=<VID>&scope=MyInstitution&tab=LibraryCatalog&qInclude=facet_lang,exact,chi&sort=date_a&q=any,contains,本草`。
2. **Blacklight `.json`（北美高校杀手锏）**：在目录 URL `/catalog` 后加 `.json`，附加 `f[language_facet][]=Chinese`、`f[format][]=Book` 与年代区间。
3. **官方 JSON REST / `?fo=json`** 与 **国家级/跨馆联盟聚合库**（Japan Search、Internet Archive、Europeana、K10plus）。
4. **OAI-PMH 2.0 / SRU 1.1**：`?verb=Identify` → `?verb=ListSets` 找东亚/善本集合 → `ListRecords`。
5. **5 秒实网探测脚本**：
   ```bash
   python scripts/probe_api.py --url "https://catalog.princeton.edu" --mode auto
   ```

---

## 2. 全球已实网验证可用的 19 家中医古籍图书馆总表

所有以下 `source_code` 均已通过实网 `200 OK` 试采验收，可随时通过 `--source <code1>,<code2>` 或 `--source global` 一键调用（各馆详细端点参数与受限清单见 [references/library-apis.md](references/library-apis.md)）：

### 北美馆藏（8 家）
| `source_code` | 机构与特藏 | 协议引擎 | 特色 |
| :--- | :--- | :--- | :--- |
| `loc_us` | 美国国会图书馆（Chinese Rare Book Collection） | 专用 REST + IIIF | 宋明清善本，几乎 100% 附开放 IIIF 全文图 |
| `harvard_us` | 美国哈佛大学哈佛燕京图书馆（HOLLIS） | Primo VE | 全球海外最大汉籍宝库之一，合法替代 403 LibraryCloud |
| `princeton_us` | 美国普林斯顿大学葛思德东亚图书馆（Gest） | Blacklight `.json` | 明清中医刻本极丰，直出繁体中文题名与著者 |
| `berkeley_us` | 美国加州大学伯克利分校东亚图书馆 | Primo VE | 藏有元大德/明嘉靖《证类本草》等珍稀善本 |
| `columbia_us` | 美国哥伦比亚大学东亚图书馆（CLIO） | Blacklight `.json` | 斯塔尔东亚馆丰富明清医籍 |
| `cornell_us` | 美国康奈尔大学华生东亚图书馆（Wason） | Blacklight `.json` | 清代医籍丛书与本草善本 |
| `upenn_us` | 美国宾夕法尼亚大学图书馆 | Blacklight `.json` | 中医古籍目录元数据 |
| `toronto_ca` | 加拿大多伦多大学郑裕彤东亚图书馆（慕氏藏书） | Primo VE | 慕氏藏书等明清中文善本 |
| `ubc_ca` | 加拿大不列颠哥伦比亚大学亚洲图书馆（蒲坂藏书） | Primo VE | 北美顶级明清汉籍特藏之一（蒲坂藏书） |

### 欧洲馆藏（4 家）
| `source_code` | 机构与特藏 | 协议引擎 | 特色 |
| :--- | :--- | :--- | :--- |
| `sbb_berlin_de` | 德国柏林国家图书馆（Staatsbibliothek zu Berlin） | OAI-PMH + IIIF | 文树德（Unschuld）中文中医手抄本特藏，100% 带 IIIF 全文图 |
| `oxford_uk` | 英国牛津大学博德利图书馆（SOLO） | Primo VE | 藏有明正德《新刊铜人针灸经》(1515)、明万历《本草蒙筌》等 |
| `cambridge_uk` | 英国剑桥大学图书馆（iDiscover） | Primo VE | 清刻《医学十书》《汤液本草》等中文医籍 |
| `leiden_nl` | 荷兰莱顿大学汉学研究院图书馆 | Primo VE | 欧洲汉学重镇，藏明万历《证类本草》(1581)《雷公炮制》(1587) 等 |
| `bsb_munich_de` | 德国巴伐利亚州立图书馆（BSB / MDZ） | SRU + MARCXML | 欧洲重要中文古籍馆藏，支持 MDZ IIIF 链接自动识别 |
| `onb_at` | 奥地利国家图书馆（ONB Vienna） | SRU + MARCXML | 藏明刻《濒湖脉学》(1600)、乾隆《医宗金鉴》(1743)、《怪疾奇方》(1801) 等高清 ABO 全文 |
| `wellcome_uk`（可选） | 英国威康图书馆·纯中文子集（`languages=chi`） | Catalogue API v2 | 严格纯中文筛选，不纳入默认 `core`/`global` |

### 东亚与大洋洲馆藏 + 国际开放全文库（6 家）
| `source_code` | 机构与特藏 | 协议引擎 | 特色 |
| :--- | :--- | :--- | :--- |
| `japan_search_jp` | 日本数字档案联合库·中国汉籍医书（内阁文库/NDL/国书） | Japan Search REST + IIIF | 专采日本所藏中国历代医家汉籍，附高清图与 NDL OCR |
| `cuhk_hk` | 中国香港中文大学图书馆 | Primo VE | 藏明万历《伤寒条辨》(1589) 等大量明清线装医籍 |
| `ntu_tw` | 中国台湾大学图书馆 | Primo VE | 藏明万历《证类本草》(1579)、《证治准绳》(1602) 等珍本 |
| `sydney_au` | 澳大利亚悉尼大学善本特藏图书馆（USYD RBSC） | Primo VE（锁定 `RBSC`） | 东亚线装特藏《华氏中藏经》《千金宝要》《洄溪医案》等 |
| `anu_au` | 澳大利亚国立大学图书馆 | Primo VE | 藏清道光《本经疏证》《神农本草经赞》等中医古籍 |
| `internet_archive` | Internet Archive 纯中文开放古籍馆藏 | Advanced Search + IIIF + OCR | 汇聚多馆宋元明清善本数字镜像，100% 附 IIIF + DjVu OCR |

---

## 3. 标准采集命令（CLI 调用）

脚本入口：[scripts/harvest.py](scripts/harvest.py)。

```bash
# 1. 查看全部 20 家支持图书馆列表
python scripts/harvest.py --list-sources

# 2. 采集 5 家核心全文/善本馆（每馆 30 本）
python scripts/harvest.py --source core --limit 30 --out ./output

# 3. 一键采集全球 19 家纯中文图书馆（每馆 30 本，并可选开启大模型还原罗马拼音书名）
# export OPENAI_API_KEY="sk-..."   # 如需 --llm-enrich，配置任意 OpenAI 兼容接口环境变量
python scripts/harvest.py --source global --limit 30 --out ./output_global

# 4. 指定任意单个或多个图书馆采集（例如哈佛燕京 + 牛津 + 莱顿 + 悉尼）
python scripts/harvest.py --source harvard_us,oxford_uk,leiden_nl,sydney_au --limit 30 --out ./output_custom
```

---

## 4. 输出物与验收标准

每次运行输出单馆 `.jsonl`/`.csv`/`.xlsx`、原始报文 `*_raw.jsonl`、跨馆合并总表 `all_overseas_tcm_union_normalized.xlsx` 及 `harvest_summary.json`。
32 字段标准 Schema、S/A/B 质量分级、奇症怪病三级词表见：[references/schema-and-rare-disease.md](references/schema-and-rare-disease.md)。
