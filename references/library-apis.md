# 全球 19 家海外中文中医古籍开放接口参数与避坑手册

本文档记录 `overseas-tcm-harvester` 全部 **19 家已实网验证 `200 OK` 可用图书馆** 的精确协议、端点参数，以及实测受限/不可用接口的替代方案。

---

## 一、专用开放接口馆藏（5 家）

| `source_code` | 端点 URL | 核心参数与避坑要点 |
| :--- | :--- | :--- |
| `loc_us` | `https://www.loc.gov/books/?fo=json` | `fa=partof:chinese rare book collection`，**不要传 `dates=1000/1911`**（易超时），改客户端过滤；几乎 100% 附 `tile.loc.gov` IIIF 图像 |
| `sbb_berlin_de` | `https://oai.sbb.berlin/` | OAI-PMH 2.0，`metadataPrefix=oai_dc`，集合 `ostasiatica` 与 `ostasiatische.handschriften`；IIIF 固定为 `https://content.staatsbibliothek-berlin.de/dc/{PPN}/manifest` |
| `japan_search_jp` | `https://jpsearch.go.jp/api/item/search/jps-cross` | 聚合内阁文库 (`najda`)、NDL (`dignl`，附 IIIF + OCR)、国书 (`nij19`) 等；必须配合中国经典汉籍书目词与去假名规则排除日本和方书 |
| `internet_archive` | `https://archive.org/advancedsearch.php` | 强制 `language:(chi OR Chinese) AND mediatype:texts`，100% 附 `iiif.archive.org` + `_djvu.txt` OCR |
| `wellcome_uk`（可选） | `https://api.wellcomecollection.org/catalogue/v2/works` | 仅取 `languages=chi` + `workType=a,h`；`production.dates.to` 须为 ISO `1911-12-31` |

---

## 二、Blacklight `.json` 通用引擎馆藏（4 家，见 `scripts/adapters/blacklight.py` 与 `princeton.py`）

| `source_code` | 机构 | 实测可用 JSON 端点 | 响应结构 |
| :--- | :--- | :--- | :--- |
| `princeton_us` | 普林斯顿大学葛思德东亚图书馆 | `https://catalog.princeton.edu/catalog.json` | JSON:API (`data[].attributes`) |
| `columbia_us` | 哥伦比亚大学东亚图书馆（CLIO） | `https://clio.columbia.edu/catalog.json` | Classic Solr (`response.docs[]`) |
| `cornell_us` | 康奈尔大学华生东亚图书馆 | `https://catalog.library.cornell.edu/catalog.json` | Cornell (`response.document[]`) |
| `upenn_us` | 宾夕法尼亚大学图书馆 | `https://find.library.upenn.edu/catalog.json` | JSON:API (`data[].attributes`) |

---

## 三、Ex Libris Primo VE 通用引擎馆藏（11 家，见 `scripts/adapters/primo_ve.py`）

统一调用参数：`scope=MyInstitution&tab=LibraryCatalog&qInclude=facet_lang,exact,chi&sort=date_a&q=any,contains,<中医关键词>`，自动提取 `pnx.display.vertitle`（繁体原题）并清洗 `$$Q` 子字段。

| `source_code` | 机构 | 实测可用 Primo VE 端点 | `vid` 参数 |
| :--- | :--- | :--- | :--- |
| `harvard_us` | 哈佛大学哈佛燕京图书馆（HOLLIS） | `https://hollis.harvard.edu/primaws/rest/pub/pnxs` | `01HVD_INST:HVD2` |
| `berkeley_us` | 加州大学伯克利分校东亚图书馆 | `https://search.library.berkeley.edu/primaws/rest/pub/pnxs` | `01UCS_BER:UCB` |
| `oxford_uk` | 牛津大学博德利图书馆（SOLO） | `https://solo.bodleian.ox.ac.uk/primaws/rest/pub/pnxs` | `44OXF_INST:SOLO` |
| `cambridge_uk` | 剑桥大学图书馆（iDiscover） | `https://idiscover.lib.cam.ac.uk/primaws/rest/pub/pnxs` | `44CAM_INST:44CAM_PROD` |
| `leiden_nl` | 荷兰莱顿大学汉学研究院图书馆 | `https://catalogue.leidenuniv.nl/primaws/rest/pub/pnxs` | `31UKB_LEU:UBL_V1` |
| `toronto_ca` | 加拿大多伦多大学郑裕彤东亚图书馆 | `https://utoronto.primo.exlibrisgroup.com/primaws/rest/pub/pnxs` | `01UTORONTO_INST:UTORONTO` |
| `ubc_ca` | 加拿大 UBC 亚洲图书馆（蒲坂藏书） | `https://ubc.primo.exlibrisgroup.com/primaws/rest/pub/pnxs` | `01UBC_INST:UBC` |
| `sydney_au` | 悉尼大学善本特藏图书馆（锁定 `RBSC`） | `https://sydney.primo.exlibrisgroup.com/primaws/rest/pub/pnxs` | `61USYD_INST:sydney` |
| `anu_au` | 澳大利亚国立大学图书馆 | `https://anu.primo.exlibrisgroup.com/primaws/rest/pub/pnxs` | `61ANU_INST:ANU` |
| `cuhk_hk` | 中国香港中文大学图书馆 | `https://julac-cuhk.primo.exlibrisgroup.com/primaws/rest/pub/pnxs` | `852JULAC_CUHK:CUHK` |
| `ntu_tw` | 中国台湾大学图书馆 | `https://ntu.primo.exlibrisgroup.com/primaws/rest/pub/pnxs` | `886NTU_INST:886NTU_INST` |

---

## 四、SRU + MARCXML 通用引擎馆藏（2 家，见 `scripts/adapters/sru_marc.py`）

| `source_code` | 机构 | 实测可用 SRU 端点 | 协议与亮点 |
| :--- | :--- | :--- | :--- |
| `bsb_munich_de` | 德国巴伐利亚州立图书馆（BSB / MDZ） | `http://bvbr.bib-bvb.de:5661/bvb01sru` | SRU 1.1 + `marcxml`，用拼音书名查询，自动识别 `856$u` 中的 MDZ `bsb` 编号并拼接 IIIF Manifest |
| `onb_at` | 奥地利国家图书馆（ONB Vienna） | `https://obv-at-oenb.alma.exlibrisgroup.com/view/sru/43ACC_ONB` | SRU 1.2 + `marcxml`，支持 `alma.language=chi`，自动提取 `880` 繁体题名及 `data.onb.ac.at/ABO` 高清全文图 |

---

## 五、实测受限/不可用接口记录（严禁绕过，优先用合法替代源）

| 站点 / 接口 | 实测现象 | 合法替代方案 |
| :--- | :--- | :--- |
| Harvard LibraryCloud (`api.lib.harvard.edu/v2/items.json`) | `403 Forbidden` | 已通过 `harvard_us`（HOLLIS Primo VE）+ `internet_archive` 完整平替 |
| BnF Gallica SRU (`gallica.bnf.fr/SRU`) | `403` Cloudflare JS Challenge | 不绕过反爬；可人工导出或走 Europeana 开放接口 |
| Yale Quicksearch (`search.library.yale.edu/catalog.json`) | `403 Forbidden` | 暂不接入 |
| USYD Digital Collections (`digital.library.sydney.edu.au`) | `403 Forbidden` | 已通过 `sydney_au`（Primo VE 锁定 `RBSC`）合法平替 |
| NDL 直连 (`ndlsearch.ndl.go.jp`) / 国书直连 (`kokusho.nijl.ac.jp`) | 超时 / 返回 HTML | 已通过 `japan_search_jp` 完整平替 |
| Stanford SearchWorks / HKU / NUS / Academia Sinica / SOAS | 当前网络 SSL 握手超时/重置 | 后续在可用网络环境下按 `primo_ve.py` 模板加 5 行配置即可一键接入 |
| BSB Munich MDZ (`api.digitale-sammlungen.de/iiif/...`) | `200 OK` IIIF 顶层集合可用，但原 SRU 404 | 可通过 IIIF Collection 或 K10plus SRU 扩展 |
