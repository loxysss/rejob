# ReJob 模块 3：预约面试后全流程备战、题库预测与复盘协议

在仓库根目录执行下列命令。核心脚本：`scripts/interview/interview_prep.py`。

## 执行流程

### Step 1 — 登记面试（自动关联岗位库与企业背调）
向用户确认：公司名、岗位名、轮次（一面/二面/HR面）、时间、面试形式（线上/线下及地址）与 JD 内容。运行：
```bash
python scripts/interview/interview_prep.py register \
  --company "公司名" \
  --role "岗位名" \
  --time "2026-12-28 14:30" \
  --round "一面" \
  --mode "线上面试" \
  --jd "JD文本（如有）"
```

### Step 2 — 赴面前安全复核
若 `register` 提示该公司尚未做天眼查/企查查背调，提醒用户或立刻执行一次轻量背调（见 [company-vet.md](./company-vet.md)）：重点核对存续状态、参保人数、劳动仲裁黑历史以及面试地址与注册/公开办公地址是否一致。

### Step 3 — 检索公司业务与真实面经
使用 WebSearch 检索：
1. `"{公司名} 主营业务 核心产品 商业模式 近期新闻"`
2. `"{公司名} {岗位名} 面经 OR 面试题 OR 笔试"`

整理 3~6 道结合该公司业务、JD 硬要求与真实面经的专属定制题，写入 `data/interview/custom_qs.json`：
```json
{
  "company_specific_questions": [
    {
      "q": "具体预测题目",
      "source": "来自该公司面经 / JD核心要求",
      "tip": "结合用户履历的高分答题思路与避坑点"
    }
  ]
}
```

### Step 4 — 生成面试作战包（`*_prep.md`）
```bash
python scripts/interview/interview_prep.py prep --id int-001 --extra-json data/interview/custom_qs.json
```
向用户呈现作战包核心内容并附文件链接：
1. **预约面试后该怎么做（4 阶段 SOP）**：
   - T0 立刻确认（轮次/时长/面试官角色/地址核验与防骗 4 条铁律）
   - T-24~48h 深度备战（公司产品体验、JD 前 3 硬要求映射 STAR 案例、1min/3min 自我介绍）
   - 面试当天控场节奏与记录要点
   - 面后 24h 复盘跟进与 Offer 六要素书面核对
2. **高频面试题预测**：破冰动机 + 岗位核心专业题 + JD 关键词定向追问 + 公司真实面经定制题 + HR 谈薪压价应对（每题含考察意图、高分框架、避坑点）。
3. **高情商反问面试官清单**：业务探底题 + 把天眼查/企查查背调黄灯疑点转化的委婉核实题。

### Step 5 — 模拟面试 & 面后复盘沉淀
- **1 对 1 模拟面试**：询问用户是否开练；每次只出一道题，等用户回答后按「结构清晰度 / 量化证据 / 岗位契合度 / 潜在追问漏洞」四维点评并给示范改写版。
- **面后复盘**：面试结束后录入真实被问题目与反馈，持续沉淀到 `data/interview/question_bank.md`：
  ```bash
  python scripts/interview/interview_prep.py review \
    --id int-001 \
    --asked "真题1|真题2|真题3" \
    --feedback "卡壳点与改进方案" \
    --score 8 \
    --status "waiting"
  ```
