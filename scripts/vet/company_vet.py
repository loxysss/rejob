"""
伯乐本地增强版 — 企业背调防骗排雷 & 逐岗投递建议引擎

结合天眼查 / 企查查 / 国家企业信用信息公示系统 / 全网口碑（脉脉、知乎、小红书、黑猫投诉）
的原始摘录证据，执行代码级证据核验、红旗/风险评级、岗位表合并与个性化投递建议生成。

用法:
  python scripts/vet/company_vet.py prepare [--top 20] [--companies "公司A,公司B"]
  python scripts/vet/company_vet.py verify-evidence --input data/vet/vet_evidence.json
  python scripts/vet/company_vet.py merge
  python scripts/vet/company_vet.py advise [--profile data/profile.yaml] [--top 15]
  python scripts/vet/company_vet.py status
"""

import argparse
import csv
import json
import os
import re
import sys
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple
from urllib.parse import quote

import yaml

# Windows UTF-8 console fix
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

BASE_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
VET_DIR = os.path.join(BASE_DIR, "data", "vet")
POS_OUT_DIR = os.path.join(BASE_DIR, "data", "position", "output")
POS_PROC_DIR = os.path.join(BASE_DIR, "data", "position", "processed")

DEFAULT_SCAM_KEYWORDS = {
    "high_risk": [
        "培训贷", "招转培", "先培训后上岗", "实训费", "贷款培训", "交押金",
        "服装费", "体检费自理", "刷单", "杀猪盘", "传销", "黑中介",
        "皮包公司", "欠薪", "跑路", "拖欠工资", "强制贷款",
    ],
    "medium_risk": [
        "无底薪", "纯提成", "试用期不交社保", "不买五险", "单休", "大小周",
        "挂羊头卖狗肉", "外包驻场", "电销", "邀约面试收费", "频繁裁员",
        "仲裁", "压工资", "试用期辞退",
    ],
}

DEFAULT_FATAL_STATUSES = ["注销", "吊销", "迁出", "停业", "清算", "撤销"]


def load_config(path: str) -> dict:
    if not os.path.isabs(path):
        cand = os.path.join(BASE_DIR, path)
        if os.path.exists(cand):
            path = cand
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_profile(path: Optional[str]) -> dict:
    candidates = []
    if path:
        candidates.append(path if os.path.isabs(path) else os.path.join(BASE_DIR, path))
    candidates.append(os.path.join(BASE_DIR, "data", "profile.yaml"))
    for p in candidates:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    return yaml.safe_load(f) or {}
            except Exception:
                pass
    return {}


def load_csv(filepath: str) -> List[Dict]:
    if not os.path.exists(filepath):
        return []
    with open(filepath, "r", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(filepath: str, rows: List[Dict], fieldnames: List[str], encoding: str = "utf-8"):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", newline="", encoding=encoding) as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") or "" for k in fieldnames})


def normalize_company_name(name: str) -> str:
    if not name:
        return ""
    n = name.strip()
    chars = []
    for ch in n:
        code = ord(ch)
        chars.append(chr(code - 0xFEE0) if 0xFF01 <= code <= 0xFF5E else ch)
    n = "".join(chars)
    n = n.replace("（", "(").replace("）", ")").replace("【", "[").replace("】", "]")
    n = re.sub(r"[（(]?(股份)?有限[公合]?[司同][)）]?", "", n)
    n = re.sub(r"\s+", "", n).strip("，, \t").lower()
    return n


def find_best_job_csv() -> Optional[str]:
    candidates = [
        os.path.join(POS_OUT_DIR, "position_final.csv"),
        os.path.join(POS_OUT_DIR, "position_enriched.csv"),
        os.path.join(POS_PROC_DIR, "position_scored.csv"),
        os.path.join(POS_OUT_DIR, "position_basic.csv"),
    ]
    for p in candidates:
        if os.path.exists(p) and os.path.getsize(p) > 0:
            return p
    return None


def _parse_claimed_min_headcount(company_size: str) -> int:
    if not company_size:
        return 0
    s = company_size.replace(",", "")
    nums = [int(x) for x in re.findall(r"\d+", s)]
    if not nums:
        return 0
    return min(nums)


def _parse_int_or_none(val) -> Optional[int]:
    if val is None or val == "":
        return None
    if isinstance(val, int):
        return val
    m = re.search(r"\d+", str(val))
    return int(m.group(0)) if m else None


def _years_since(date_str: str) -> Optional[float]:
    if not date_str:
        return None
    m = re.search(r"(19|20)\d{2}[-/年](\d{1,2})(?:[-/月](\d{1,2}))?", str(date_str))
    if not m:
        m_yr = re.search(r"(19|20)\d{2}", str(date_str))
        if not m_yr:
            return None
        yr = int(m_yr.group(0))
        return max(0.0, date.today().year - yr)
    yr = int(str(date_str)[m.start():m.start() + 4])
    mo = int(m.group(2))
    dy = int(m.group(3) or 1)
    try:
        dt = date(yr, min(max(mo, 1), 12), min(max(dy, 1), 28))
        return (date.today() - dt).days / 365.25
    except ValueError:
        return None


def _verify_against_snippets(entry: dict) -> Tuple[bool, List[str]]:
    """代码级防幻觉校验：验证关键背调结论是否在原始 snippets 中有依据。"""
    snippets = entry.get("snippets") or []
    snippets_text = "\n".join(str(s) for s in snippets if s).strip()
    warnings = []
    if not snippets_text:
        return False, ["缺少原始检索摘录 snippets，无法验证背调结论来源"]

    sources = entry.get("sources_checked") or []
    if not sources:
        warnings.append("未标注核查来源 sources_checked（应含 tianyancha/qichacha/gsxt/websearch）")

    # 校验关键核心字段是否出现在摘录中（允许合理概括，至少命中关键信号）
    checks_total = 0
    checks_hit = 0

    status = str(entry.get("operating_status", "")).strip()
    if status and status not in ("未知", "未查到"):
        checks_total += 1
        if status in snippets_text or any(k in snippets_text for k in ("存续", "在业", "开业", "注销", "吊销", "迁出")):
            checks_hit += 1
        else:
            warnings.append(f"经营状态 '{status}' 未在 snippets 原文中出现")

    founded = str(entry.get("founded_date", "")).strip()
    m_year = re.search(r"(19|20)\d{2}", founded)
    if m_year:
        checks_total += 1
        if m_year.group(0) in snippets_text:
            checks_hit += 1
        else:
            warnings.append(f"成立年份 '{m_year.group(0)}' 未在 snippets 原文中出现")

    insured = _parse_int_or_none(entry.get("insured_count"))
    if insured is not None:
        checks_total += 1
        if str(insured) in snippets_text or "参保" in snippets_text:
            checks_hit += 1
        else:
            warnings.append(f"参保人数 '{insured}' 未在 snippets 原文中出现")

    if checks_total == 0:
        # 仅做了口碑/基础核查，有足够原文也认为证据有效
        verified = len(snippets_text) >= 15 and len(sources) > 0
    else:
        verified = (checks_hit / checks_total) >= 0.5 and len(sources) > 0

    return verified, warnings


def evaluate_company_risk(entry: dict, claimed_size: str, job_texts: str, config: dict) -> dict:
    """确定性企业防骗与风险评估引擎。"""
    vet_cfg = config.get("vet", {})
    fatal_statuses = vet_cfg.get("fatal_operating_statuses", DEFAULT_FATAL_STATUSES)
    scam_kw = vet_cfg.get("scam_keywords", DEFAULT_SCAM_KEYWORDS)
    high_kw = scam_kw.get("high_risk", DEFAULT_SCAM_KEYWORDS["high_risk"])
    med_kw = scam_kw.get("medium_risk", DEFAULT_SCAM_KEYWORDS["medium_risk"])
    min_ins_100 = vet_cfg.get("min_insured_for_100plus_claim", 15)
    min_ins_50 = vet_cfg.get("min_insured_for_50plus_claim", 5)
    score_adj_cfg = vet_cfg.get("score_adjustments", {"green": 0, "yellow": -12, "red": -50})

    red_flags: List[str] = []
    yellow_flags: List[str] = []
    positive_signals: List[str] = []
    verify_questions: List[str] = []

    # 1. 经营状态检查
    op_status = str(entry.get("operating_status") or "").strip()
    if any(fs in op_status for fs in fatal_statuses):
        red_flags.append(f"经营状态异常({op_status})，严防空壳/已停业主体")
    elif any(ok in op_status for ok in ("存续", "在业", "开业")):
        positive_signals.append(f"经营状态正常({op_status})")
    else:
        yellow_flags.append("未核实工商经营状态，请上天眼查/企查查确认是否存续")

    # 2. 失信 / 限高 / 终本案件
    dishonest = _parse_int_or_none(entry.get("dishonest_executor_count")) or 0
    high_limit = _parse_int_or_none(entry.get("high_consumption_limit_count")) or 0
    final_cases = _parse_int_or_none(entry.get("final_case_count")) or 0
    if dishonest > 0:
        red_flags.append(f"存在失信被执行人记录({dishonest}条)")
    if high_limit > 0:
        red_flags.append(f"存在限制高消费记录({high_limit}条)")
    if final_cases > 0:
        red_flags.append(f"存在终本案件({final_cases}条)，偿债能力存疑")

    # 3. 经营异常名录
    anomaly_cnt = _parse_int_or_none(entry.get("business_anomaly_count")) or 0
    anomaly_details = entry.get("business_anomaly_details") or []
    anomaly_text = " ".join(anomaly_details) if isinstance(anomaly_details, list) else str(anomaly_details)
    if anomaly_cnt > 0:
        if "无法联系" in anomaly_text or "失联" in anomaly_text:
            red_flags.append(f"经营异常({anomaly_cnt}条，含注册地址无法联系)")
        else:
            yellow_flags.append(f"曾列入经营异常({anomaly_cnt}条：{anomaly_text[:40] or '见工商公示'})")
            verify_questions.append("询问公司当前实际办公地址与注册主体是否一致")

    # 4. 劳动争议 / 司法案件 / 行政处罚
    labor_cnt = _parse_int_or_none(entry.get("labor_dispute_count")) or 0
    judicial_cnt = _parse_int_or_none(entry.get("judicial_case_count")) or 0
    penalty_cnt = _parse_int_or_none(entry.get("admin_penalty_count")) or 0
    if labor_cnt >= 3:
        red_flags.append(f"高频劳动争议/劳务纠纷({labor_cnt}条)，存在欠薪或恶意裁员风险")
    elif labor_cnt > 0:
        yellow_flags.append(f"存在劳动争议记录({labor_cnt}条)")
        verify_questions.append("了解团队近一年人员流动性、试用期转正比例及发薪日")
    if judicial_cnt >= 10:
        yellow_flags.append(f"司法案件较多({judicial_cnt}条)，需核查是否涉合同/借款纠纷")
    if penalty_cnt >= 2:
        yellow_flags.append(f"行政处罚记录({penalty_cnt}条)")
    if dishonest == 0 and high_limit == 0 and anomaly_cnt == 0 and labor_cnt == 0 and op_status:
        positive_signals.append("无失信/限高/经营异常及劳动仲裁记录")

    # 5. 参保人数 vs 招聘宣称规模剪刀差
    insured = _parse_int_or_none(entry.get("insured_count"))
    age_years = _years_since(str(entry.get("founded_date") or ""))
    claimed_min = _parse_claimed_min_headcount(claimed_size)
    if insured is not None:
        if insured == 0 and (age_years is None or age_years >= 1.0):
            yellow_flags.append("成立满1年但社保参保人数为0（疑似空壳/关联主体代缴/劳务派遣）")
            verify_questions.append("明确劳动合同签约主体名称，以及社保公积金由哪家主体、按什么基数缴纳")
        elif claimed_min >= 100 and insured < min_ins_100:
            yellow_flags.append(f"宣称规模({claimed_size})与参保人数({insured}人)差距悬殊，需核实是否分公司/关联主体")
            verify_questions.append("询问该岗位所属业务线实际团队人数，以及合同签约主体与母公司关系")
        elif claimed_min >= 50 and insured < min_ins_50:
            yellow_flags.append(f"宣称规模({claimed_size})但参保仅{insured}人，建议核实真实团队规模")
            verify_questions.append("核实当前部门实际在职人数与社保缴纳主体")
        elif insured >= 50:
            positive_signals.append(f"参保人数{insured}人，主体较实")
    else:
        yellow_flags.append("未获取到社保参保人数（天眼查/企查查需登录或年报未公开）")
        verify_questions.append("确认劳动合同签约主体及社保缴纳基数/比例")

    # 6. 成立年限与实缴资本
    paid_in = str(entry.get("paid_in_capital") or "").strip()
    reg_cap = str(entry.get("registered_capital") or "").strip()
    if age_years is not None:
        if age_years < 1.0:
            yellow_flags.append(f"新成立企业(不足1年，{entry.get('founded_date')})，抗风险能力待核实")
            verify_questions.append("询问公司当前商业化进度、主要营收来源或最近一轮融资情况")
        elif age_years >= 5.0:
            positive_signals.append(f"成立满{int(age_years)}年，经营周期较稳健")
    if paid_in in ("0", "0万", "0万元", "0万人民币", "-", "未实缴") and reg_cap:
        yellow_flags.append(f"注册资本({reg_cap})但实缴资本为0")

    # 7. 骗局与雷区关键词扫描（JD + 口碑 + snippets）
    snippets_text = " ".join(str(s) for s in (entry.get("snippets") or []))
    reputation = str(entry.get("reputation_notes") or "")
    scan_corpus = f"{job_texts}\n{reputation}\n{snippets_text}"

    # 过滤掉明确否定语境（按分句检查，避免“未检索到欠薪、仲裁或招转培等负面记录”误报）
    NEG_PREFIXES = (
        "无", "暂无", "未发现", "未检索到", "未查到", "未见", "没有",
        "不存在", "不是", "非", "不涉及", "不存", "0条", "零",
    )

    def _kw_present_positive(kw: str, text: str) -> bool:
        for m in re.finditer(re.escape(kw), text):
            # 取同一分句中关键词前后的上下文
            left_bound = max(
                (text.rfind(sep, 0, m.start()) for sep in ("。", "；", ";", "！", "!", "\n", "，", ",")),
            )
            clause_before = text[left_bound + 1:m.start()]
            right_candidates = [text.find(sep, m.end()) for sep in ("。", "；", ";", "！", "!", "\n", "，", ",")]
            right_candidates = [idx for idx in right_candidates if idx != -1]
            right_bound = min(right_candidates) if right_candidates else len(text)
            clause_after = text[m.end():right_bound]
            if any(neg in clause_before for neg in NEG_PREFIXES):
                continue
            if any(neg in clause_after[:10] for neg in ("无记录", "0条", "暂无", "未发现", "未查到", "不存在")):
                continue
            return True
        return False

    matched_high = [kw for kw in high_kw if _kw_present_positive(kw, scan_corpus)]
    matched_med = [kw for kw in med_kw if _kw_present_positive(kw, scan_corpus)]
    if matched_high:
        red_flags.append(f"命中高危排雷词: {'、'.join(matched_high)}")
    if matched_med:
        yellow_flags.append(f"命中谨慎关注词: {'、'.join(matched_med)}")
        verify_questions.append(f"面试或沟通时直接确认是否存在「{'/'.join(matched_med[:3])}」情况")

    # 8. 证据防编造校验
    evidence_ok, ev_warnings = _verify_against_snippets(entry)

    # 9. 综合定级
    if red_flags:
        risk_level = "RED"
        risk_label = "🔴 高危/建议避坑"
        score_adj = score_adj_cfg.get("red", -50)
    elif len(yellow_flags) >= 4:
        risk_level = "RED"
        risk_label = "🔴 多项风险叠加/建议慎投"
        score_adj = score_adj_cfg.get("red", -50)
    elif yellow_flags:
        risk_level = "YELLOW"
        risk_label = "🟡 谨慎/面试必核实"
        score_adj = score_adj_cfg.get("yellow", -12)
    else:
        risk_level = "GREEN"
        risk_label = "🟢 正常/可放心投递"
        score_adj = score_adj_cfg.get("green", 0)

    # 生成精简摘要
    summary_parts = []
    if op_status:
        summary_parts.append(op_status)
    if entry.get("founded_date"):
        summary_parts.append(f"成立{str(entry.get('founded_date'))[:7]}")
    if insured is not None:
        summary_parts.append(f"参保{insured}人")
    if labor_cnt:
        summary_parts.append(f"劳动争议{labor_cnt}条")
    if anomaly_cnt:
        summary_parts.append(f"经营异常{anomaly_cnt}条")
    if red_flags:
        summary_parts.append("红旗:" + red_flags[0][:28])
    elif yellow_flags:
        summary_parts.append("提示:" + yellow_flags[0][:28])
    else:
        summary_parts.append("未见明显风险")

    return {
        "company_name": entry.get("company_name", "").strip(),
        "full_name": entry.get("full_name", "").strip() or entry.get("company_name", "").strip(),
        "sources_checked": entry.get("sources_checked") or [],
        "operating_status": op_status or "未知",
        "founded_date": str(entry.get("founded_date") or ""),
        "registered_capital": reg_cap,
        "paid_in_capital": paid_in,
        "insured_count": insured if insured is not None else "",
        "legal_representative": str(entry.get("legal_representative") or ""),
        "business_anomaly_count": anomaly_cnt,
        "dishonest_executor_count": dishonest,
        "high_consumption_limit_count": high_limit,
        "final_case_count": final_cases,
        "labor_dispute_count": labor_cnt,
        "judicial_case_count": judicial_cnt,
        "admin_penalty_count": penalty_cnt,
        "reputation_notes": reputation,
        "risk_level": risk_level,
        "risk_label": risk_label,
        "risk_score_adj": score_adj,
        "red_flags": red_flags,
        "yellow_flags": yellow_flags,
        "positive_signals": positive_signals,
        "verify_questions": list(dict.fromkeys(verify_questions)),
        "vet_summary": " | ".join(summary_parts),
        "evidence_verified": evidence_ok,
        "evidence_warnings": ev_warnings,
        "checked_at": datetime.now().isoformat(timespec="seconds"),
    }


def cmd_prepare(args):
    os.makedirs(VET_DIR, exist_ok=True)
    companies_map: Dict[str, dict] = {}

    if args.companies:
        for raw_name in re.split(r"[,，;\n]+", args.companies):
            name = raw_name.strip()
            if not name:
                continue
            companies_map[name] = {
                "company_name": name,
                "claimed_size": "",
                "financing_stage": "",
                "max_job_score": 0.0,
                "job_titles": [],
                "sample_salaries": [],
                "job_texts": "",
            }
    else:
        job_csv = find_best_job_csv()
        if not job_csv:
            print("错误: 未找到岗位数据 CSV，请先运行岗位采集/评分管线，或使用 --companies \"公司A,公司B\" 进行单企背调。")
            sys.exit(1)
        rows = load_csv(job_csv)
        print(f"从岗位表加载: {job_csv} ({len(rows)} 条)")

        # 按 final_score / total_score 降序
        def _score(r):
            for k in ("final_score", "total_score"):
                try:
                    return float(r.get(k) or 0)
                except ValueError:
                    pass
            return 0.0

        rows.sort(key=_score, reverse=True)
        for r in rows:
            cname = (r.get("company_name") or "").strip()
            if not cname:
                continue
            sc = _score(r)
            if cname not in companies_map:
                if len(companies_map) >= args.top:
                    continue
                companies_map[cname] = {
                    "company_name": cname,
                    "claimed_size": (r.get("company_size") or "").strip(),
                    "financing_stage": (r.get("financing_stage") or "").strip(),
                    "max_job_score": sc,
                    "job_titles": [],
                    "sample_salaries": [],
                    "job_texts": "",
                }
            info = companies_map[cname]
            jt = (r.get("job_title") or "").strip()
            if jt and jt not in info["job_titles"]:
                info["job_titles"].append(jt)
            sal = (r.get("salary_range") or "").strip()
            if sal and sal not in info["sample_salaries"]:
                info["sample_salaries"].append(sal)
            extra = " ".join(filter(None, [jt, r.get("benefits", ""), r.get("job_description", "")]))
            if extra:
                info["job_texts"] = (info["job_texts"] + "\n" + extra).strip()[:2000]

    queue = []
    for idx, info in enumerate(companies_map.values(), 1):
        q = quote(info["company_name"])
        info["rank"] = idx
        info["lookup_urls"] = {
            "tianyancha": f"https://www.tianyancha.com/search?key={q}",
            "qichacha": f"https://www.qcc.com/web/search?key={q}",
            "gsxt": "https://www.gsxt.gov.cn/",
        }
        info["websearch_queries"] = [
            f"\"{info['company_name']}\" 天眼查 OR 企查查 参保人数 成立时间 经营异常",
            f"\"{info['company_name']}\" 避雷 OR 骗局 OR 欠薪 OR 招转培 OR 仲裁 OR 面试经验",
        ]
        queue.append(info)

    out_path = os.path.join(VET_DIR, "vet_queue.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "total": len(queue),
            "companies": queue,
        }, f, ensure_ascii=False, indent=2)

    print(f"\n[OK] 已生成待背调企业队列 ({len(queue)} 家): {out_path}")
    for c in queue[:15]:
        roles = " / ".join(c["job_titles"][:2]) or "单企核查"
        print(f"  [{c['rank']:2d}] {c['company_name']}  ({c['claimed_size'] or '规模未知'}) | {roles}")


def cmd_verify_evidence(args):
    config = load_config(args.config)
    ev_path = args.input if os.path.isabs(args.input) else os.path.join(BASE_DIR, args.input)
    if not os.path.exists(ev_path):
        print(f"错误: 证据文件不存在: {ev_path}")
        sys.exit(1)

    with open(ev_path, "r", encoding="utf-8") as f:
        ev_data = json.load(f)

    # 加载队列信息以获取招聘页宣称规模与 JD 文本
    queue_map: Dict[str, dict] = {}
    queue_path = os.path.join(VET_DIR, "vet_queue.json")
    if os.path.exists(queue_path):
        with open(queue_path, "r", encoding="utf-8") as f:
            qdata = json.load(f)
        for item in qdata.get("companies", []):
            queue_map[normalize_company_name(item["company_name"])] = item

    # 合并已有 company_vet.json（支持增量背调）
    existing_map: Dict[str, dict] = {}
    vet_path = os.path.join(VET_DIR, "company_vet.json")
    if os.path.exists(vet_path):
        try:
            with open(vet_path, "r", encoding="utf-8") as f:
                old = json.load(f)
            for item in old.get("companies", []):
                existing_map[normalize_company_name(item["company_name"])] = item
        except Exception:
            pass

    evaluated_now = []
    for raw in ev_data.get("companies", []):
        cname = (raw.get("company_name") or "").strip()
        if not cname:
            continue
        norm = normalize_company_name(cname)
        qinfo = queue_map.get(norm, {})
        res = evaluate_company_risk(
            raw,
            claimed_size=raw.get("claimed_size") or qinfo.get("claimed_size", ""),
            job_texts=qinfo.get("job_texts", ""),
            config=config,
        )
        existing_map[norm] = res
        evaluated_now.append(res)

    all_companies = list(existing_map.values())
    order = {"RED": 0, "YELLOW": 1, "GREEN": 2, "UNKNOWN": 3}
    all_companies.sort(key=lambda x: (order.get(x["risk_level"], 9), x["company_name"]))

    os.makedirs(VET_DIR, exist_ok=True)
    with open(vet_path, "w", encoding="utf-8") as f:
        json.dump({
            "verified_at": datetime.now().isoformat(timespec="seconds"),
            "total": len(all_companies),
            "companies": all_companies,
        }, f, ensure_ascii=False, indent=2)

    print(f"\n[OK] 本次核验 {len(evaluated_now)} 家，累计已背调 {len(all_companies)} 家 → {vet_path}")
    for c in evaluated_now:
        ev_tag = "证据通过" if c["evidence_verified"] else "⚠️证据偏弱"
        print(f"  {c['risk_label']} | {c['company_name']} [{ev_tag}]")
        if c["red_flags"]:
            print(f"     红旗: {'; '.join(c['red_flags'])}")
        if c["yellow_flags"]:
            print(f"     提示: {'; '.join(c['yellow_flags'])}")
        if c["evidence_warnings"]:
            print(f"     证据警告: {'; '.join(c['evidence_warnings'])}")


def _match_vet(company_name: str, vet_lookup: Dict[str, dict]) -> Optional[dict]:
    if not company_name:
        return None
    norm = normalize_company_name(company_name)
    if norm in vet_lookup:
        return vet_lookup[norm]
    if len(norm) >= 3:
        for k, v in vet_lookup.items():
            if len(k) >= 3 and (norm in k or k in norm):
                return v
    return None


def cmd_merge(args):
    vet_path = os.path.join(VET_DIR, "company_vet.json")
    if not os.path.exists(vet_path):
        print(f"错误: 未找到 {vet_path}，请先运行 verify-evidence")
        sys.exit(1)

    with open(vet_path, "r", encoding="utf-8") as f:
        vet_data = json.load(f)
    vet_companies = vet_data.get("companies", [])
    vet_lookup = {normalize_company_name(c["company_name"]): c for c in vet_companies}

    # 生成企业背调总报告 vet_report.md
    report_path = os.path.join(VET_DIR, "vet_report.md")
    _write_vet_report(vet_companies, report_path)
    print(f"[OK] 企业防骗排雷报告已生成: {report_path}")

    job_csv = find_best_job_csv()
    if not job_csv:
        print("提示: 当前无岗位 CSV（单企背调模式），已跳过岗位表合并。")
        return

    rows = load_csv(job_csv)
    for r in rows:
        base_score = 0.0
        for sk in ("final_score", "total_score"):
            try:
                if r.get(sk):
                    base_score = float(r[sk])
                    break
            except ValueError:
                pass

        v = _match_vet(r.get("company_name", ""), vet_lookup)
        if v:
            r["risk_level"] = v["risk_level"]
            r["risk_label"] = v["risk_label"]
            r["insured_count"] = str(v.get("insured_count", ""))
            r["founded_date"] = v.get("founded_date", "")
            r["legal_disputes"] = (
                f"劳动争议{v['labor_dispute_count']}条/司法{v['judicial_case_count']}条"
                if (v["labor_dispute_count"] or v["judicial_case_count"]) else "0条"
            )
            r["business_anomaly"] = f"{v['business_anomaly_count']}条"
            r["red_flags"] = "；".join(v.get("red_flags") or v.get("yellow_flags") or [])
            r["vet_summary"] = v.get("vet_summary", "")
            vetted_score = round(base_score + float(v.get("risk_score_adj", 0)), 1)
            r["vetted_score"] = str(vetted_score)
            if v["risk_level"] == "RED":
                r["apply_priority"] = "P3-建议避坑"
            elif v["risk_level"] == "YELLOW":
                r["apply_priority"] = "P2-核实后投"
            elif vetted_score >= 95:
                r["apply_priority"] = "P0-强烈推荐"
            else:
                r["apply_priority"] = "P1-推荐投递"
        else:
            r["risk_level"] = "UNKNOWN"
            r["risk_label"] = "⚪ 未背调"
            r["insured_count"] = r.get("insured_count", "")
            r["founded_date"] = r.get("founded_date", "")
            r["legal_disputes"] = r.get("legal_disputes", "")
            r["business_anomaly"] = r.get("business_anomaly", "")
            r["red_flags"] = ""
            r["vet_summary"] = "尚未通过天眼查/企查查核验"
            r["vetted_score"] = str(round(base_score, 1))
            r["apply_priority"] = "P2-待背调"

    rows.sort(key=lambda r: float(r.get("vetted_score") or 0), reverse=True)

    fieldnames = list(rows[0].keys()) if rows else []
    for extra in ("risk_level", "risk_label", "insured_count", "founded_date",
                  "legal_disputes", "business_anomaly", "red_flags",
                  "vet_summary", "vetted_score", "apply_priority"):
        if extra not in fieldnames:
            fieldnames.append(extra)

    out_utf8 = os.path.join(POS_OUT_DIR, "position_vetted.csv")
    out_bom = os.path.join(POS_OUT_DIR, "position_vetted_preview.csv")
    write_csv(out_utf8, rows, fieldnames, encoding="utf-8")
    write_csv(out_bom, rows, fieldnames, encoding="utf-8-sig")
    print(f"[OK] 已合并排雷结果 ({len(rows)} 条岗位):")
    print(f"     - {out_utf8}")
    print(f"     - {out_bom} (Excel 预览版)")


def _write_vet_report(companies: List[dict], path: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    red = [c for c in companies if c["risk_level"] == "RED"]
    yellow = [c for c in companies if c["risk_level"] == "YELLOW"]
    green = [c for c in companies if c["risk_level"] == "GREEN"]

    lines = [
        "# 企业背调与防骗排雷报告",
        "",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "| 风险等级 | 企业数 | 建议动作 |",
        "|----------|:------:|----------|",
        f"| 🔴 高危（RED） | {len(red)} | 强烈建议避坑，勿交任何费用/勿签不明合同 |",
        f"| 🟡 谨慎（YELLOW） | {len(yellow)} | 可投递/面试，但务必按核实清单追问底细 |",
        f"| 🟢 正常（GREEN） | {len(green)} | 工商与口碑未见明显异常，可放心推进 |",
        "",
    ]

    if red:
        lines.append("## 🔴 高危避坑名单")
        lines.append("")
        for c in red:
            lines.append(f"### {c['company_name']}（{c['operating_status']}）")
            lines.append(f"- **核查来源**：{', '.join(c['sources_checked']) or '未标注'} | **证据校验**：{'通过' if c['evidence_verified'] else '需复核'}")
            lines.append(f"- **工商快照**：成立 `{c['founded_date'] or '未知'}` | 注册资本 `{c['registered_capital'] or '未知'}` | 参保人数 `{c['insured_count'] if c['insured_count'] != '' else '未知'}`")
            red_desc = "；".join(c["red_flags"]) if c["red_flags"] else f"多项风险叠加（共 {len(c['yellow_flags'])} 项，见下方提示）"
            lines.append(f"- **高危红旗**：{red_desc}")
            if c["yellow_flags"]:
                lines.append(f"- **次级提示**：" + "；".join(c["yellow_flags"]))
            lines.append("")

    if yellow:
        lines.append("## 🟡 需重点核实名单")
        lines.append("")
        for c in yellow:
            lines.append(f"### {c['company_name']}（{c['operating_status']}）")
            lines.append(f"- **工商快照**：成立 `{c['founded_date'] or '未知'}` | 参保人数 `{c['insured_count'] if c['insured_count'] != '' else '未知'}` | 劳动争议 `{c['labor_dispute_count']}` 条 | 经营异常 `{c['business_anomaly_count']}` 条")
            lines.append(f"- **风险提示**：" + "；".join(c["yellow_flags"]))
            if c["verify_questions"]:
                lines.append("- **沟通/面试必问核实项**：")
                for q in c["verify_questions"]:
                    lines.append(f"  - {q}")
            lines.append("")

    if green:
        lines.append("## 🟢 安全绿灯名单")
        lines.append("")
        lines.append("| 企业名称 | 经营状态 | 成立时间 | 参保人数 | 劳动争议 | 经营异常 | 亮点信号 |")
        lines.append("|----------|----------|----------|:--------:|:--------:|:--------:|----------|")
        for c in green:
            ins = str(c["insured_count"]) if c["insured_count"] != "" else "未公开"
            pos = "；".join(c["positive_signals"][:2])
            lines.append(f"| {c['company_name']} | {c['operating_status']} | {c['founded_date'] or '-'} | {ins} | {c['labor_dispute_count']} | {c['business_anomaly_count']} | {pos} |")
        lines.append("")

    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def _salary_max_k(sal: str) -> float:
    nums = re.findall(r"(\d+(?:\.\d+)?)\s*k", sal or "", re.I)
    return max((float(x) for x in nums), default=0.0)


def cmd_advise(args):
    profile = load_profile(args.profile)
    vet_path = os.path.join(VET_DIR, "company_vet.json")
    vet_lookup: Dict[str, dict] = {}
    if os.path.exists(vet_path):
        with open(vet_path, "r", encoding="utf-8") as f:
            for c in json.load(f).get("companies", []):
                vet_lookup[normalize_company_name(c["company_name"])] = c

    vetted_csv = os.path.join(POS_OUT_DIR, "position_vetted.csv")
    job_csv = vetted_csv if os.path.exists(vetted_csv) else find_best_job_csv()
    if not job_csv:
        print("错误: 未找到岗位数据，无法生成岗位投递建议。")
        sys.exit(1)

    rows = load_csv(job_csv)
    core_skills = profile.get("skills", {}).get("core", []) + profile.get("skills", {}).get("bonus", [])
    expected_sal = str(profile.get("basic", {}).get("expected_salary_k", ""))
    exp_nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", expected_sal)]
    exp_min_k = min(exp_nums) if exp_nums else 0.0
    deal_breakers = profile.get("preferences", {}).get("deal_breakers", [])
    projects = profile.get("projects", [])

    # 拆词匹配用户技能
    skill_tokens = []
    for s in core_skills:
        for tok in re.split(r"[/、,，\s]+", str(s)):
            tok = tok.strip()
            if len(tok) >= 2:
                skill_tokens.append(tok)

    advice_lines = [
        "# 伯乐逐岗投递策略与避坑建议",
        "",
        f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')} | 数据源：`{os.path.basename(job_csv)}`（共 {len(rows)} 条）",
        "",
    ]
    if profile:
        basic = profile.get("basic", {})
        advice_lines.append(
            f"> 已加载个人求职档案：目标岗位 `{basic.get('target_roles', [])}` | "
            f"期望薪资 `{expected_sal or '未设'}` | 经验 `{basic.get('years_of_experience', '未设')}`"
        )
        advice_lines.append("")

    # 概览表
    top_rows = rows[:args.top]
    advice_lines.append("## 一、优先投递梯队总览")
    advice_lines.append("")
    advice_lines.append("| 排名 | 优先级 | 岗位名称 | 公司名称 | 薪资 | 综合分 | 安全评级 | 关键备注 |")
    advice_lines.append("|:----:|--------|----------|----------|------|:------:|----------|----------|")
    for idx, r in enumerate(top_rows, 1):
        sc = r.get("vetted_score") or r.get("final_score") or r.get("total_score") or "-"
        prio = r.get("apply_priority") or "-"
        rlab = r.get("risk_label") or "⚪ 未背调"
        note = (r.get("vet_summary") or r.get("enterprise_categories") or "-").replace(" | ", " · ").replace("|", "/")[:42]
        advice_lines.append(
            f"| {idx} | {prio} | {r.get('job_title', '')} | {r.get('company_name', '')} | "
            f"{r.get('salary_range', '-')} | {sc} | {rlab} | {note} |"
        )
    advice_lines.append("")

    # 逐岗深度建议
    advice_lines.append("## 二、逐岗行动建议与排雷要点")
    advice_lines.append("")
    for idx, r in enumerate(top_rows, 1):
        cname = r.get("company_name", "")
        title = r.get("job_title", "")
        sal = r.get("salary_range", "未标注")
        jd = r.get("job_description", "")
        ben = r.get("benefits", "")
        url = r.get("job_url", "")
        sc = r.get("vetted_score") or r.get("final_score") or r.get("total_score") or "-"
        v = _match_vet(cname, vet_lookup)

        advice_lines.append(f"### {idx}. {title} — {cname}（{sal} | 评分 {sc}）")
        if url:
            advice_lines.append(f"- **岗位链接**：{url}")
        advice_lines.append(f"- **基础条件**：{r.get('city', '')} {r.get('location', '')} | 经验：{r.get('experience', '-')} | 学历：{r.get('education', '-')} | 来源：{r.get('source', '-')}")
        if r.get("enterprise_categories"):
            advice_lines.append(f"- **政府资质**：{r['enterprise_categories']}")

        # 企业安全结论
        if v:
            advice_lines.append(f"- **企业背调（天眼查/企查查）**：{v['risk_label']} — {v['vet_summary']}")
            if v["red_flags"]:
                advice_lines.append(f"  - ⚠️ **避坑警告**：" + "；".join(v["red_flags"]))
            if v["yellow_flags"]:
                advice_lines.append(f"  - 🔍 **核实提醒**：" + "；".join(v["yellow_flags"]))
        else:
            advice_lines.append("- **企业背调**：⚪ 尚未完成天眼查/企查查核验，投递或约面之前建议先跑一次背调。")

        # 个人匹配度与动作建议
        corpus = f"{title} {jd} {ben}"
        hit_skills = [t for t in skill_tokens if t.lower() in corpus.lower()]
        sal_k = _salary_max_k(sal)
        action_tips = []
        if v and v["risk_level"] == "RED":
            action_tips.append("不建议投递；若对方主动联系，切勿缴纳任何押金/培训费或签不明协议。")
        else:
            if hit_skills:
                action_tips.append(f"简历顶部突出匹配技能：**{'、'.join(hit_skills[:5])}**。")
            if projects:
                action_tips.append(f"投递/打招呼优先附带代表项目「{projects[0].get('name', '')}」的量化结果。")
            if exp_min_k and sal_k and sal_k < exp_min_k:
                action_tips.append(f"该岗薪资上限（{sal_k:.0f}k）低于你的期望下限（{exp_min_k:.0f}k），沟通前先问清楚总包结构与调薪空间，避免白跑。")
            elif sal_k:
                advice_anchor = round(sal_k * 0.85)
                action_tips.append(f"谈薪参考：若 JD 匹配度高，可将期望报价锚定在约 **{advice_anchor}k-{int(sal_k)}k** 区间。")
            if deal_breakers:
                hit_db = [d for d in deal_breakers if any(tok in corpus for tok in re.split(r"[/\s]+", d) if len(tok) >= 2)]
                if hit_db:
                    action_tips.append(f"注意可能触及个人底线词：**{'、'.join(hit_db)}**，建议先确认再决定是否赴面。")
        if not action_tips:
            action_tips.append("建议结合 JD 拆解前 3 条硬要求微调简历关键词后投递。")
        advice_lines.append("- **投递与沟通建议**：" + " ".join(action_tips))

        # 沟通/面试前必问探底问题
        default_qs = [
            "确认劳动合同签约主体、社保公积金缴纳基数与入职缴纳时间",
            "确认薪资结构（固定底薪 vs 绩效比例、年终奖是否写入 Offer）及考勤制度",
        ]
        qs = list(v.get("verify_questions", [])) if (v and v.get("verify_questions")) else default_qs
        advice_lines.append("- **沟通过程必问核实问题**：")
        for q in qs[:3]:
            advice_lines.append(f"  - {q}")
        advice_lines.append("")

    os.makedirs(VET_DIR, exist_ok=True)
    out_path = os.path.join(VET_DIR, "job_advice.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(advice_lines))
    print(f"[OK] 逐岗投递策略与避坑建议已生成: {out_path}")


def cmd_status(args):
    q_path = os.path.join(VET_DIR, "vet_queue.json")
    v_path = os.path.join(VET_DIR, "company_vet.json")
    q_cnt = len(json.load(open(q_path, encoding="utf-8")).get("companies", [])) if os.path.exists(q_path) else 0
    if os.path.exists(v_path):
        comps = json.load(open(v_path, encoding="utf-8")).get("companies", [])
        red = sum(1 for c in comps if c["risk_level"] == "RED")
        yel = sum(1 for c in comps if c["risk_level"] == "YELLOW")
        grn = sum(1 for c in comps if c["risk_level"] == "GREEN")
        print(f"待背调队列: {q_cnt} 家 | 已核验: {len(comps)} 家 (🟢{grn} / 🟡{yel} / 🔴{red})")
    else:
        print(f"待背调队列: {q_cnt} 家 | 已核验: 0 家")


def main():
    parser = argparse.ArgumentParser(description="伯乐企业背调防骗与岗位建议引擎")
    parser.add_argument("--config", default="config.yaml")
    sub = parser.add_subparsers(dest="command")

    p_prep = sub.add_parser("prepare", help="导出待背调企业队列及天眼查/企查查查询链接")
    p_prep.add_argument("--top", type=int, default=20)
    p_prep.add_argument("--companies", help="手动指定逗号分隔的企业名称列表（单企快速背调）")

    p_ver = sub.add_parser("verify-evidence", help="校验背调证据并计算防骗风险评级")
    p_ver.add_argument("--input", required=True, help="背调原始证据 JSON 路径")

    sub.add_parser("merge", help="将企业背调结果合并到岗位表并生成防骗报告")

    p_adv = sub.add_parser("advise", help="生成结合背调和个人履历的逐岗投递建议")
    p_adv.add_argument("--profile", help="个人求职档案 YAML 路径（默认 data/profile.yaml）")
    p_adv.add_argument("--top", type=int, default=15)

    sub.add_parser("status", help="查看背调进度")

    args = parser.parse_args()
    if args.command == "prepare":
        cmd_prepare(args)
    elif args.command == "verify-evidence":
        cmd_verify_evidence(args)
    elif args.command == "merge":
        cmd_merge(args)
    elif args.command == "advise":
        cmd_advise(args)
    elif args.command == "status":
        cmd_status(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
