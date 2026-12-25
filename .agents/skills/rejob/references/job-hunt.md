# ReJob 模块 1：多平台岗位检索、去重与评分协议

在仓库根目录执行下列命令。

## 核心约束

1. **禁止用纯搜索编造岗位**：招聘岗位必须通过浏览器工具（Antigravity `browser` 子代理或 Playwright MCP）在真实页面采集并落盘为 JSON（写入 `_meta.tool_used = "antigravity_browser"` 或 `"mcp"`）。
2. **登录/验证码暂停**：遇到登录弹窗、扫码或滑块验证，立即暂停并请用户在可见浏览器中手动完成，完成后再继续，绝不尝试绕过。
3. **保留 JD 与链接**：尽量提取 `title`、`company`、`salary`、`experience`、`education`、`location`、`benefits`、`company_size`、`financing_stage`、`job_url`、`job_description`，为后续防骗背调和面试题预测提供依据。
4. **客观汇报**：采集完成后运行 `collect_report.py` 原文展示覆盖情况。

## 执行流程

### Step 1 — 意图确认 (`confirm_mode`)
1. 从用户对话提取 `city`（目标城市）、`title_keywords`（目标岗位）、`search_keywords`（2~3 个检索词）、`platforms`（支持 `boss`/`liepin`/`51job`/`zhaopin`/`lagou`，用户可指定优先跑哪几个）、`preferences`（薪资/经验/学历/相关度权重偏好）。
2. 缺少城市或岗位时先追问确认；确认后写入 `data/.bole_context.json`（含 `_meta.confirmed_by_user: true`）。

### Step 2 — 真实浏览器采集 (`collect`)
主流平台入口：
- 猎聘：`https://www.liepin.com/zhaopin/`
- 前程无忧：`https://we.51job.com/pc/search`
- 智联招聘：`https://www.zhaopin.com/sou/`
- 拉勾：`https://www.lagou.com/`
- BOSS直聘：`https://www.zhipin.com/`

执行要点：
1. 在页面 UI 中切换到目标城市并输入关键词搜索，不要在 URL 中硬编码易失效的城市参数。
2. 控制采集频率（单平台每轮先采 1~5 页，按用户确认再决定是否继续翻页）；每次翻页前可运行 `python scripts/pipeline/pipeline.py rate-tick <source_id>`。
3. 每页结果保存到 `data/position/raw/{source}_{keyword}_page{N}.json`：
   ```json
   {
     "source": "boss",
     "keyword": "AI产品经理",
     "city": "上海",
     "page": 1,
     "totalPages": 3,
     "totalCount": 45,
     "collect_time": "2026-12-25",
     "note": "",
     "_meta": { "tool_used": "antigravity_browser" },
     "jobs": [
       {
         "title": "高级AI产品经理",
         "company": "某某科技有限公司",
         "salary": "25k-40k·15薪",
         "experience": "3-5年",
         "education": "本科",
         "location": "浦东新区",
         "company_size": "100-499人",
         "financing_stage": "B轮",
         "benefits": "五险一金、双休、年终奖",
         "job_url": "https://...",
         "job_description": "负责..."
       }
     ]
   }
   ```
4. 运行客观覆盖报告：
   ```bash
   python scripts/pipeline/collect_report.py --config config.yaml
   ```

### Step 3 — 合并、去重、评分与报告
```bash
python scripts/job/merge_raw.py
python scripts/job/dedup.py --config config.yaml
python scripts/job/score.py --config config.yaml
python scripts/job/format.py --config config.yaml
python scripts/job/report.py --config config.yaml
```
如需同时叠加当地政府公示的企业资质名录（专精特新 / 高新技术企业 / 小巨人），继续运行：
```bash
python scripts/enterprise/enterprise_clean.py
python scripts/enterprise/enterprise_score.py --config config.yaml
python scripts/enterprise/enterprise_format.py --config config.yaml
python scripts/enrich/enrich.py --config config.yaml
python scripts/enrich/final_filter.py --config config.yaml
python scripts/enrich/enrich_format.py --config config.yaml
```

### Step 4 — 衔接背调排雷
展示 Top 岗位排序后，引导进入 [company-vet.md](./company-vet.md) 对候选公司做天眼查/企查查防骗核验并产出逐岗投递建议。
