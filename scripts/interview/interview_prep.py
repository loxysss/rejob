"""
伯乐本地增强版 — 面试全流程备战、题库预测与复盘沉淀引擎

用法:
  python scripts/interview/interview_prep.py register --company "XX科技" --role "AI产品经理" \
      --time "2026-12-28 14:30" --round "一面" --mode "线上腾讯会议" [--jd "..."] [--url "..."]
  python scripts/interview/interview_prep.py prep --id int-001 [--profile data/profile.yaml] [--extra-json data/interview/custom_qs.json]
  python scripts/interview/interview_prep.py review --id int-001 --asked "问题1|问题2" --feedback "反馈..." --status "通过"
  python scripts/interview/interview_prep.py list
"""

import argparse
import csv
import json
import os
import re
import sys
from datetime import datetime
from typing import Dict, List, Optional

import yaml

# Windows UTF-8 console fix
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

BASE_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
INTERVIEW_DIR = os.path.join(BASE_DIR, "data", "interview")
TRACKER_PATH = os.path.join(INTERVIEW_DIR, "interviews.json")
VET_PATH = os.path.join(BASE_DIR, "data", "vet", "company_vet.json")
POS_OUT_DIR = os.path.join(BASE_DIR, "data", "position", "output")
POS_PROC_DIR = os.path.join(BASE_DIR, "data", "position", "processed")


# ── 分岗位高频面试题模板库（按岗位方向自动路由 + 结合 JD 关键词二次深化）──

ROLE_QUESTION_TEMPLATES: Dict[str, List[Dict[str, str]]] = {
    "product": [
        {
            "q": "请拆解你最拿手的一个 0→1 或核心迭代项目：为什么做、目标指标是什么、怎么衡量上线效果？",
            "intent": "考察产品闭环思维、数据驱动能力与真实主导程度（防包装）",
            "tip": "按『背景痛点→目标北极星指标→方案取舍→上线后复盘与指标变化』讲，主动交代一个曾经踩过的坑及怎么修正。",
        },
        {
            "q": "当研发排期紧张、业务方又强硬要求提前上线时，你会怎么处理优先级和排期冲突？",
            "intent": "考察跨部门推动力、需求拆解（MVP）与情绪稳定度",
            "tip": "给出真实案例：用数据/ROI排优先级 + 拆 MVP 保核心路径 + 明确风险和资源置换，避免只说“我会好好沟通”。",
        },
        {
            "q": "如果让你体验我们公司目前的核心产品，你觉得哪里体验不好？给你一个月资源你会先改什么？",
            "intent": "考察求职诚意、产品洞察与商业化敏感度",
            "tip": "面试前务必亲自试用该公司产品/小程序/官网，按『目标用户→核心场景→问题→低成本验证方案』给出 2 条建设性意见，切忌单纯吐槽。",
        },
        {
            "q": "（AI/大模型方向）如何评估一个 AI 功能的可用性？遇到模型幻觉、延迟高或成本超预算怎么解决？",
            "intent": "考察对 LLM 工程边界、评测体系和产品兜底设计的理解",
            "tip": "结合评估集（Badcase 分类/人工+模型评测）、Prompt/RAG/工作流路由降本、UI 交互兜底（引用溯源、人工接管）作答。",
        },
    ],
    "backend": [
        {
            "q": "请画一下你主导过的核心系统的整体架构：高并发/高可用/数据一致性是怎么保证的？",
            "intent": "考察系统设计深度、真实线上经验和瓶颈定位能力",
            "tip": "讲清 QPS/数据量级、缓存与数据库一致性策略、降级限流熔断，以及你亲自定位并解决的一次线上故障。",
        },
        {
            "q": "数据库慢查询、索引失效或分布式事务/幂等性问题，你在实际项目里怎么排查和治理？",
            "intent": "考察底层基础与工程落地细节",
            "tip": "结合 EXPLAIN、联合索引最左前缀、唯一键+状态机/分布式锁保证幂等的具体案例，不要只背八股文。",
        },
        {
            "q": "线上突然出现 CPU 飙高 / 内存泄漏 / 接口超时，你的标准应急排查步骤是什么？",
            "intent": "考察排障方法论与线上止血意识",
            "tip": "先止血（回滚/限流/扩容），再保留现场（监控指标、日志、火焰图/堆转储），最后根因分析与防复发机制。",
        },
        {
            "q": "如果让你从零设计一个支持高并发读写的业务模块（结合本题公司业务），你会怎么拆表和设计接口？",
            "intent": "考察业务建模与可扩展性思维",
            "tip": "先反问约束条件（量级、读写比、一致性要求），再分阶段给出 MVP 架构和演进路线。",
        },
    ],
    "frontend": [
        {
            "q": "你做过哪些前端性能优化（首屏加载、长列表卡顿、打包体积、白屏监控）？具体指标提升了多少？",
            "intent": "考察工程化深度与可量化结果",
            "tip": "给出真实监控数据（FCP/LCP/包体积前后对比），说明定位工具（Performance/Lighthouse/Bundle Analyzer）和取舍。",
        },
        {
            "q": "框架底层机制（如 React 调度/Fiber/Hooks 闭包陷阱 或 Vue 响应式/编译优化）在实际开发里踩过什么坑？",
            "intent": "区分只会调 API 和真正理解原理的候选人",
            "tip": "从真实 bug 切入，解释根因和最佳实践，而不是干背源码名词。",
        },
        {
            "q": "复杂表单/大屏/富交互页面的状态管理与组件抽象，你怎么平衡复用性和可维护性？",
            "intent": "考察中大型前端架构设计能力",
            "tip": "说明状态分层（服务端缓存 vs UI 本地状态 vs 全局共享状态）以及避免过度抽象的原则。",
        },
    ],
    "data_ai": [
        {
            "q": "请讲一个从数据/模型实验到线上产生真实业务收益的完整案例：指标怎么定义、A/B 实验怎么做？",
            "intent": "考察业务闭环而非只刷离线指标",
            "tip": "讲清离线指标与线上核心指标的差异、样本偏差处理、灰度上线后的真实转化/留存/效率收益。",
        },
        {
            "q": "数据质量差、标注不足或线上效果衰减（Drift）时，你采取过哪些低成本工程手段？",
            "intent": "考察实战工程能力",
            "tip": "结合数据清洗管线、规则+模型混合策略、Badcase 闭环回流、监控报警机制说明。",
        },
        {
            "q": "如何平衡模型效果、推理延迟和算力成本？",
            "intent": "考察线上落地的 ROI 意识",
            "tip": "从路由分层（小模型/缓存处理简单请求、大模型处理复杂请求）、量化/剪枝、异步化与 Prompt 精简切入。",
        },
    ],
    "operation_marketing": [
        {
            "q": "你操盘过转化率/留存率提升最明显的一次活动或增长项目是什么？预算、漏斗数据和复盘结论是什么？",
            "intent": "考察漏斗拆解、ROI 意识和真实执行经验",
            "tip": "拆清『曝光→点击→注册→转化→复购』每一层转化率，说明哪一步是杠杆点以及如果重做会怎么优化。",
        },
        {
            "q": "如果零预算冷启动我们的新产品/新渠道，前 30 天你会怎么规划获客和验证留存？",
            "intent": "考察从 0 到 1 的实操打法",
            "tip": "先定种子用户画像和 2 个精准触达渠道，明确 7 天/30 天验证指标，避免泛泛而谈“发小红书抖音”。",
        },
    ],
    "qa_test": [
        {
            "q": "发版时间紧、需求改动大时，你如何设计测试策略来保证核心链路不漏测？",
            "intent": "考察风险分级测试能力与质量推动力",
            "tip": "按影响面分 P0/P1 冒烟与回归清单，结合接口自动化/灰度监控与研发自测准入标准作答。",
        },
        {
            "q": "讲一次你发现的隐藏极深的线上或测试期重大 Bug：怎么定位、怎么推动解决并防止同类问题再发生？",
            "intent": "考察排查深度与质量体系建设思维",
            "tip": "说明抓包/日志/数据库比对过程，以及最终沉淀成的自动化用例或研发规范。",
        },
    ],
    "general": [
        {
            "q": "请用 1-2 分钟做个自我介绍，重点讲讲和我们这个岗位最相关的 2 段经历。",
            "intent": "考察表达结构化程度、抓重点能力与岗位匹配度",
            "tip": "公式：『当前身份与核心标签（15秒）→ 与该 JD 最匹配的 2 个量化成果（60秒）→ 为什么看中贵司该岗位（20秒）』。",
        },
        {
            "q": "你为什么考虑离开上一家公司？看下一份机会最看重哪 2-3 点？",
            "intent": "考察稳定性、职业诉求与岗位预期是否对齐",
            "tip": "正向表达（寻求更大业务空间/更聚焦某方向），绝不抱怨前东家或前领导；把你看重的点自然贴合对方岗位优势。",
        },
        {
            "q": "讲一个你遇到过最大的困难或搞砸过的一件事，当时怎么补救的，后来有什么改变？",
            "intent": "考察抗压能力、复盘诚实度与成长性",
            "tip": "选真实但非原则性失误的案例，用 20% 讲问题，80% 讲你的止损动作和沉淀下来可复用的方法论。",
        },
    ],
}

HR_QUESTIONS = [
    {
        "q": "你的期望薪资是多少？目前手头有其他面试或 Offer 吗？",
        "intent": "试探心理底线、判断市场抢手度与薪资预算匹配",
        "tip": "先反问该岗位薪资结构和范围；报一个带 15%-20% 谈判空间的区间（而非死数字）；如实告知有在推进的面试可提升议价权，但别虚构 Offer。",
    },
    {
        "q": "我们偶尔会有项目冲刺/加班，你怎么看待加班？",
        "intent": "排查抗压预期，同时也是你反向探测加班文化的窗口",
        "tip": "答『合理项目节点全力配合，平时更看重工作产出与效率』，随即顺势反问『团队平时正常工作节奏和调休/加班制度是怎样的？』。",
    },
    {
        "q": "如果给你发 Offer，你最快什么时候能入职？是否接受背调？",
        "intent": "核验到岗时间与履历真实性",
        "tip": "明确报到周期；履历时间线和薪资结构保持诚实一致（注意区分税前月薪、绩效与年终奖）。",
    },
]


def _normalize_company(name: str) -> str:
    n = re.sub(r"[（(]?(股份)?有限[公合]?[司同][)）]?", "", (name or "").strip())
    return re.sub(r"\s+", "", n).lower()


def _detect_role_category(role: str, jd: str = "") -> str:
    text = f"{role} {jd}".lower()
    if any(k in text for k in ("产品经理", "product", "pm", "策略产品", "商业化产品")):
        return "product"
    if any(k in text for k in ("前端", "frontend", "react", "vue", "typescript", "web开发")):
        return "frontend"
    if any(k in text for k in ("算法", "大模型", "llm", "nlp", "机器学习", "数据分析", "数据科学", "ai工程师")):
        return "data_ai"
    if any(k in text for k in ("后端", "服务端", "java", "golang", "python开发", "c++", "架构师", "全栈", "研发")):
        return "backend"
    if any(k in text for k in ("测试", "qa", "测开", "质量保障")):
        return "qa_test"
    if any(k in text for k in ("运营", "增长", "市场", "新媒体", "营销", "品牌")):
        return "operation_marketing"
    return "general"


def _load_tracker() -> dict:
    if os.path.exists(TRACKER_PATH):
        try:
            with open(TRACKER_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"interviews": []}


def _save_tracker(data: dict):
    os.makedirs(INTERVIEW_DIR, exist_ok=True)
    with open(TRACKER_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _load_profile(path: Optional[str]) -> dict:
    cands = []
    if path:
        cands.append(path if os.path.isabs(path) else os.path.join(BASE_DIR, path))
    cands.append(os.path.join(BASE_DIR, "data", "profile.yaml"))
    for p in cands:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return yaml.safe_load(f) or {}
            except Exception:
                pass
    return {}


def _lookup_vet_info(company_name: str) -> Optional[dict]:
    if not os.path.exists(VET_PATH):
        return None
    try:
        data = json.load(open(VET_PATH, "r", encoding="utf-8"))
        target = _normalize_company(company_name)
        for c in data.get("companies", []):
            cn = _normalize_company(c.get("company_name", ""))
            if cn and (cn == target or (len(target) >= 3 and (target in cn or cn in target))):
                return c
    except Exception:
        pass
    return None


def _lookup_job_info(company_name: str, role: str) -> Optional[dict]:
    cands = [
        os.path.join(POS_OUT_DIR, "position_vetted.csv"),
        os.path.join(POS_OUT_DIR, "position_final.csv"),
        os.path.join(POS_OUT_DIR, "position_enriched.csv"),
        os.path.join(POS_PROC_DIR, "position_scored.csv"),
    ]
    target_c = _normalize_company(company_name)
    for p in cands:
        if not os.path.exists(p):
            continue
        with open(p, "r", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        best = None
        for r in rows:
            cn = _normalize_company(r.get("company_name", ""))
            if not cn:
                continue
            if cn == target_c or (len(target_c) >= 3 and (target_c in cn or cn in target_c)):
                if role and role.lower() in (r.get("job_title") or "").lower():
                    return r
                best = best or r
        if best:
            return best
    return None


def _extract_jd_focus_keywords(jd: str) -> List[str]:
    if not jd:
        return []
    tech_terms = re.findall(r"(?<![A-Za-z0-9])([A-Za-z][A-Za-z0-9+#\.\-]{1,20})(?![A-Za-z0-9])", jd)
    cn_terms = re.findall(r"(?:架构设计|高并发|分布式|微服务|性能优化|需求分析|数据分析|商业化|用户增长|跨部门|项目管理|大模型|智能体|知识库|提示词|自动化测试|接口测试|前端工程化|数据库优化|风险控制)", jd)
    stop = {"and", "the", "for", "with", "http", "https", "www", "com", "pdf", "doc", "ppt", "excel", "word"}
    seen = []
    for t in cn_terms + tech_terms:
        if t.lower() in stop:
            continue
        if t not in seen:
            seen.append(t)
    return seen[:10]


def _safe_filename(s: str) -> str:
    return re.sub(r'[\\/:*?"<>|\s]+', "_", s).strip("_")[:40]


def cmd_register(args):
    data = _load_tracker()
    interviews = data.setdefault("interviews", [])
    next_num = len(interviews) + 1
    int_id = f"int-{next_num:03d}"

    # 自动补齐本地岗位库中的薪资/JD/URL
    job_info = _lookup_job_info(args.company, args.role)
    jd_text = args.jd or (job_info.get("job_description", "") if job_info else "")
    job_url = args.url or (job_info.get("job_url", "") if job_info else "")
    salary = args.salary or (job_info.get("salary_range", "") if job_info else "")

    record = {
        "id": int_id,
        "company_name": args.company.strip(),
        "job_title": args.role.strip(),
        "interview_time": args.time or "待确认",
        "round": args.round or "一面",
        "mode": args.mode or "线上/待确认",
        "address_or_link": args.location or "",
        "salary_range": salary,
        "job_url": job_url,
        "jd": jd_text,
        "status": "scheduled",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "prep_file": "",
        "review": None,
    }
    interviews.append(record)
    _save_tracker(data)

    print(f"[OK] 已登记面试: {int_id}")
    print(f"     公司: {record['company_name']} | 岗位: {record['job_title']} ({record['round']})")
    print(f"     时间: {record['interview_time']} | 形式: {record['mode']}")
    if job_info:
        print("     已自动关联本地岗位库数据（薪资/JD/链接）。")
    vet = _lookup_vet_info(args.company)
    if vet:
        print(f"     已关联企业背调结论: {vet['risk_label']} — {vet['vet_summary']}")
    else:
        print("     ⚠️ 提示: 该公司尚未做天眼查/企查查背调，建议赴面前先执行一次企业防骗核验！")


def cmd_prep(args):
    data = _load_tracker()
    interviews = data.get("interviews", [])
    target = None
    if args.id:
        for item in interviews:
            if item["id"] == args.id:
                target = item
                break
    elif interviews:
        target = interviews[-1]

    if not target:
        print("错误: 未找到对应的面试记录，请先使用 register 登记面试。")
        sys.exit(1)

    company = target["company_name"]
    role = target["job_title"]
    jd = target.get("jd", "")
    vet = _lookup_vet_info(company)
    profile = _load_profile(args.profile)
    cat = _detect_role_category(role, jd)
    jd_kws = _extract_jd_focus_keywords(jd)

    # 可选：加载由 AI 检索真实面经后生成的定制补充 JSON
    extra = {}
    if args.extra_json:
        ep = args.extra_json if os.path.isabs(args.extra_json) else os.path.join(BASE_DIR, args.extra_json)
        if os.path.exists(ep):
            with open(ep, "r", encoding="utf-8") as f:
                extra = json.load(f)

    # 构建反问探底清单（融入天眼查/企查查核验疑点）
    reverse_questions = [
        "【业务与目标】这个岗位入职后前 3-6 个月，最核心需要攻克的 1-2 个业务指标或痛点是什么？",
        "【团队现状】目前团队的组织架构和人员规模大概是怎样的？这个岗是业务扩张新增还是离职补缺？",
        "【评估与成长】您最看重这个岗位候选人的哪项特质？过往做得最好的同事有什么共同点？",
    ]
    safety_questions = [
        "【签约与社保】劳动合同签约主体名称是什么？社保公积金是入职当月按实际薪资全额缴纳吗？",
        "【薪资与试用期】总包构成（底薪/绩效/年终奖）和发薪日是怎样的？试用期薪资是否打折、转正考核标准是什么？",
        "【工作节奏】团队平时正常上下班时间和考勤/加班调休制度是什么？",
    ]
    if vet and vet.get("verify_questions"):
        for q in vet["verify_questions"]:
            safety_questions.insert(0, f"【背调疑点核实】{q}")

    lines = [
        f"# 面试作战包：{company} — {role}（{target['round']}）",
        "",
        f"> 面试编号：`{target['id']}` | 面试时间：`{target['interview_time']}` | 形式：`{target['mode']}` | 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "---",
        "",
        "## 一、赴面前安全核验（防骗排雷底线）",
        "",
    ]

    if vet:
        lines.append(f"- **天眼查/企查查背调评级**：**{vet['risk_label']}**")
        lines.append(f"- **工商摘要**：{vet['vet_summary']}")
        if vet.get("red_flags"):
            lines.append(f"- ⚠️ **高危红旗**：{'；'.join(vet['red_flags'])} —— **强烈建议慎重考虑是否赴面，绝不交费、不签培训贷/不明协议！**")
        if vet.get("yellow_flags"):
            lines.append(f"- 🔍 **需当面核实项**：{'；'.join(vet['yellow_flags'])}")
    else:
        lines.append("- ⚪ **尚未完成天眼查/企查查核验**：赴面前务必先核对企业经营状态、参保人数、司法/劳动争议与实际办公地址是否一致。")
    lines.extend([
        "- **赴面防骗 4 条铁律**：",
        "  1. 任何名义收取押金、服装费、体检费、培训费或诱导办理分期贷款（招转培）→ 立即终止面试。",
        "  2. 核对面试地址与天眼查/企查查注册或公开办公地址；遇居民楼、偏僻无招牌场所、要求交出手机或身份证原件 → 立即离开。",
        "  3. 警惕“挂羊头卖狗肉”（约的技术/产品岗到场被推销转电销/客服/实习收费岗）。",
        "  4. 面试通过后要求所有薪资、绩效比例、试用期条款落纸/邮件 Offer，不轻信口头承诺。",
        "",
        "---",
        "",
        "## 二、预约面试后全流程行动清单（SOP）",
        "",
        "### 阶段 1：预约确认后立刻做（T0）",
        "- [ ] 与 HR 确认完整信息：面试轮次、预计时长、面试官职位（业务主管/HR/总监）、线上面试链接或线下详细楼层+联系人电话。",
        "- [ ] 确认是否需要准备作品集、PPT、手撕代码环境或携带纸质简历。",
        "- [ ] 用天眼查/企查查确认公司全称、参保规模、核心业务与近期新闻。",
        "",
        "### 阶段 2：面试前 24~48 小时（核心备战）",
        "- [ ] **业务与产品研究**：下载/体验该公司核心产品（官网/App/小程序），梳理它的盈利模式、主要客户和 2 个核心竞品。",
        "- [ ] **JD 逐条拆解**：挑出 JD 中排在前 3 的硬要求，每条准备 1 个真实量化 STAR 案例（背景 Situation → 任务 Task → 行动 Action → 结果 Result）。",
        "- [ ] **打磨自我介绍**：准备 1 分钟精简版 + 3 分钟详版，脱稿演练 2 遍，控制语速。",
        "- [ ] **环境与材料**：线上面试提前 15 分钟测麦克风/摄像头/网络/屏幕共享；线下面试查好路线提前 10 分钟到达，带 2 份纸质简历与笔记本。",
        "",
        "### 阶段 3：面试当天（控场与探底）",
        "- [ ] 回答问题先给结论，再分 1/2/3 点展开，多用具体数据少用形容词。",
        "- [ ] 遇到不会的问题不硬编：拆解思路 + 诚实说明边界 + 表达如何快速验证解决。",
        "- [ ] **反问环节**不要说“没问题了”：至少问 2 个业务问题 + 1 个团队/发展问题（安全与薪资底细可留给 HR 面确认）。",
        "",
        "### 阶段 4：面试后 24 小时（复盘与跟进）",
        "- [ ] 趁记忆清晰把**实际被问到的题目**和卡壳点录进复盘：`python scripts/interview/interview_prep.py review --id " + target["id"] + " ...`。",
        "- [ ] 3-5 个工作日未收到反馈，礼貌向 HR 询问进展（简短表达对岗位和团队的认可）。",
        "- [ ] 拿到 Offer 后核对 6 要素：签约主体、底薪+绩效构成、试用期时长与薪资比例、社保公积金基数/比例、年终奖口径、年假与加班制度。",
        "",
        "---",
        "",
        "## 三、高频必考面试题预测与答题思路",
        "",
    ])

    if jd_kws:
        lines.append(f"> **JD 自动识别的核心考察词**：`{'`、`'.join(jd_kws)}` —— 面试官大概率围绕这些词深挖你的实战细节。")
        lines.append("")

    # 1. 通用必考题
    lines.append("### 1. 破冰与求职动机（几乎必问）")
    lines.append("")
    for idx, item in enumerate(ROLE_QUESTION_TEMPLATES["general"], 1):
        lines.append(f"**Q{idx}. {item['q']}**")
        lines.append(f"- 考察意图：{item['intent']}")
        lines.append(f"- 高分思路：{item['tip']}")
        lines.append("")

    # 2. 岗位专业深挖题
    role_qs = ROLE_QUESTION_TEMPLATES.get(cat, [])
    if cat != "general" and role_qs:
        lines.append(f"### 2. 岗位核心专业与场景题（识别方向：`{cat}`）")
        lines.append("")
        for idx, item in enumerate(role_qs, 1):
            lines.append(f"**P{idx}. {item['q']}**")
            lines.append(f"- 考察意图：{item['intent']}")
            lines.append(f"- 高分思路：{item['tip']}")
            lines.append("")

    # 3. JD 关键词定向追问
    if jd_kws:
        lines.append("### 3. 结合本岗位 JD 的定向深挖追问")
        lines.append("")
        for kw in jd_kws[:5]:
            lines.append(f"- **围绕「{kw}」可能被追问**：你在过往项目中是如何具体落地 `{kw}` 的？遇到过什么瓶颈、怎么选型、带来了什么量化收益？")
        lines.append("")

    # 4. 结合全网面经与公司背景的定制题（由 bole-interview Skill 注入）
    sec_num = 4
    custom_qs = extra.get("company_specific_questions") or []
    if custom_qs:
        lines.append(f"### {sec_num}. 结合该公司真实面经与业务的定制题")
        lines.append("")
        for idx, item in enumerate(custom_qs, 1):
            if isinstance(item, dict):
                lines.append(f"**C{idx}. {item.get('q', '')}**")
                if item.get("source"):
                    lines.append(f"- 来源依据：{item['source']}")
                if item.get("tip"):
                    lines.append(f"- 应对思路：{item['tip']}")
            else:
                lines.append(f"**C{idx}. {item}**")
            lines.append("")
        sec_num += 1

    # HR 面与谈薪压价应对
    lines.append(f"### {sec_num}. HR 面与谈薪常见题")
    lines.append("")
    for idx, item in enumerate(HR_QUESTIONS, 1):
        lines.append(f"**H{idx}. {item['q']}**")
        lines.append(f"- 考察意图：{item['intent']}")
        lines.append(f"- 应对策略：{item['tip']}")
        lines.append("")

    # 6. 个人 STAR 案例弹药库（自动从 profile.yaml 导入）
    projects = profile.get("projects", [])
    if projects:
        lines.append("## 四、你的个人 STAR 故事弹药库（已从 profile.yaml 加载）")
        lines.append("")
        for p in projects:
            lines.append(f"### {p.get('name', '未命名项目')}（角色：{p.get('role', '-')}）")
            lines.append(f"- **S（背景）**：{p.get('situation', '-')}")
            lines.append(f"- **A（行动）**：{p.get('action', '-')}")
            lines.append(f"- **R（结果）**：{p.get('result', '-')}")
            lines.append("")

    # 7. 反问面试官清单
    lines.append("## 五、反问面试官清单（业务探底 + 防踩坑核实）")
    lines.append("")
    lines.append("**业务面建议反问（选 2-3 个）：**")
    for q in reverse_questions:
        lines.append(f"- {q}")
    lines.append("")
    lines.append("**HR 面 / 谈 Offer 前必核实（防踩坑）：**")
    for q in safety_questions:
        lines.append(f"- {q}")
    lines.append("")

    os.makedirs(INTERVIEW_DIR, exist_ok=True)
    fname = f"{target['id']}_{_safe_filename(company)}_{_safe_filename(role)}_prep.md"
    out_path = os.path.join(INTERVIEW_DIR, fname)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    target["prep_file"] = out_path
    _save_tracker(data)
    print(f"[OK] 面试作战包已生成: {out_path}")


def cmd_review(args):
    data = _load_tracker()
    target = None
    for item in data.get("interviews", []):
        if item["id"] == args.id:
            target = item
            break
    if not target:
        print(f"错误: 未找到面试编号 {args.id}")
        sys.exit(1)

    asked = [q.strip() for q in re.split(r"[|｜\n]+", args.asked or "") if q.strip()]
    target["status"] = args.status or "completed"
    target["review"] = {
        "reviewed_at": datetime.now().isoformat(timespec="seconds"),
        "asked_questions": asked,
        "feedback": args.feedback or "",
        "self_score": args.score,
        "next_step": args.next_step or "",
    }
    _save_tracker(data)

    # 同步沉淀到个人高频真题库 question_bank.md
    bank_path = os.path.join(INTERVIEW_DIR, "question_bank.md")
    bank_lines = [
        "# 个人真实面试题复盘库",
        "",
        f"最后更新：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]
    for item in data.get("interviews", []):
        rev = item.get("review")
        if not rev:
            continue
        bank_lines.append(f"## [{item['id']}] {item['company_name']} — {item['job_title']}（{item['round']} | {item['status']}）")
        bank_lines.append(f"- 复盘时间：{rev.get('reviewed_at', '')} | 自评：{rev.get('self_score') or '-'}/10")
        if rev.get("asked_questions"):
            bank_lines.append("- **真实被问题目**：")
            for q in rev["asked_questions"]:
                bank_lines.append(f"  - {q}")
        if rev.get("feedback"):
            bank_lines.append(f"- **复盘与改进点**：{rev['feedback']}")
        if rev.get("next_step"):
            bank_lines.append(f"- **后续跟进**：{rev['next_step']}")
        bank_lines.append("")

    with open(bank_path, "w", encoding="utf-8") as f:
        f.write("\n".join(bank_lines))

    print(f"[OK] 已记录面试复盘 ({args.id})，并同步真题库: {bank_path}")


def cmd_list(args):
    data = _load_tracker()
    items = data.get("interviews", [])
    if not items:
        print("当前暂无已登记的面试记录。")
        return
    print(f"已登记面试 ({len(items)} 场):")
    for it in items:
        rev_tag = "已复盘" if it.get("review") else "未复盘"
        print(f"  [{it['id']}] {it['interview_time']} | {it['company_name']} - {it['job_title']} ({it['round']}) | {it['status']} | {rev_tag}")


def main():
    parser = argparse.ArgumentParser(description="伯乐面试备战与真题复盘引擎")
    sub = parser.add_subparsers(dest="command")

    p_reg = sub.add_parser("register", help="登记已预约面试")
    p_reg.add_argument("--company", required=True)
    p_reg.add_argument("--role", required=True)
    p_reg.add_argument("--time", default="待确认")
    p_reg.add_argument("--round", default="一面")
    p_reg.add_argument("--mode", default="线上/待确认")
    p_reg.add_argument("--location", default="")
    p_reg.add_argument("--salary", default="")
    p_reg.add_argument("--url", default="")
    p_reg.add_argument("--jd", default="")

    p_prep = sub.add_parser("prep", help="生成定制面试作战包与题库")
    p_prep.add_argument("--id", help="面试编号（如 int-001，默认最新一场）")
    p_prep.add_argument("--profile", help="个人档案 YAML 路径")
    p_prep.add_argument("--extra-json", help="附加的定制公司面经题 JSON")

    p_rev = sub.add_parser("review", help="录入面后复盘与实际真题")
    p_rev.add_argument("--id", required=True)
    p_rev.add_argument("--asked", default="", help="实际被问问题，用 | 分隔")
    p_rev.add_argument("--feedback", default="", help="复盘总结与薄弱点")
    p_rev.add_argument("--score", type=int, default=0, help="1-10 自评分")
    p_rev.add_argument("--status", default="completed", help="状态: passed / rejected / waiting / offer")
    p_rev.add_argument("--next-step", default="", help="下一步计划")

    sub.add_parser("list", help="列出所有面试记录")

    args = parser.parse_args()
    if args.command == "register":
        cmd_register(args)
    elif args.command == "prep":
        cmd_prep(args)
    elif args.command == "review":
        cmd_review(args)
    elif args.command == "list":
        cmd_list(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
