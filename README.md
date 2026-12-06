<div align="center">

# Overseas TCM Ancient Books Harvester

**海外流散中文中医古籍开放接口探测与书目采集工具**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](requirements.txt)
[![Libraries: 22](https://img.shields.io/badge/Verified%20Libraries-22-2E8B57.svg)](#已验证馆藏机构一览22-家)
[![Agent Skills](https://img.shields.io/badge/Standard-Agent%20Skills-6E40C9.svg)](SKILL.md)

</div>

---

## 项目简介

`overseas-tcm-harvester` 是一套面向数字人文与中医文献学研究的开源数据采集工具，同时遵循开放的 **Agent Skills** 规范与独立 Python CLI 规范。项目用于探测海外图书馆的公开编目与数字特藏接口，并从全球四大洲共 **22 家已实网验证的图书馆** 批量采集流散海外的中医古籍元数据与开放全文图像线索。

> An open-source Agent Skill and standalone Python CLI for discovering public library APIs (REST JSON, Blacklight, Ex Libris Primo VE, SRU/MARCXML, OAI-PMH, IIIF) and harvesting pre-1912 Chinese-language Traditional Chinese Medicine (TCM) ancient books across 22 verified institutions into a unified 32-field bibliographic schema.

---

## 文献采集口径与设计特点

1. **严格的文献筛选边界**：限定成书或刊刻年代在 **1912 年以前（民国以前）**、著录语种为中文（`chi` / `zho` / `Chinese`）且为中国医家所著的传统医籍。系统内置明清及日本江户年号换算表（如 `萬曆` 对应 1573–1620、`乾隆` 对应 1736–1795），在解析阶段剔除欧美外文汉学论著、含日文假名的日本和方书，以及非医学误召回条目（如清代军政方略与佛经《药师经》）。
2. **多协议统一调度**：同时支持五类图书馆开放协议（`Blacklight JSON` / `Ex Libris Primo VE` / `SRU + MARCXML` / `OAI-PMH 2.0` / `REST JSON`），覆盖全球 22 家收藏机构（详见下文馆藏一览表）。
3. **新馆开放接口探测工作流**：附带 [接口发现手册](references/api-discovery-playbook.md) 与探测脚本 `scripts/probe_api.py`，可按标准协议阶梯检验任意新图书馆是否提供公开结构化接口与中文语种分面。
4. **标准化 32 字段与专题标注**：所有馆藏记录统一映射为 32 字段结构（支持 JSONL / CSV / Excel 三种导出格式并归档原始报文 `*_raw.jsonl`），按全文图像与元数据完整度划分 `S` / `A` / `B` 三级优先级，同时标注奇症怪病与疑难杂病专题标签（`core_monograph` / `high_relevance` / `symptom_linked`）。
5. **合规访问原则**：全部适配器均调用各馆公开开放接口并设置礼貌访问间隔，不绕过 Cloudflare、WAF 或登录限制。

---

## 兼容平台与安装

本仓库根目录包含符合 Agent Skills 规范的 `SKILL.md` 及配套脚本，跨平台兼容国内外主流 AI 编程与智能体客户端（如 **WorkBuddy / CodeBuddy / Trae / Cursor / Antigravity / Claude Code / Codex**），也可脱离 AI 客户端作为独立 Python 工具运行。

### 方式一：安装为 Agent Skill

```bash
# 通过 skills CLI 安装（支持兼容 Agent Skills 规范的客户端）
npx skills add Amerio0902/overseas-tcm-harvester
```

或手动克隆至本机客户端的 Skills 目录（适用于 WorkBuddy / CodeBuddy / Trae / Antigravity / Claude Code 等）：

```bash
# macOS / Linux
git clone https://github.com/Amerio0902/overseas-tcm-harvester.git ~/.agents/skills/overseas-tcm-harvester

# Windows (PowerShell)
git clone https://github.com/Amerio0902/overseas-tcm-harvester.git "$HOME\.agents\skills\overseas-tcm-harvester"
```

安装 Python 依赖（`pip install -r requirements.txt`）后，在客户端对话中直接提出需求（例如「从哈佛燕京与牛津博德利各采集 30 部中医古籍」或「探测某图书馆的开放接口」）即可调用本技能。

### 方式二：作为独立 Python CLI 使用

```bash
git clone https://github.com/Amerio0902/overseas-tcm-harvester.git
cd overseas-tcm-harvester
pip install -r requirements.txt

# 1. 查看全部 22 家已支持图书馆代码
python scripts/harvest.py --list-sources

# 2. 采集 5 家核心全文与善本馆藏（每馆 30 部）
python scripts/harvest.py --source core --limit 30 --out ./output

# 3. 采集全部 21 家纯中文核心与扩展馆藏（每馆 30 部）
python scripts/harvest.py --source global --limit 30 --out ./output_global

# 4. 大批量深度采集（开启 --deep 自动多页翻页，--max-per-work 0 保留同书不同朝代刻本）
python scripts/harvest.py --source harvard_us,princeton_us,berkeley_us --limit 300 --deep --max-per-work 0 --out ./output_deep

# 5. 指定若干目标机构采集（以悉尼大学善本特藏、牛津博德利与奥地利国家图书馆为例）
python scripts/harvest.py --source sydney_au,oxford_uk,onb_at --limit 30 --out ./output_custom

# 6. 探测新图书馆是否开放 Blacklight / OAI-PMH / SRU 接口
python scripts/probe_api.py --url "https://catalog.princeton.edu" --mode auto
```

### 可选：调用大模型还原罗马拼音题名

部分欧美馆藏以威妥玛拼音或汉语拼音著录中文题名（如 `Yi fang hui bian`）。如需自动还原规范中文题名与著者，可配置任意 OpenAI 兼容接口的环境变量后追加 `--llm-enrich` 参数：

```bash
export OPENAI_BASE_URL="https://api.openai.com/v1"
export OPENAI_API_KEY="sk-your-key"
export OPENAI_MODEL="gpt-4o-mini"

python scripts/harvest.py --source core --limit 30 --llm-enrich --out ./output
```

---

## 已验证馆藏机构一览（22 家）

| 区域 | `source_code` | 馆藏机构与特藏 | 接入协议 |
| :--- | :--- | :--- | :--- |
| 北美 | `loc_us` | 美国国会图书馆（Chinese Rare Book Collection） | REST JSON + IIIF |
| 北美 | `harvard_us` | 美国哈佛大学哈佛燕京图书馆（HOLLIS） | Ex Libris Primo VE |
| 北美 | `princeton_us` | 美国普林斯顿大学葛思德东亚图书馆 | Blacklight `.json` |
| 北美 | `berkeley_us` | 美国加州大学伯克利分校东亚图书馆 | Ex Libris Primo VE |
| 北美 | `columbia_us` | 美国哥伦比亚大学东亚图书馆（CLIO） | Blacklight `.json` |
| 北美 | `cornell_us` | 美国康奈尔大学华生东亚图书馆（Wason） | Blacklight `.json` |
| 北美 | `upenn_us` | 美国宾夕法尼亚大学图书馆 | Blacklight `.json` |
| 北美 | `toronto_ca` | 加拿大多伦多大学郑裕彤东亚图书馆（慕氏藏书） | Ex Libris Primo VE |
| 北美 | `ubc_ca` | 加拿大不列颠哥伦比亚大学亚洲图书馆（蒲坂藏书） | Ex Libris Primo VE |
| 欧洲 | `sbb_berlin_de` | 德国柏林国家图书馆（文树德中医手抄本特藏） | OAI-PMH + IIIF |
| 欧洲 | `bsb_munich_de` | 德国巴伐利亚州立图书馆（BSB / MDZ） | SRU 1.1 + MARCXML |
| 欧洲 | `onb_at` | 奥地利国家图书馆（ONB Vienna） | SRU 1.2 + MARCXML + ABO |
| 欧洲 | `oxford_uk` | 英国牛津大学博德利图书馆（SOLO） | Ex Libris Primo VE |
| 欧洲 | `cambridge_uk` | 英国剑桥大学图书馆（iDiscover） | Ex Libris Primo VE |
| 欧洲 | `leiden_nl` | 荷兰莱顿大学汉学研究院图书馆 | Ex Libris Primo VE |
| 欧洲 | `wellcome_uk` | 英国威康图书馆（纯中文子集，可选） | Catalogue API v2 |
| 东亚 | `japan_search_jp` | 日本数字档案联合库·中国汉籍医书（内阁文库 / NDL / 国书） | Japan Search REST + IIIF |
| 东亚 | `cuhk_hk` | 中国香港中文大学图书馆 | Ex Libris Primo VE |
| 东亚 | `ntu_tw` | 中国台湾大学图书馆 | Ex Libris Primo VE |
| 大洋洲 | `sydney_au` | 澳大利亚悉尼大学善本特藏图书馆（USYD RBSC） | Ex Libris Primo VE |
| 大洋洲 | `anu_au` | 澳大利亚国立大学图书馆 | Ex Libris Primo VE |
| 国际开放库 | `internet_archive` | Internet Archive 纯中文开放古籍馆藏 | Advanced Search + IIIF + OCR |

---

## 仓库结构与参考文档

```text
overseas-tcm-harvester/
├── SKILL.md                               # Agent Skill 主指令与工作流
├── references/
│   ├── api-discovery-playbook.md          # 新图书馆开放接口发现与验收指南
│   ├── library-apis.md                    # 22 家图书馆端点参数与受限接口记录
│   └── schema-and-rare-disease.md         # 32 字段规范、分级规则与奇症怪病词表
└── scripts/
    ├── common.py                          # 年代解析、纯中文筛选、分级与导出模块
    ├── harvest.py                         # 统一 CLI 采集入口
    ├── probe_api.py                       # 新馆开放协议探测脚本
    └── adapters/                          # 各协议通用引擎与专用适配器
```

---

## 许可与引用

本项目基于 [MIT License](LICENSE) 开源，仅供学术研究与古籍书目整理使用。采集或使用数据时，请遵守各收藏机构的开放数据许可条款与访问速率限制。

如在论文或研究项目中使用本工具，可参考以下 BibTeX 格式引用：

```bibtex
@software{overseas_tcm_harvester_2026,
  author  = {Amerio0902},
  title   = {overseas-tcm-harvester: Open API Discovery and Harvesting Toolkit for Overseas Chinese TCM Ancient Books},
  year    = {2026},
  url     = {https://github.com/Amerio0902/overseas-tcm-harvester}
}
```
