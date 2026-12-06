# 如何发现并验证新海外图书馆的开放接口（API Discovery Playbook）

当你需要把**尚未内置的新海外图书馆**（如哥伦比亚大学、密歇根大学、剑桥大学、莱顿大学、韩国奎章阁、台湾国图等）纳入采集流程时，按以下 **5 步标准方法论** 查找、探测并验证其开放接口，严禁盲猜或绕过反爬。

---

## 第一步：按“协议优先级阶梯”查找官方开放接口

海外图书馆的开放数据接口高度标准化，按**易用性与稳定性从高到低**排查：

1. **JSON REST Search API（首选）**
   - 检索关键词：`"<library name>" "API" JSON` / `"developer" catalog API` / `"Open Data"`。
   - **Blacklight 通用秘诀（欧美高校杀手锏）**：美国与欧洲大量高校图书馆目录基于开源 **Project Blacklight**（如 Princeton `catalog.princeton.edu`、Columbia `clio.columbia.edu`、Cornell `catalog.library.cornell.edu`、Stanford `searchworks.stanford.edu` 等）。只要在检索 URL 的 `/catalog` 后直接加 **`.json`**，再附上 `f[language_facet][]=Chinese`、`f[format][]=Book`、`range[pub_date_start_sort][end]=1911` 即可直出标准 JSON！
   - **Ex Libris Primo VE 通用秘诀（澳/英/港/新高校杀手锏）**：悉尼大学、墨尔本大学、牛津、港大、中大、新加坡国立大学等普遍使用 Ex Libris Primo VE，公开免认证 JSON 端点统一为 `https://<inst>.primo.exlibrisgroup.com/primaws/rest/pub/pnxs?vid=<VID>&scope=MyInstitution&tab=LibraryCatalog&qInclude=facet_lang,exact,chi&sort=date_a&q=any,contains,<关键词>`，返回 `pnx.display.vertitle`（繁体中文原题名）及 `delivery.bestlocation.libraryCode`（如悉尼大学善本特藏 `RBSC`）！
   - **LOC 类系统**：在检索 URL 后加 `?fo=json`（如 `https://www.loc.gov/books/?fo=json`）。
2. **国家级/跨馆联盟聚合 API（一接口抵十馆）**
   - 当单馆接口不稳定、返回 HTML 或被 WAF 拦截时，优先查其上级联盟聚合库：
     - **日本**：Japan Search REST API（`https://jpsearch.go.jp/api/item/search/jps-cross`），一站覆盖内阁文库、NDL、国书数据库、东大、九大、立命馆 ARC 等；
     - **德国**：K10plus SRU（`https://sru.k10plus.de/opac-de-1`）与 Staatsbibliothek zu Berlin OAI-PMH（`https://oai.sbb.berlin/`）；
     - **欧美综合开放善本**：Internet Archive Advanced Search API（`https://archive.org/advancedsearch.php`），合法汇聚哈佛燕京、普林斯顿、伯克利、国图等大量已数字化中文善本（自带 IIIF + DjVu OCR）；
     - **欧洲**：Europeana Search API / IIIF Registry。
3. **OAI-PMH 2.0（欧洲/德国/数字特藏标配）**
   - 常见域名模式：`https://oai.<library-domain>/` 或 `<domain>/oai`。
   - 探测三连：
     1. `?verb=Identify` → 确认服务存活与管理员规范；
     2. `?verb=ListSets` → 寻找 `ostasiatica`、`chinese`、`eastasia`、`handschriften`、`rare` 等东亚/善本集合；
     3. `?verb=ListRecords&metadataPrefix=oai_dc&set=<setSpec>` → 拉取 Dublin Core XML，用 `<resumptionToken>` 翻页。
4. **SRU / SRW 1.1–1.2（欧美/德国/日本图书馆编目接口）**
   - 常见域名模式：`https://sru.<library-domain>/`。
   - 先请求 `?version=1.1&operation=explain` 查看支持的索引字段（如 `dc.language=chi` 或 `pica.spr=chi`），再用 `operation=searchRetrieve&recordSchema=dc` 查询。
5. **IIIF Presentation API（全文图像与页数线索）**
   - 在图书馆详情页源码或 API JSON 中搜索 `manifest` / `iiif`；
   - 许多馆的 IIIF Manifest URL 具有固定规律（如柏林国家图书馆 `https://content.staatsbibliothek-berlin.de/dc/{PPN}/manifest`、NDL `https://dl.ndl.go.jp/api/iiif/{pid}/manifest.json`、Internet Archive `https://iiif.archive.org/iiif/{identifier}/manifest.json`）。

---

## 第二步：用内置探测脚本做 5 秒实网体检

直接运行本技能附带的 `scripts/probe_api.py`，无需手写临时脚本即可一次探测 Blacklight JSON / OAI-PMH / SRU / IIIF：

```bash
# 自动探测一个新图书馆域名支持的开放协议
python scripts/probe_api.py --url "https://catalog.princeton.edu" --mode auto

# 定向测试 Blacklight JSON + 中文过滤
python scripts/probe_api.py --url "https://catalog.princeton.edu/catalog.json" --mode blacklight --query "本草"

# 定向列出 OAI-PMH 的所有东亚/古籍集合
python scripts/probe_api.py --url "https://oai.sbb.berlin/" --mode oai
```

---

## 第三步：4 项“准入验收”清单（缺一不可）

一个新接口只有同时满足以下 4 项，才值得为其编写适配器：
1. **HTTP 200 且返回结构化数据**：`Content-Type` 为 `application/json` 或 `application/xml`，而非 HTML 登录页或 Cloudflare 拦截页。
2. **支持中文语种过滤（`chi` / `zho` / `Chinese`）**：能在服务端按语种过滤，或在返回字段中明确给出 `language`（避免混入西方汉学论著或日本医家和书）。
3. **可稳定提取核心字段**：至少包含题名、著者或年代、馆内唯一 ID、详情页 URL（最好附带 IIIF 或在线阅读链接）。
4. **合规且可分页**：遵守礼貌限速（`delay >= 0.35s`）、带学术研究 `User-Agent`。若遇 `403 Forbidden` / Cloudflare JS Challenge / 登录墙，**严禁绕过**，应记入 `references/library-apis.md` 的受限清单并改用联盟库或 Internet Archive 镜像。

---

## 第四步：快速封装为新适配器（复用公共引擎）

验证通过后，按以下模板在 `scripts/adapters/<new_source>.py` 中实现 `harvest(limit=30, ...) -> (records, raw_items)`：
1. 复用 `common.py` 的 4 个核心过滤与封装函数：
   - `is_pre_1912(date_str, title)`：严格过滤 1912 年以前（民国以前）；
   - `is_tcm_related(title, subjects, notes)`：精准中医正/负向词表；
   - `is_chinese_language_and_author(title, creator, language_raw, notes)`：严格保证**中文语种（`chi`/`zho`/`Chinese`）且中国医家所著**，自动剔除假名书名、日本和方书与欧美外文汉学书；
   - `normalize_base_title(title)` + `finalize_record(rec, raw_payload)`：按作品去重并自动完成 32 字段映射、S/A/B 分级与奇症怪病标注。
2. 在 `scripts/harvest.py` 的 `ADAPTERS` 字典注册新源；
3. 运行 `--source <new_source> --limit 30` 试采并人工抽检，确认 0 非中文误召回、0 民国后误召回后，将端点参数补录至 `references/library-apis.md`。
