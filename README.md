<div align="center">

# ReJob

> **多平台查岗 · 天眼查/企查查防骗排雷 · 约面备战与高频题库 —— 一套跑在本地的全流程求职 Agent Skill。**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-Standard-green)](https://agentskills.io)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)](#快速开始)
[![Runtime: Antigravity](https://img.shields.io/badge/Runtime-Antigravity-purple)](#快速开始)
[![Co-built with Google Antigravity](https://img.shields.io/badge/Co--built%20with-Google%20Antigravity-4285F4?logo=google&logoColor=white)](https://github.com/google-antigravity)

</div>

---

## 这是什么？

**ReJob** 是基于开源项目 [`RychiiiD/bole-skill`](https://github.com/RychiiiD/bole-skill) 架构借鉴、修复并深度扩展的本地求职助手，采用 **Agent Skill 协议 + Python 代码校验状态机** 设计，所有数据仅保存在本地 `data/`，不上传第三方服务器。

相比原版 `bole-skill`，ReJob 做了两件事：

1. **修复了原版开箱即挂的工程缺陷**：修复 10 个子目录脚本的路径错位、`dedup.py` 与 `pipeline.py` 校验文件名不匹配、Windows GBK 编码报错、清理配置残留，并扩展保留 JD 正文与岗位链接。
2. **补齐求职最容易踩坑的后半程闭环**：
   - **天眼查 / 企查查企业背调防骗排雷**：自动核查经营状态、成立时间、实缴资本、**社保参保人数 vs 宣称规模剪刀差**、经营异常、失信/限高、高频劳动争议与招转培/培训贷/欠薪红旗，附带代码级证据防编造校验，输出 **🟢绿灯 / 🟡黄灯 / 🔴红灯** 评级与逐岗投递建议。
   - **预约面试后全流程备战与题库复盘**：自动关联本地岗位 JD 与企业背调疑点，生成预约后 4 阶段行动 SOP、分岗位高频预测题库、高情商反问面试官清单，支持 1 对 1 模拟面试与面后真题库沉淀。

---

## 核心能力（5 条管线）

| 模块 | 解决什么问题 | 核心产出 |
|------|--------------|----------|
| **1. 多平台岗位采集 (`bole`)** | 在 BOSS直聘 / 猎聘 / 前程无忧 / 智联招聘 / 拉勾真实浏览器采集、去重、按薪资/经验/学历/相关度透明打分 | `position_scored.csv`、`position_report.md` |
| **2. 政府资质交叉核验 (`enterprise` + `enrich`)** | 采集当地专精特新 / 小巨人 / 高新技术企业名录，与岗位公司自动匹配加分并软标记个体户/低质时薪岗 | `position_final.csv`、`enrich_report.md` |
| **3. 天眼查 / 企查查防骗排雷 (`vet`)** | 查公司是否空壳/皮包/欠薪/招转培，防编造证据校验，输出红黄绿评级并结合个人履历给逐岗投递策略 | `vet_report.md`、`job_advice.md`、`position_vetted_preview.csv` |
| **4. 约面备战与真题复盘 (`interview`)** | 约到面试后怎么准备、会问什么问题、反问什么能排雷、1 对 1 模拟面试、面后持续沉淀个人真题库 | `*_prep.md`、`question_bank.md` |
| **5. 代码级管线状态机 (`pipeline`)** | 用 28 项自动校验约束 AI 不跳步、不编造数据、遇登录/验证码严格暂停交由本人处理 | `python scripts/pipeline/pipeline.py self-test` |

---

## 快速开始

### 前置要求
- **Python 3.10+**
- **Google Antigravity**：零额外依赖（不需要 Node.js 或外部浏览器插件），直接复用 Antigravity 内置浏览器子代理完成岗位采集与背调；支持打开目录即用或一键安装为 Antigravity 全局插件。

### 1. 安装方式（任选其一，均可在 Antigravity「插件」面板显示 **ReJob**）

#### 方式 A：直接克隆为 Antigravity 全局插件（最省事，任意工作区可用）

**Windows (PowerShell)：**
```powershell
git clone https://github.com/loxysss/rejob.git "$env:USERPROFILE\.gemini\config\plugins\rejob"
cd "$env:USERPROFILE\.gemini\config\plugins\rejob"
.\setup.ps1
```

**macOS / Linux：**
```bash
git clone https://github.com/loxysss/rejob.git ~/.gemini/config/plugins/rejob
cd ~/.gemini/config/plugins/rejob
bash install.sh
```

#### 方式 B：克隆到任意目录并一键安装插件

**Windows (PowerShell)：**
```powershell
git clone https://github.com/loxysss/rejob.git
cd rejob
.\setup.ps1 -InstallPlugin   # 安装全局插件（或去掉 -InstallPlugin 仅当前目录使用）
```

**macOS / Linux：**
```bash
git clone https://github.com/loxysss/rejob.git
cd rejob
bash install.sh --plugin     # 安装全局插件（或去掉 --plugin 仅当前目录使用）
```

> 安装后如「插件」列表暂未刷出新卡片，刷新界面或重启一次 Antigravity 即可看到 **ReJob**。

初始化脚本会自动：
1. 安装 Python 依赖（`pyyaml`、`requests`、`openpyxl`）
2. 初始化本地 `data/` 目录并复制生成个人履历模板 `data/profile.yaml`（已被 `.gitignore` 忽略，不会上传 GitHub）
3. 运行 `pipeline.py self-test` 验证全部 5 条管线 28 项检查通过

### 2. （可选）填写个人求职档案

编辑 `data/profile.yaml`（由 `profile.example.yaml` 复制生成），填入你的目标城市、岗位、核心技能、代表项目 STAR 案例、期望薪资与避坑底线。不填也可以，直接通过对话告诉 AI 即可。

### 3. 一句话开始使用

在 Antigravity 中打开 `rejob` 目录（或已通过 `-InstallPlugin` / `--plugin` 安装为全局插件后在任意工作区），直接对话：

* **多平台找岗位**
  > 「用 rejob 帮我在上海看看 AI 产品经理的岗位，先跑 BOSS直聘和猎聘」
* **天眼查 / 企查查防骗排雷 + 岗位建议**
  > 「帮我用天眼查和企查查查一下 XX科技有限公司 靠不靠谱，结合这个岗位给我投递建议」
* **预约面试后备战 & 预测面试题**
  > 「我约了 XX公司 AI产品经理的一面，周一下午两点线上，告诉我该怎么准备、会被问哪些问题？」
* **模拟面试与复盘**
  > 「基于这份面试作战包，跟我做 1 对 1 模拟面试」

---

## 仓库结构

```text
rejob/
├── plugin.json                          # Antigravity 原生插件清单
├── assets/logo.svg                      # 插件图标
├── SKILL.md                             # Agent Skill 根目录入口
├── skills/rejob/                        # Antigravity 原生插件 Skill 目录
│   ├── SKILL.md
│   └── references/
│       ├── job-hunt.md                  # 模块 1：多平台检索与评分协议
│       ├── company-vet.md               # 模块 2：天眼查/企查查防骗排雷协议
│       └── interview-prep.md            # 模块 3：约面 SOP、题库与复盘协议
├── .agents/skills/rejob/                # 工作区直接打开时的自动发现入口（与 skills/rejob 同步）
├── config.yaml                          # 评分权重、防骗关键词与风险扣分配置
├── profile.example.yaml                 # 个人求职档案示例模板
├── setup.ps1 / install.sh               # Windows / macOS & Linux 一键初始化（含安装全局插件）
├── requirements.txt
└── scripts/
    ├── pipeline/                        # 5 管线状态机与客观覆盖率报告
    ├── job/                             # 合并 → 去重 → 评分 → 格式化 → 报告
    ├── enterprise/                      # 政府资质名录清洗 → 评分 → 格式化
    ├── enrich/                          # 资质匹配富化 → 低质软标记 → 格式化
    ├── vet/company_vet.py               # ★ 天眼查/企查查防骗排雷 & 逐岗建议引擎
    └── interview/interview_prep.py      # ★ 约面备战作战包、题库预测与复盘沉淀
```

---

## 合规与隐私须知

* **仅用于个人求职参考**，不得用于任何商业爬取或大规模数据采集。
* **绝不绕过验证码与登录校验**：在招聘平台、天眼查或企查查遇到登录/扫码/人机验证时，流程会自动暂停并交由本人在可见浏览器窗口中处理。
* **数据完全本地化**：所有岗位、个人履历（`data/profile.yaml`）、背调证据与面试复盘均保存在本地 `data/`（已列入 `.gitignore`），不向任何第三方上传。

---

## 致谢与开源协议

* 本项目由 **[loxysss](https://github.com/loxysss)** 与 **[Google Antigravity](https://github.com/google-antigravity)** 协作设计与构建。
* 本项目架构设计与基础岗位/企业管线借鉴并衍生自 [`RychiiiD/bole-skill`](https://github.com/RychiiiD/bole-skill)，感谢原作者的精彩工程实践。
* 本项目基于 [MIT License](LICENSE) 开源，按“原样”提供，不附带任何明示或暗示担保。
