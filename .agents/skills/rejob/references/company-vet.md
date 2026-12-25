# ReJob 模块 2：天眼查 / 企查查防骗排雷与逐岗投递建议协议

在仓库根目录执行下列命令。核心脚本：`scripts/vet/company_vet.py`。

## 核心约束

1. **证据驱动、禁止编造**：工商状态、成立日期、实缴资本、参保人数、经营异常、失信/限高与劳动争议必须来自天眼查/企查查/国家企业信用信息公示系统或真实搜索摘录，原样写入 `snippets`。未查到如实留空。
2. **禁止绕过登录或验证码**：在 `tianyancha.com` / `qcc.com` 遇到登录墙或人机校验时，暂停并请用户在可见浏览器窗口自行完成后继续。

## 执行流程

### Step 1 — 生成待背调队列
- 衔接岗位表 Top N 公司：
  ```bash
  python scripts/vet/company_vet.py prepare --top 15
  ```
- 指定单家或多家公司快速排雷（无需先跑岗位采集）：
  ```bash
  python scripts/vet/company_vet.py prepare --companies "公司A全称,公司B全称"
  ```
输出 `data/vet/vet_queue.json`，内含每家公司的天眼查/企查查查询 URL 与避雷检索词。

### Step 2 — 双通道核查（天眼查/企查查 + 全网避雷口碑）
1. **工商与司法核查（浏览器访问天眼查 / 企查查）**：
   重点提取 8 项防骗指标：
   - 经营状态（存续/在业 vs 注销/吊销/停业/迁出）
   - 成立日期、注册资本与实缴资本
   - **社保参保人数**（对比招聘页宣称规模，识别空壳/皮包/关联代缴）
   - 经营异常名录（重点看是否“通过登记的住所无法联系”）
   - 失信被执行人 / 限制高消费 / 终本案件
   - 劳动争议 / 劳动合同纠纷 / 追索劳动报酬案件数（欠薪/裁员预警）
   - 司法案件总数与行政处罚记录
   - 注册地址与实际办公/面试地址是否明显异常
2. **全网口碑排雷（WebSearch）**：
   搜索 `"{公司名} 避雷 OR 骗局 OR 欠薪 OR 招转培 OR 仲裁 OR 拖欠工资 OR 面试"`，排查培训贷、收费/押金、挂羊头卖狗肉、单休/大小周伪装等红旗。

### Step 3 — 落盘证据并运行代码校验、评级与建议生成
将提取结果与原始 `snippets` 写入 `data/vet/vet_evidence.json`：
```json
{
  "companies": [
    {
      "company_name": "招聘页公司名",
      "full_name": "工商登记全称",
      "sources_checked": ["tianyancha", "qichacha", "websearch"],
      "operating_status": "存续",
      "founded_date": "2019-06-15",
      "registered_capital": "1000万人民币",
      "paid_in_capital": "500万人民币",
      "insured_count": 87,
      "legal_representative": "张三",
      "business_anomaly_count": 0,
      "business_anomaly_details": [],
      "dishonest_executor_count": 0,
      "high_consumption_limit_count": 0,
      "final_case_count": 0,
      "labor_dispute_count": 0,
      "judicial_case_count": 1,
      "admin_penalty_count": 0,
      "reputation_notes": "全网口碑客观摘要",
      "snippets": [
        "天眼查/企查查页面原文摘录...",
        "WebSearch 口碑原文摘录..."
      ]
    }
  ]
}
```
依次执行校验、合并与逐岗建议：
```bash
python scripts/vet/company_vet.py verify-evidence --input data/vet/vet_evidence.json
python scripts/vet/company_vet.py merge
python scripts/vet/company_vet.py advise --top 15
```

### Step 4 — 交付排雷结论与逐岗投递建议
基于 `data/vet/vet_report.md` 与 `data/vet/job_advice.md`（结合 `data/profile.yaml`），清晰呈现：
1. **红黄绿安全评级**：高危公司点明具体红旗证据；黄灯公司列出必核实疑点；绿灯公司给出安全与资质亮点。
2. **逐岗投递策略**：投递优先级、简历针对性修改项、谈薪报价锚点、沟通/面试前必问排雷问题。
