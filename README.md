# Overseas TCM Ancient Books Harvester (`overseas-tcm-harvester`)

一个面向 **Agent Skills**（Antigravity / Claude Code / Cursor / Codex）与独立 Python CLI 的开源工具：用于**发现海外图书馆开放接口**，并从全球 **20 家已实网验证可用的海外及港澳台知名图书馆** 批量采集 **1912 年以前（民国以前）、中文语种（`chi`/`zho`/`Chinese`）、中国医家所著** 的流散中医古籍元数据与开放全文图像/OCR 线索。

> An Agent Skill & standalone Python CLI for discovering open library APIs (Blacklight JSON, Ex Libris Primo VE, REST, OAI-PMH, SRU, IIIF) and harvesting pre-1912 Chinese-language Traditional Chinese Medicine (TCM) ancient books across 20 verified global libraries into a unified 32-field schema (`.jsonl` / `.csv` / `.xlsx`).

---

## 核心特性 / Key Features

- **20 家全球重镇图书馆开箱即用**：覆盖北美（美国国会、哈佛燕京、普林斯顿葛思德、加州伯克利、哥伦比亚、康奈尔、宾大、多伦多、UBC 蒲坂）、欧洲（牛津博德利、剑桥、德国柏林国家图书馆文树德特藏、荷兰莱顿、英国威康纯中文子集）、东亚（日本内阁文库/NDL/国书、香港中文大学、台湾大学）、大洋洲（悉尼大学善本特藏 RBSC、澳国立）及 Internet Archive。
- **内置新馆开放接口发现手册与 5 秒探测脚本**（`references/api-discovery-playbook.md` & `scripts/probe_api.py`），教你按标准协议阶梯快速接入任意新图书馆。
- **严格纯中文 + 中国医家 + 1912 年前过滤**：自动解析明清与日本江户年号（如 `萬曆`、`乾隆`、`光緒`），严格排除欧美外文汉学论著、日文假名及日本和方书、以及非医学误召回（如方略、佛经《药师经》）。
- **统一 32 字段结构与质量/奇症怪病标注**：自动输出 `priority_tier`（`S`/`A`/`B`，优先开放 IIIF 全文图与 OCR）、三级奇症怪病/罕见病标签（`core_monograph` / `high_relevance` / `symptom_linked`），并保留原始报文 `*_raw.jsonl`。
- **合规优先**：仅调用各馆公开开放接口（JSON REST / Primo VE / Blacklight `.json` / OAI-PMH / IIIF），不绕过任何 Cloudflare / WAF / 登录墙。

---

## 安装与使用 / Installation & Usage

### 方式 1：作为 Agent Skill 安装（推荐，支持 Antigravity / Claude Code / Codex）

```bash
# 使用 skills CLI 一键安装
npx skills add amerio0902/overseas-tcm-harvester
```

或直接克隆到你的全局 Skills 目录：

```bash
# macOS / Linux
git clone https://github.com/amerio0902/overseas-tcm-harvester.git ~/.agents/skills/overseas-tcm-harvester

# Windows (PowerShell)
git clone https://github.com/amerio0902/overseas-tcm-harvester.git "$HOME\.agents\skills\overseas-tcm-harvester"
```

安装依赖后，在对话中直接说「从哈佛燕京、牛津和柏林国家图书馆各采 30 本中医古籍」或「帮我探测某某图书馆的开放接口」即可自动触发本技能。

### 方式 2：作为独立 Python 命令行工具使用

```bash
git clone https://github.com/amerio0902/overseas-tcm-harvester.git
cd overseas-tcm-harvester
pip install -r requirements.txt

# 1. 查看全部 20 家支持的图书馆代码
python scripts/harvest.py --list-sources

# 2. 采集 5 家核心全文/善本馆（每馆 30 本）
python scripts/harvest.py --source core --limit 30 --out ./output

# 3. 一键采集全球 19 家纯中文图书馆（每馆 30 本）
python scripts/harvest.py --source global --limit 30 --out ./output_global

# 4. 指定任意馆藏采集（如悉尼大学善本特藏 + 牛津博德利 + 莱顿大学）
python scripts/harvest.py --source sydney_au,oxford_uk,leiden_nl --limit 30 --out ./output_custom

# 5. 探测一家新图书馆是否支持 Blacklight / OAI-PMH / SRU 开放接口
python scripts/probe_api.py --url "https://catalog.princeton.edu" --mode auto
```

### 可选：启用大模型书名还原 (`--llm-enrich`)

部分海外馆藏以罗马拼音著录中文书名（如 `Yi fang hui bian`），可配置任意 OpenAI 兼容 API 环境变量自动还原规范中文题名与著者：

```bash
export OPENAI_BASE_URL="https://api.openai.com/v1"   # 或 DeepSeek / Qwen 等兼容端点
export OPENAI_API_KEY="sk-your-key"
export OPENAI_MODEL="gpt-4o-mini"

python scripts/harvest.py --source core --limit 30 --llm-enrich --out ./output
```

---

## 支持的 20 家图书馆一览

| 地区 | `source_code` | 机构与特藏 | 协议 |
| :--- | :--- | :--- | :--- |
| 北美 | `loc_us` | 美国国会图书馆（Chinese Rare Book Collection） | REST JSON + IIIF |
| 北美 | `harvard_us` | 美国哈佛大学哈佛燕京图书馆（HOLLIS） | Ex Libris Primo VE |
| 北美 | `princeton_us` | 美国普林斯顿大学葛思德东亚图书馆 | Blacklight `.json` |
| 北美 | `berkeley_us` | 美国加州大学伯克利分校东亚图书馆 | Ex Libris Primo VE |
| 北美 | `columbia_us` | 美国哥伦比亚大学东亚图书馆（CLIO） | Blacklight `.json` |
| 北美 | `cornell_us` | 美国康奈尔大学华生东亚图书馆（Wason） | Blacklight `.json` |
| 北美 | `upenn_us` | 美国宾夕法尼亚大学图书馆 | Blacklight `.json` |
| 北美 | `toronto_ca` | 加拿大多伦多大学郑裕彤东亚图书馆（慕氏藏书） | Ex Libris Primo VE |
| 北美 | `ubc_ca` | 加拿大 UBC 亚洲图书馆（蒲坂藏书） | Ex Libris Primo VE |
| 欧洲 | `sbb_berlin_de` | 德国柏林国家图书馆（文树德中医手抄本特藏） | OAI-PMH + IIIF |
| 欧洲 | `oxford_uk` | 英国牛津大学博德利图书馆（SOLO） | Ex Libris Primo VE |
| 欧洲 | `cambridge_uk` | 英国剑桥大学图书馆（iDiscover） | Ex Libris Primo VE |
| 欧洲 | `leiden_nl` | 荷兰莱顿大学汉学研究院图书馆 | Ex Libris Primo VE |
| 欧洲 | `bsb_munich_de` | 德国巴伐利亚州立图书馆（BSB / MDZ） | SRU + MARCXML |
| 欧洲 | `onb_at` | 奥地利国家图书馆（ONB Vienna） | SRU + MARCXML + ABO |
| 欧洲 | `wellcome_uk` | 英国威康图书馆·纯中文子集（可选） | Catalogue API v2 |
| 东亚 | `japan_search_jp` | 日本数字档案联合库·中国汉籍医书（内阁文库/NDL/国书） | Japan Search REST + IIIF |
| 东亚 | `cuhk_hk` | 中国香港中文大学图书馆 | Ex Libris Primo VE |
| 东亚 | `ntu_tw` | 中国台湾大学图书馆 | Ex Libris Primo VE |
| 大洋洲 | `sydney_au` | 澳大利亚悉尼大学善本特藏图书馆（USYD RBSC） | Ex Libris Primo VE |
| 大洋洲 | `anu_au` | 澳大利亚国立大学图书馆 | Ex Libris Primo VE |
| 全球 | `internet_archive` | Internet Archive 纯中文开放古籍馆藏 | Advanced Search + IIIF + OCR |

---

## 文档目录

- [SKILL.md](SKILL.md)：Agent Skill 主指令与工作流
- [references/api-discovery-playbook.md](references/api-discovery-playbook.md)：如何发现并验证任意新图书馆开放接口的 5 步指南
- [references/library-apis.md](references/library-apis.md)：20 家图书馆精确端点参数与受限接口避坑记录
- [references/schema-and-rare-disease.md](references/schema-and-rare-disease.md)：32 字段映射规范、S/A/B 分级与奇症怪病词表

## License

MIT License. 本工具仅用于学术研究与古籍目录整理，使用时请遵守各图书馆开放数据许可与访问速率限制。
