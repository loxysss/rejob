---
name: rejob
description: >-
  ReJob 本地求职全流程助手（基于 bole-skill 架构重构增强）。当用户需要在 BOSS直聘、猎聘、前程无忧、智联招聘、拉勾等求职平台检索并对比岗位、
  用天眼查/企查查/全网口碑核查公司防骗排雷并给出逐岗投递建议，或在预约到面试后询问该怎么准备、会被问哪些问题、需要模拟面试或面后复盘时，使用此技能。
---

# ReJob — 本地求职全流程助手

## 运行目录自动定位

执行 Python 脚本前，按以下优先级确定 `$REJOB_ROOT`：
1. 若当前工作区根目录下存在 `scripts/vet/company_vet.py`，则 `$REJOB_ROOT` = 当前工作区根目录；
2. 若当前工作区子目录 `rejob/scripts/vet/company_vet.py` 存在，则 `$REJOB_ROOT` = `<workspace>/rejob`；
3. 否则使用本插件内置目录：Windows 为 `%USERPROFILE%\.gemini\config\plugins\rejob`，macOS/Linux 为 `~/.gemini/config/plugins/rejob`。

所有运行数据保存在 `$REJOB_ROOT/data/`，全程本地化，不上传任何第三方。

## 能力路由（按用户意图按需读取对应子协议）

| 场景 | 典型触发说法 | 详细执行协议 |
|------|--------------|--------------|
| **1. 多平台岗位检索与评分** | “帮我在 XX 城市找 XX 岗位 / 搜 BOSS、猎聘、智联 / 对比职位” | [references/job-hunt.md](./references/job-hunt.md) |
| **2. 天眼查/企查查防骗排雷 & 逐岗建议** | “查一下 XX 公司靠不靠谱 / 防止骗子公司 / 给这些岗位提投递建议” | [references/company-vet.md](./references/company-vet.md) |
| **3. 约面全流程准备、题库预测与复盘** | “约了 XX 公司面试该怎么做 / 会被问什么问题 / 模拟面试 / 面试复盘” | [references/interview-prep.md](./references/interview-prep.md) |

> 执行前请先阅读对应模块的 `references/*.md` 协议文件，再按步骤运行脚本与校验。

## 全局铁律（所有场景必须遵守）

1. **真实采集、绝不编造**：
   - 招聘岗位必须通过 Antigravity 内置 `browser` 子代理在真实页面采集并落盘 JSON（标注 `_meta.tool_used = "antigravity_browser"`），禁止仅用 WebSearch 凭空拼凑岗位列表。
   - 企业工商与风险数据必须附带天眼查、企查查、国家企业信用信息公示系统或真实口碑摘录 `snippets`，并经 `scripts/vet/company_vet.py verify-evidence` 代码核验；查不到的字段如实标注“未查到/需登录后复核”。
2. **绝不绕过登录与人机验证**：在招聘网站、天眼查或企查查遇到登录弹窗、扫码或验证码时，立即暂停并请用户在可见浏览器窗口中手动完成，完成后继续。
3. **代码门禁驱动**：采集覆盖率由 `scripts/pipeline/collect_report.py` 客观生成，防骗评级由 `scripts/vet/company_vet.py` 确定性引擎计算，面试备战与真题复盘由 `scripts/interview/interview_prep.py` 落盘，管线状态校验由 `scripts/pipeline/pipeline.py` 把关。
4. **个人履历联动**：若 `$REJOB_ROOT/data/profile.yaml` 存在，自动读取用户的目标岗位、核心技能、代表项目 STAR 案例与期望薪资，用于个性化投递建议与面试答题定制。

## 常用命令速查（在 `$REJOB_ROOT` 下执行）

```bash
# 查看 5 条管线状态 / 运行全量自检
python scripts/pipeline/pipeline.py status
python scripts/pipeline/pipeline.py self-test

# 岗位合并 → 去重 → 评分 → 格式化 → 报告
python scripts/job/merge_raw.py
python scripts/job/dedup.py --config config.yaml
python scripts/job/score.py --config config.yaml
python scripts/job/format.py --config config.yaml
python scripts/job/report.py --config config.yaml

# 天眼查/企查查防骗背调 → 合并岗位表 → 生成逐岗投递建议
python scripts/vet/company_vet.py prepare --top 15
python scripts/vet/company_vet.py verify-evidence --input data/vet/vet_evidence.json
python scripts/vet/company_vet.py merge
python scripts/vet/company_vet.py advise --top 15

# 约面登记 → 生成面试作战包与预测题库 → 面后复盘沉淀
python scripts/interview/interview_prep.py register --company "公司名" --role "岗位名" --time "时间" --round "一面"
python scripts/interview/interview_prep.py prep --id int-001
python scripts/interview/interview_prep.py review --id int-001 --asked "题1|题2" --feedback "复盘" --score 8
```
