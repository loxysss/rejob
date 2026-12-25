# ReJob — Agent 项目指令（Antigravity / Claude Code 通用）

本项目为本地求职全流程助手 **ReJob**（基于 `bole-skill` 架构重构与增强），采用 **Skill 协议 + Python 代码校验状态机** 模式运行。

## 核心技能入口

- 主技能：`.claude/skills/rejob/SKILL.md`（与 `.agents/skills/rejob/SKILL.md` 保持一致）
- 子协议：
  1. 多平台岗位采集与评分：`references/job-hunt.md`
  2. 天眼查/企查查防骗排雷与逐岗建议：`references/company-vet.md`
  3. 约面全流程备战、题库预测与复盘：`references/interview-prep.md`

## 硬性执行原则

1. **绝不编造岗位或企业工商数据**：岗位须来自真实浏览器页面采集，企业风险结论须附天眼查/企查查/公示系统或真实搜索原文 `snippets`，并经 `scripts/vet/company_vet.py verify-evidence` 校验。
2. **遇登录/扫码/验证码必须暂停**：交由用户在可见浏览器窗口手动处理，绝不绕过反爬或人机校验。
3. **所有数据保存在本地 `data/`**：不上传至任何外部第三方服务。
4. **管线验收与自检**：可通过 `python scripts/pipeline/pipeline.py status` 与 `python scripts/pipeline/pipeline.py self-test` 校验全部 5 条管线（`bole` / `enterprise` / `enrich` / `vet` / `interview`）。

## 环境说明

- **Antigravity**：直接打开本仓库目录即可自动发现 `.agents/skills/rejob`，使用内置浏览器子代理执行页面采集与背调，仅需 Python 3.10+。
- **Claude Code**：支持使用 `.mcp.json` 中的 Playwright MCP 进行浏览器操作（需 Node.js + Chrome，可运行 `python scripts/install/configure_mcp.py` 检测）。
