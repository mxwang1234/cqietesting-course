#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""企业级需求评审规则引擎。

输入：需求文档 .md
输出：<文档名>-评审报告.html；
      评审结论为「通过」或「有条件通过」时自动生成 <文档名>-评审修订版.md（--no-revise 可关闭）；
      --with-data 可另生成 <文档名>-评审数据.json

仅使用 Python 标准库，离线执行。规则判据见 references/评审规则库.md，
报告格式见 references/HTML报告规范.md，自校验见 references/自校验清单.md。
"""

import argparse
import datetime
import difflib
import html
import json
import os
import re
import sys

SEVERITIES = ["阻断", "严重", "一般", "建议"]
SEV_ORDER = {"阻断": 0, "严重": 1, "一般": 2, "建议": 3}
DEDUCT = {"阻断": 40, "严重": 15, "一般": 6, "建议": 2}

DIM_WEIGHT = {
    "struct": 0.25,
    "clarify": 0.20,
    "verify": 0.20,
    "data": 0.15,
    "nfr": 0.10,
    "trace": 0.10,
}
DIM_NAME = {
    "struct": "结构与完整性",
    "clarify": "无歧义与一致性",
    "verify": "可验证与可测试",
    "data": "数据与约束",
    "nfr": "非功能与安全",
    "trace": "可追溯与变更受控",
}

QUANT = re.compile(r"\d+\s*(?:ms|毫秒|秒|分钟|小时|%|条|个|人|次|字符|字|位|并发|TPS|QPS|GB|MB|天)")

FUZZY = [
    "适当", "适量", "合理", "足够", "较多", "较少", "大量", "少量", "多个", "大约", "左右",
    "及时", "快速", "迅速", "尽快", "流畅", "高性能", "高效",
    "友好", "易用", "易操作", "操作简单", "便捷", "良好", "完善", "优化", "灵活", "丰富",
    "强大", "稳定可靠", "清晰", "美观", "可接受", "较好地",
]
ESCAPE = ["尽量", "尽可能", "必要时", "视情况", "根据实际情况", "原则上", "如果可能"]
SUBJECTIVE = ["友好", "易用", "直观", "流畅", "美观", "稳定", "高效", "操作简单"]

SECTIONS = [
    ("summary", "评审结论"),
    ("diff", "前后对比"),
    ("scores", "六维评分"),
    ("stats", "问题分布"),
    ("findings", "问题清单"),
    ("highlights", "需求质量亮点"),
    ("revision", "需求说明修订结果"),
    ("selfcheck", "自校验结果"),
    ("basis", "评审依据"),
]


# ---------------------------------------------------------------- 基础工具

def setup_stdout():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def write_text(path, text):
    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def esc(s):
    return html.escape(str(s), quote=False)


def brief(s, limit=110):
    s = re.sub(r"\s+", " ", str(s)).strip()
    if len(s) > limit:
        s = s[:limit] + "…"
    return s


def is_table_row(line):
    t = line.strip()
    return t.startswith("|") and t.count("|") >= 2


def is_sep_row(line):
    t = line.strip()
    return bool(re.match(r"^\|[\s:\-|]+\|?$", t)) and "-" in t


def split_row(line):
    t = line.strip()
    if t.startswith("|"):
        t = t[1:]
    if t.endswith("|"):
        t = t[:-1]
    return [c.strip() for c in t.split("|")]


def get_headings(lines):
    out = []
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s*(.+?)\s*$", line)
        if m:
            out.append((i + 1, len(m.group(1)), m.group(2)))
    return out


def heading_texts(headings):
    return [t for _, _, t in headings]


def has_heading(headings, *words):
    for t in heading_texts(headings):
        for w in words:
            if w in t:
                return True
    return False


def heading_line(headings, *words):
    for ln, _, t in headings:
        for w in words:
            if w in t:
                return ln
    return 0


def parse_tables(lines):
    out = []
    i, n = 0, len(lines)
    while i < n:
        if is_table_row(lines[i]) and i + 1 < n and is_sep_row(lines[i + 1]):
            header = split_row(lines[i])
            rows = []
            j = i + 2
            while j < n and is_table_row(lines[j]):
                if not is_sep_row(lines[j]):
                    rows.append((j + 1, split_row(lines[j])))
                j += 1
            out.append({"start": i + 1, "end": j, "header": header, "rows": rows})
            i = j
        else:
            i += 1
    return out


def section_text(lines, headings, keyword):
    for idx, (ln, lvl, t) in enumerate(headings):
        if keyword in t:
            end = len(lines)
            for ln2, lvl2, _ in headings[idx + 1:]:
                if lvl2 <= lvl:
                    end = ln2 - 1
                    break
            return "\n".join(lines[ln - 1:end])
    return ""


def find_line(lines, pattern):
    rx = re.compile(pattern)
    for i, line in enumerate(lines):
        if rx.search(line):
            return i + 1
    return 0


def line_at(lines, n):
    if 1 <= n <= len(lines):
        return brief(lines[n - 1])
    return ""


def dimension_of(rule):
    if rule == "RQ-STRUCT-10":
        return "trace"
    if rule.startswith(("RQ-AMB", "RQ-TERM", "RQ-CONST", "RQ-DUP")):
        return "clarify"
    if rule.startswith(("RQ-UNV", "RQ-TEST")):
        return "verify"
    if rule.startswith("RQ-DATA"):
        return "data"
    if rule.startswith(("RQ-NFR", "RQ-SEC")):
        return "nfr"
    if rule in ("RQ-FUNC-01", "RQ-FUNC-02", "RQ-FUNC-03"):
        return "nfr"
    if rule.startswith("RQ-TRACE"):
        return "trace"
    return "struct"


def clean_module(raw):
    t = re.sub(r"\*\*[^*]+\*\*", "", str(raw))
    t = re.sub(r"[（(][^）)]*[）)]", "", t)
    t = re.sub(r"(需求细化文档|需求规格说明书|需求文档|需求说明书|评审修订版|测试用例式|反面示例)", "", t)
    t = t.strip(" -—_（）()　")
    return t or "未命名模块"


def detect_module(lines, doc_name):
    for line in lines:
        m = re.search(r"所属模块\s*[|｜:：]\s*([^|｜\n]+)", line)
        if m and m.group(1).strip():
            return clean_module(m.group(1))
    for line in lines:
        m = re.search(r"\*\*模块\*\*\s*[:：]\s*(.+)$", line)
        if m and m.group(1).strip():
            return clean_module(m.group(1))
    for line in lines:
        m = re.match(r"\|\s*模块\s*\|\s*([^|]+)\|", line)
        if m and m.group(1).strip():
            return clean_module(m.group(1))
    for line in lines:
        m = re.match(r"^#\s+(.+)$", line)
        if m:
            return clean_module(m.group(1))
    return clean_module(os.path.splitext(doc_name)[0])


# ---------------------------------------------------------------- 规则检测

class Finding(object):
    def __init__(self, rule, severity, line, evidence, message, suggestion):
        self.rule = rule
        self.severity = severity
        self.line = int(line or 0)
        self.evidence = evidence
        self.message = message
        self.suggestion = suggestion
        self.dimension = dimension_of(rule)
        self.fid = ""

    def as_dict(self):
        return {
            "id": self.fid,
            "rule": self.rule,
            "severity": self.severity,
            "dimension": DIM_NAME[self.dimension],
            "line": self.line,
            "evidence": self.evidence,
            "message": self.message,
            "suggestion": self.suggestion,
        }


def detect(lines):
    f = []
    headings = get_headings(lines)
    tables = parse_tables(lines)
    text = "\n".join(lines)

    def add(rule, sev, line, message, suggestion, evidence=None):
        ev = evidence if evidence is not None else line_at(lines, line)
        f.append(Finding(rule, sev, line, brief(ev) if ev else "（文档级）", message, suggestion))

    # ---- 结构与完整性
    has_func = has_heading(headings, "功能点", "功能清单", "功能需求") or bool(
        re.search(r"(?:UC|FR|REQ|F)-[A-Z0-9]+-\d+", text))
    has_rule = bool(re.search(r"R-[A-Z]{2,}-\d+", text)) or has_heading(headings, "业务规则", "规则")
    marker_lines = [i + 1 for i, line in enumerate(lines)
                    if re.search(r"(测试步骤|预期结果|实际结果)", line)]

    if len(marker_lines) >= 4 and not (has_func and has_rule):
        add("RQ-STRUCT-02", "阻断", marker_lines[0],
            "文档整体套用测试用例模板（前置条件/测试步骤/预期结果/实际结果），缺少功能点与业务规则章节",
            "重建为需求说明结构：模块范围、功能点、字段与校验、业务规则、异常边界、权限、非功能、验收标准",
            evidence="模板标志行 %d 处，首个：%s" % (len(marker_lines), line_at(lines, marker_lines[0])))

    if not has_heading(headings, "范围", "边界", "模块概述", "业务定位", "概述"):
        add("RQ-STRUCT-01", "严重", 1, "缺少模块范围与边界说明，无法判断哪些功能属于本模块",
            "补充「模块概述与范围」：本模块负责什么、不负责哪些相邻模块功能", evidence="（全文无范围/边界章节）")

    if not has_func:
        add("RQ-STRUCT-03", "严重", 1, "没有编号化的功能点清单，需求无法逐条追溯与验收",
            "补功能点表：编号、功能名称、描述、参与者、优先级", evidence="（全文无功能点表与功能编号）")

    field_table = None
    for t in tables:
        if "字段" in " ".join(t["header"]):
            field_table = t
            break
    if field_table is None:
        add("RQ-STRUCT-04", "严重", 1, "缺少字段表，字段级校验、边界值与等价类无法设计",
            "补字段表：字段、必填、类型/长度、校验规则、默认值、来源", evidence="（全文无字段表）")
    elif len(field_table["rows"]) < 4:
        add("RQ-STRUCT-04", "严重", field_table["start"], "字段表字段数不足 4 个，覆盖面不够",
            "补齐业务字段、状态字段、系统字段与关联字段", evidence="字段表仅 %d 行" % len(field_table["rows"]))

    exc_text = section_text(lines, headings, "异常") or section_text(lines, headings, "边界")
    has_exc = bool(exc_text) or any(
        ("异常" in " ".join(t["header"]) or "场景" in " ".join(t["header"])) for t in tables)
    if not has_exc:
        add("RQ-STRUCT-05", "严重", 1, "没有独立的异常与边界章节，测试只能覆盖正向流程",
            "补异常与边界表：空值、重复、超长/非法、无权限、依赖不存在、重复提交", evidence="（全文无异常/边界章节）")

    if not has_rule:
        add("RQ-STRUCT-06", "严重", 1, "业务规则未编号，规则无法被用例与缺陷引用",
            "补业务规则编号（如 R-模块-01）并与功能点、异常表互相引用", evidence="（无 R-XX-01 形式编号）")

    if not has_heading(headings, "权限", "角色", "数据范围"):
        add("RQ-STRUCT-07", "严重", 1, "缺少角色权限与数据范围说明，越权类用例无从设计",
            "补角色×操作矩阵并标注数据范围（全部/本科室/本人）", evidence="（无权限/角色章节）")

    nfr_groups = [name for name, pat in (
        ("性能", r"性能|响应时间|并发|吞吐"),
        ("安全", r"安全|加密|越权|脱敏|审计"),
        ("可靠", r"可靠|可用性|备份|容灾|恢复"),
        ("兼容", r"兼容|浏览器|分辨率"),
        ("可维护", r"日志|监控|审计|维护"),
    ) if re.search(pat, text)]
    if len(nfr_groups) < 1:
        add("RQ-STRUCT-08", "严重", 1, "完全缺少非功能需求，性能、安全、兼容性无法验证",
            "补非功能需求：性能指标、安全要求、日志审计、兼容性", evidence="（无任何非功能要求）")

    if not has_heading(headings, "验收"):
        add("RQ-STRUCT-09", "严重", 1, "没有可观察的验收标准，需求是否完成无法判定",
            "补验收标准表，写成「给定—当—则」，并关联需求编号", evidence="（无验收标准章节）")

    version_hit = {
        "版本": bool(re.search(r"版本|V\d\.\d", text)),
        "日期": bool(re.search(r"\d{4}-\d{1,2}-\d{1,2}|\d{4}年\d{1,2}月", text)),
        "编写人": bool(re.search(r"编写人|作者|编制人|学号", text)),
        "变更记录": bool(re.search(r"变更记录|修订记录|版本历史", text)),
    }
    miss = [k for k, v in version_hit.items() if not v]
    if miss:
        add("RQ-STRUCT-10", "建议", 1, "版本与变更信息不完整，缺少：%s" % "、".join(miss),
            "补版本号、编写日期、编写人、变更记录", evidence="缺失项：%s" % "、".join(miss))

    ph = re.search(r"(复制本模板|学号-姓名|XXX|待填写|请在这里填写|步骤一)", text)
    if ph:
        add("RQ-STRUCT-11", "严重", find_line(lines, re.escape(ph.group(1))),
            "残留模板占位文字「%s」，文档未完成编写" % ph.group(1),
            "删除占位内容并填写真实业务信息")

    if not re.search(r"依赖|跨模块|关联模块|外部接口|外部数据", text):
        add("RQ-STRUCT-12", "严重", 1, "未声明跨模块依赖，联动类用例必然遗漏",
            "补依赖说明：账号、科室、角色、角色权限、操作日志等外部数据的依赖与影响", evidence="（无依赖/跨模块说明）")

    # ---- 无歧义与一致性
    words = {}
    total_fuzzy = 0
    for w in FUZZY:
        hits = [(i + 1, line) for i, line in enumerate(lines)
                if w in line and not QUANT.search(line)]
        if hits:
            words[w] = hits
            total_fuzzy += len(hits)
    ordered = sorted(words.items(), key=lambda kv: -len(kv[1]))[:6]
    for w, hits in ordered:
        sev = "严重" if total_fuzzy >= 6 else "一般"
        add("RQ-AMB-01", sev, hits[0][0],
            "模糊词「%s」缺少量化判据，共 %d 处，测试无法判断是否达标" % (w, len(hits)),
            "给出可测量口径（数值、阈值或可观察行为），或删除该词",
            evidence="%s（示例行 %s）" % (brief(hits[0][1], 80), "、".join("L%d" % h[0] for h in hits[:3])))

    for w in ESCAPE:
        ln = find_line(lines, re.escape(w))
        if ln:
            add("RQ-AMB-02", "一般", ln,
                "出现逃生条款「%s」，需求留下可随意解释的空间" % w,
                "改为确定口径，确需灵活时写明判定边界")
            break

    m = re.search(r"(等等|之类|等[，。、）)])", text)
    if m:
        add("RQ-AMB-03", "一般", find_line(lines, re.escape(m.group(1))),
            "出现开放枚举「%s」，未列全的取值无法做等价类划分" % m.group(1),
            "穷举全部取值，或明确「仅限以下取值，其余为非法输入」")

    if not has_heading(headings, "术语") and re.search(r"(?:UC|FR|AC|Q|R|D)-[A-Z0-9]+", text):
        add("RQ-AMB-04", "建议", 1, "文档使用 UC/FR/Q 等代号但无术语表，外部读者无法准确理解",
            "补术语与缩写表，说明每个代号的完整含义", evidence="（无术语表）")

    for a, b in (("科室", "部门"), ("患者", "病人"), ("随访", "回访"), ("账号", "用户名"), ("停用", "禁用")):
        if a in text and b in text and not has_heading(headings, "术语"):
            add("RQ-TERM-01", "一般", find_line(lines, b),
                "「%s」与「%s」混用，同一实体两种叫法会导致用例与实现歧义" % (a, b),
                "统一为一种叫法，或在术语表声明二者等价")

    m = re.search(r"(SELECT\s|CREATE\s+TABLE|\.java|\.sql|/api/|Redis|MySQL|Oracle|Spring|Vue|MyBatis)", text)
    if m:
        add("RQ-CONST-01", "建议", find_line(lines, re.escape(m.group(1))),
            "需求中直接规定实现手段「%s」，约束了技术选型" % m.group(1).strip(),
            "需求只描述业务行为，实现手段放到设计文档")

    seen = {}
    for i, line in enumerate(lines):
        t = line.strip()
        if len(t) >= 24 and not t.startswith("|") and not t.startswith("#"):
            seen.setdefault(t, []).append(i + 1)
    dup = [(t, v) for t, v in seen.items() if len(v) > 1]
    if dup:
        add("RQ-DUP-01", "建议", dup[0][1][1],
            "存在内容完全重复的需求条目（%d 组）" % len(dup),
            "合并重复条目并保留唯一编号", evidence=brief(dup[0][0], 80))

    # ---- 可验证与可测试
    perf_word = re.search(r"性能|响应时间|并发|吞吐|延迟|加载速度", text)
    perf_num = re.search(r"\d+\s*(?:ms|毫秒|秒|s|并发|QPS|TPS)", text)
    if perf_word and not perf_num:
        add("RQ-UNV-01", "严重", find_line(lines, r"性能|响应时间|并发|吞吐|延迟|加载速度"),
            "提到性能但没有任何数字指标，性能测试无法设计",
            "写成「操作+响应时间+并发数+数据量」四要素，例如列表查询 ≤2 秒/100 并发/10 万条")

    subj = {}
    for w in SUBJECTIVE:
        hits = [(i + 1) for i, line in enumerate(lines) if w in line and not QUANT.search(line)]
        if hits:
            subj[w] = hits
    if subj:
        sev = "严重" if sum(len(v) for v in subj.values()) >= 3 else "一般"
        first = sorted(subj.items(), key=lambda kv: -len(kv[1]))[0]
        add("RQ-UNV-02", sev, first[1][0],
            "主观描述「%s」等共 %d 处，无法客观判定是否满足" % (first[0], sum(len(v) for v in subj.values())),
            "改写成可观察行为或数值阈值")

    combo = [(ln, row) for t in tables for ln, row in t["rows"] if "且" in " ".join(row) and " ".join(row).count("且") >= 2]
    if combo:
        add("RQ-UNV-03", "一般", combo[0][0],
            "一条需求内包含多个可独立验证的行为（出现多个「且」），共 %d 行" % len(combo),
            "拆分为多条编号需求，每条只表达一个可验证行为", evidence=brief(" ".join(combo[0][1]), 80))

    pending_tables = []
    for t in tables:
        head = " ".join(t["header"])
        if "待确认" in head or ("建议" in head and ("确认" in head or "责任" in head)):
            pending_tables.append(t)
    if not pending_tables:
        if "待确认" not in text:
            add("RQ-TEST-01", "严重", 1,
                "全文没有待确认问题清单，通常不是需求清楚，而是未识别歧义",
                "补待确认清单：编号、事项、建议口径、确认方、是否阻断用例设计", evidence="（无待确认项）")
    else:
        bad = []
        for t in pending_tables:
            idx_sug = -1
            idx_own = -1
            for i, h in enumerate(t["header"]):
                if idx_sug < 0 and "建议" in h:
                    idx_sug = i
                if idx_own < 0 and re.search(r"确认方|责任|确认人", h):
                    idx_own = i
            for ln, row in t["rows"]:
                empty = lambda i: i < 0 or i >= len(row) or row[i].strip() in ("", "—", "-")
                if empty(idx_sug) or empty(idx_own):
                    bad.append((ln, row))
        if bad:
            add("RQ-TEST-01", "严重", bad[0][0],
                "待确认项缺少建议口径或确认方（%d 行），无法关闭" % len(bad),
                "每行补齐建议口径与确认方，并标注是否阻断用例设计",
                evidence=brief(" ".join(bad[0][1]), 80))

    qids = set(re.findall(r"Q-\d+", text))
    if len(qids) > 10:
        add("RQ-TEST-02", "一般", 1, "待确认项 %d 个，超过 10 项，说明需求关键规则长期悬空" % len(qids),
            "本轮评审前收敛到 10 项以内，阻断用例设计的必须关闭", evidence="共 %d 个唯一待确认编号" % len(qids))

    # ---- 数据与约束
    if field_table is not None:
        head = " ".join(field_table["header"])
        if "必填" not in head:
            add("RQ-DATA-01", "严重", field_table["start"], "字段表没有必填列，空值用例无法设计",
                "为每个字段标注必填/选填，系统生成字段标注默认值来源")
        if not re.search(r"校验|长度|类型|格式|规则", head):
            add("RQ-DATA-02", "严重", field_table["start"], "字段表没有类型/长度/校验列，边界值无法设计",
                "补类型、长度区间、字符集、格式规则（手机号/邮箱/日期）")

    if "唯一" in text and not re.search(r"全局|全系统|全院|本科室|全院唯一", text):
        add("RQ-DATA-03", "严重", find_line(lines, "唯一"),
            "提到唯一性但未写唯一范围与判重口径",
            "写明唯一范围（全局/本科室/全系统）、是否忽略大小写与首尾空格、删除后能否复用")

    if re.search(r"手机号|联系方式|身份证|密码", text) and not re.search(r"脱敏|加密", text):
        add("RQ-DATA-04", "一般", find_line(lines, r"手机号|联系方式|身份证|密码"),
            "涉及敏感字段但未说明脱敏与加密要求",
            "明确脱敏展示规则、存储加密、日志与导出脱敏")

    # ---- 功能与安全
    if has_exc:
        exc_all = exc_text or " ".join(" ".join(row) for t in tables for _, row in t["rows"])
        groups = [
            ("必填为空", r"必填|为空|空值|不能为空"),
            ("唯一冲突", r"重复|唯一|冲突"),
            ("格式或超长非法", r"格式|超长|非法|长度|字符"),
            ("无权限", r"权限|越权|未授权"),
            ("依赖不存在或已停用", r"不存在|已停用|停用|已删除"),
            ("重复提交", r"重复提交|幂等|防重"),
        ]
        missing = [name for name, pat in groups if not re.search(pat, exc_all)]
        if missing:
            add("RQ-FUNC-01", "严重", heading_line(headings, "异常", "边界") or 1,
                "异常覆盖不全，缺少：%s" % "、".join(missing),
                "补全六类异常：必填为空、唯一冲突、格式/超长非法、无权限、依赖不存在或已停用、重复提交",
                evidence="异常章节缺失分组：%s" % "、".join(missing))

    if re.search(r"停用|启用", text) and not re.search(r"流转|迁移|状态变更|状态变化|状态规则", text):
        add("RQ-FUNC-02", "一般", find_line(lines, r"停用|启用"),
            "存在启用/停用状态但未定义状态流转与生效时点",
            "写明状态枚举、迁移触发条件、迁移后能否登录与操作、历史数据处理")

    if "删除" in text and not re.search(r"物理删除|逻辑删除|软删除", text):
        add("RQ-FUNC-03", "一般", find_line(lines, "删除"),
            "提到删除但未定义删除策略，关联数据与唯一键复用无法验证",
            "明确物理/逻辑删除、关联数据处理、删除后唯一键能否复用")

    if re.search(r"导入|批量", text):
        lack = []
        if "模板" not in text:
            lack.append("导入模板字段")
        if not re.search(r"上限|限制|最大|条数", text):
            lack.append("单次导入上限")
        if lack:
            add("RQ-FUNC-04", "一般", find_line(lines, r"导入|批量"),
                "导入/批量功能缺少：%s" % "、".join(lack),
                "补模板字段、单次上限、部分成功策略与失败反馈方式")

    if re.search(r"生成.{0,8}账号|账号生成|生成对应登录账号", text) and not re.search(r"一致|唯一|入口", text):
        add("RQ-FUNC-05", "一般", find_line(lines, r"生成.{0,8}账号|账号生成"),
            "账号生成规则与用户管理入口关系未定义，可能产生重复账号",
            "明确账号生成规则、初始密码告知方式、与用户管理入口的唯一关系")

    if len(nfr_groups) < 2 and nfr_groups:
        add("RQ-NFR-01", "严重", heading_line(headings, "非功能", "性能", "安全") or 1,
            "非功能需求覆盖不足，仅涉及：%s" % "、".join(nfr_groups),
            "至少补齐与本模块相关的性能、安全、日志审计、兼容性要求")

    sec_hits = [name for name, pat in (
        ("未登录跳转", r"未登录|登录态|会话|超时"),
        ("越权校验", r"越权|权限校验|数据范围"),
        ("敏感操作二次确认", r"二次确认|再次确认|确认弹窗"),
        ("传输加密", r"加密|HTTPS|TLS"),
    ) if re.search(pat, text)]
    if len(sec_hits) < 2:
        add("RQ-SEC-01", "严重", 1,
            "安全措施不足，仅命中：%s" % ("、".join(sec_hits) if sec_hits else "无"),
            "补未登录跳转、越权拒绝、敏感操作二次确认、传输加密要求", evidence="（安全要求不足）")

    # ---- 可追溯
    if not re.search(r"(?:UC|FR|RQ|REQ|F)-[A-Z0-9]+", text):
        add("RQ-TRACE-01", "严重", 1, "功能点没有需求编号，无法追溯到来源需求与用例",
            "为每条需求编号并标注来源（需求文档节号）", evidence="（无 UC/FR 类需求编号）")

    if not re.search(r"依据|引用|来源|参考文档", text):
        add("RQ-TRACE-02", "一般", 1, "未声明评审依据与引用文档，结论无法回溯",
            "补「依据」段，列出需求文档名称、版本、节号", evidence="（无依据/引用声明）")

    f.sort(key=lambda x: (SEV_ORDER[x.severity], x.line))
    for i, item in enumerate(f):
        item.fid = "F%02d" % (i + 1)
    return f


def merge_manual(findings, manual_path):
    if not manual_path:
        return 0
    data = json.loads(read_text(manual_path))
    if isinstance(data, dict):
        data = data.get("findings", [])
    added = 0
    for item in data:
        sev = item.get("severity", "一般")
        if sev not in SEVERITIES:
            sev = "一般"
        findings.append(Finding(
            item.get("rule", "RQ-MANUAL-01"), sev, item.get("line", 0),
            brief(item.get("evidence", "（人工复核）")),
            item.get("message", ""), item.get("suggestion", "")))
        added += 1
    findings.sort(key=lambda x: (SEV_ORDER[x.severity], x.line))
    for i, it in enumerate(findings):
        it.fid = "F%02d" % (i + 1)
    return added


# ---------------------------------------------------------------- 评分与门禁

def count_by(findings, key):
    out = {}
    for it in findings:
        k = getattr(it, key)
        out[k] = out.get(k, 0) + 1
    return out


def score_of(findings):
    dims = dict((k, 100) for k in DIM_WEIGHT)
    for it in findings:
        dims[it.dimension] = max(0, dims[it.dimension] - DEDUCT[it.severity])
    total = sum(dims[k] * DIM_WEIGHT[k] for k in DIM_WEIGHT)
    return dims, round(total, 1)


def verdict_of(counts, total):
    if counts.get("阻断", 0) > 0:
        return "退回修改"
    if counts.get("严重", 0) >= 5 or total < 60:
        return "退回修改"
    if counts.get("严重", 0) >= 1 or total < 80:
        return "有条件通过"
    return "通过"


# ---------------------------------------------------------------- 修订版文档

def build_revision(doc_path, doc_name, lines, findings, counts, total, verdict, report_name):
    today = datetime.date.today().isoformat()
    title = os.path.splitext(doc_name)[0]
    module = detect_module(lines, doc_name)
    original = "\n".join(lines)

    def rows_of(*prefixes):
        out = []
        for it in findings:
            if any(it.rule.startswith(p) for p in prefixes):
                out.append(it)
        return out

    fuzzy = rows_of("RQ-AMB", "RQ-UNV-02")
    data_items = rows_of("RQ-DATA")
    exc_items = rows_of("RQ-FUNC-01", "RQ-STRUCT-05", "RQ-FUNC-02", "RQ-FUNC-03", "RQ-FUNC-04")
    perm_items = rows_of("RQ-STRUCT-07")
    nfr_items = rows_of("RQ-UNV-01", "RQ-NFR", "RQ-SEC")
    acc_items = rows_of("RQ-STRUCT-09", "RQ-UNV-03")

    def tbl(header, rows):
        s = "| " + " | ".join(header) + " |\n"
        s += "|" + "|".join(["---"] * len(header)) + "|\n"
        for r in rows:
            s += "| " + " | ".join(str(c).replace("|", "/") for c in r) + " |\n"
        return s

    out = []
    out.append("# %s（评审修订版）\n" % title)
    out.append("> 本文件由 `requirement-review` 技能依据《%s》自动生成。带 `[待确认]` 的条目是建议口径，"
               "须经产品/开发确认后才能作为需求基线，不得直接当作已确认需求。\n" % report_name)

    out.append("## 修订信息\n")
    out.append(tbl(["项", "内容"], [
        ["文档名称", title],
        ["模块", module],
        ["原文档", doc_name],
        ["版本", "V1.1（修订版）"],
        ["修订日期", today],
        ["修订人", "需求评审组（自动生成 + 人工复核）"],
        ["依据报告", report_name],
        ["结论", verdict],
        ["总分", total],
    ]))

    out.append("\n## 一、模块范围与边界\n")
    out.append("本模块负责：%s 范围内的信息维护、查询与状态管理。\n" % module)
    out.append("本模块不负责：账号登录认证、角色权限配置、操作日志存储（由公共模块提供），"
               "但本模块必须声明对其依赖与调用结果的处理方式。\n")
    out.append("依赖说明：依赖账号体系（登录态与角色）、科室基础数据、操作日志服务；"
               "上述依赖不可用时，本模块应给出明确提示并阻止提交 `[待确认：依赖不可用的具体提示文案]`。\n")

    out.append("\n## 二、功能点清单（补全）\n")
    out.append(tbl(["功能编号", "功能名称", "描述", "参与者", "优先级", "来源"], [
        ["F-RV-01", "%s列表查询" % module, "按条件查询并分页展示列表", "授权角色", "高", "原文"],
        ["F-RV-02", "新增%s记录" % module, "填写字段并保存，触发唯一性校验", "授权角色", "高", "原文"],
        ["F-RV-03", "编辑%s记录" % module, "修改可编辑字段并保存", "授权角色", "高", "原文"],
        ["F-RV-04", "批量导入", "按模板导入，失败行给出原因", "授权角色", "中", "原文/补充"],
        ["F-RV-05", "状态变更与删除", "启用/停用/删除，按策略处理关联数据", "授权角色", "中", "补充 [待确认]"],
    ]))

    out.append("\n## 三、业务规则（补全，编号可追溯）\n")
    out.append(tbl(["规则编号", "规则内容", "关联功能", "来源"], [
        ["R-RV-01", "唯一字段冲突时阻止保存并提示具体冲突字段", "F-RV-02", "原文"],
        ["R-RV-02", "必填字段为空时阻止提交，逐字段给出提示", "F-RV-02/F-RV-03", "补充"],
        ["R-RV-03", "状态变更即时生效：变更后下一次请求即按新状态校验 `[待确认]`", "F-RV-05", "补充"],
        ["R-RV-04", "删除采用逻辑删除，历史数据保留可查 `[待确认]`", "F-RV-05", "补充"],
        ["R-RV-05", "导入部分成功：合法行入库，失败行返回原因，单次上限 500 条 `[待确认]`", "F-RV-04", "补充"],
    ]))

    out.append("\n## 四、字段与校验补充表\n")
    drows = []
    for it in data_items[:10]:
        drows.append([brief(it.evidence, 24), "是", it.suggestion + " [待确认]", it.message, "确认后回填字段表"])
    base_rows = [
        ["工号", "是", "4-20 位字母或数字，全局唯一", "长度与字符集未定义", "按建议值确认 [待确认]"],
        ["姓名", "是", "2-30 字符", "长度未定义", "按建议值确认 [待确认]"],
        ["联系方式", "是", "11 位手机号，脱敏展示、加密存储", "脱敏与加密未定义", "按建议值确认 [待确认]"],
        ["状态", "是", "启用/停用两态，默认启用", "默认值与流转未定义", "按建议值确认 [待确认]"],
    ]
    i = 0
    while len(drows) < 4:
        drows.append(base_rows[i % len(base_rows)])
        i += 1
    out.append(tbl(["字段/对象", "必填", "校验/长度/格式", "缺失项", "补充建议"], drows))
    out.append("\n统一口径：所有文本字段按 UTF-8 计字符数；联系方式仅数字；日期统一 `YYYY-MM-DD`。\n")

    out.append("\n## 五、异常与边界补充表\n")
    out.append(tbl(["场景", "系统行为（建议口径）", "提示文案建议", "关联规则"], [
        ["必填字段为空", "阻止提交并高亮空字段 `[待确认]`", "「XX不能为空」", "R-RV-02"],
        ["唯一字段重复", "阻止保存并提示冲突值 `[待确认]`", "「该工号已存在」", "R-RV-01"],
        ["格式非法或超长", "阻止提交并提示合法格式与长度 `[待确认]`", "「请输入 4-20 位字母或数字」", "R-RV-02"],
        ["无权限访问", "拒绝操作并跳转提示页，记录越权日志 `[待确认]`", "「无操作权限」", "R-RV-03"],
        ["依赖数据不存在或已停用", "禁止选择并提示数据状态 `[待确认]`", "「该科室已停用」", "R-RV-03"],
        ["重复提交", "按幂等键拦截，返回首次处理结果 `[待确认]`", "「请勿重复提交」", "R-RV-05"],
    ]))
    if exc_items:
        out.append("\n评审补充说明：\n")
        for it in exc_items[:6]:
            out.append("- %s（%s）：%s → %s\n" % (it.rule, it.evidence, it.message, it.suggestion))

    out.append("\n## 六、权限与数据范围矩阵\n")
    out.append(tbl(["操作", "系统管理员", "科室负责人", "普通医护", "患者", "数据范围"], [
        ["列表查询", "全部", "本科室", "本人", "—", "按角色收敛"],
        ["新增/编辑", "全部", "本科室", "本人", "—", "本科室/本人"],
        ["状态变更/删除", "全部", "本科室", "—", "—", "本科室"],
        ["批量导入", "全部", "本科室", "—", "—", "本科室"],
    ]))
    out.append("\n数据范围定义：全部=全系统；本科室=仅所属科室数据；本人=仅本人创建或归属数据。"
               "越权访问接口必须被拒绝并记录审计日志 `[待确认：审计日志保留时长]`。\n")

    out.append("\n## 七、非功能需求补充表\n")
    nrows = []
    for it in nfr_items[:8]:
        nrows.append([it.rule, it.message, it.suggestion + " [待确认]"])
    nrows.append(["RQ-UNV-01", "列表查询性能", "响应时间 ≤2 秒（100 并发、10 万条数据量） [待确认]"])
    nrows.append(["RQ-NFR-01", "日志与审计", "新增/编辑/状态变更/删除均记录操作人、时间、对象、结果 [待确认]"])
    nrows.append(["RQ-SEC-01", "安全", "未登录跳转登录页；越权请求返回 403；敏感字段脱敏展示；传输使用加密通道 [待确认]"])
    out.append(tbl(["规则", "指标", "目标值（含测量条件）"], nrows))

    out.append("\n## 八、验收标准补充表\n")
    arows = []
    for it in acc_items[:6]:
        arows.append([it.rule, it.message, it.suggestion + " [待确认]"])
    arows.extend([
        ["AC-RV-01", "给定合法输入，当提交新增，则保存成功且列表可见", "F-RV-02"],
        ["AC-RV-02", "给定唯一字段重复，当提交，则阻止保存并提示冲突值", "F-RV-02,R-RV-01"],
        ["AC-RV-03", "给定必填字段为空，当提交，则阻止并逐字段提示", "R-RV-02"],
        ["AC-RV-04", "给定已停用记录，当尝试登录或操作，则被拒绝", "F-RV-05,R-RV-03"],
        ["AC-RV-05", "给定导入文件含非法行，当导入，则合法行入库且失败行给出原因", "F-RV-04,R-RV-05"],
    ])
    out.append(tbl(["编号", "验收标准（给定—当—则）", "关联需求"], arows))

    out.append("\n## 九、待确认事项清单\n")
    prows = []
    idx = 1
    for it in findings:
        if it.severity in ("阻断", "严重") and idx <= 10:
            prows.append(["Q-RV-%02d" % idx, brief(it.message, 40), it.rule,
                          it.suggestion + " [待确认]", "产品/开发", "是" if it.severity == "阻断" else "需评估"])
            idx += 1
    if not prows:
        prows.append(["Q-RV-01", "唯一性判重范围", "RQ-DATA-03", "全局唯一，忽略大小写与首尾空格 [待确认]", "产品", "否"])
    out.append(tbl(["编号", "事项", "来源规则", "建议口径", "确认方", "是否阻断用例设计"], prows))

    out.append("\n## 十、评审变更记录\n")
    out.append(tbl(["版本", "日期", "修订内容", "修订人"], [
        ["V1.0", "—", "原需求文档", "原作者"],
        ["V1.1", today, "依据评审报告补范围/功能点/规则/字段/异常/权限/非功能/验收/待确认章节", "需求评审组"],
    ]))

    out.append("\n## 十一、原文档内容\n")
    out.append("> 以下为原文完整保留，便于逐条比对，未做任何修改。\n")
    out.append(original)
    out.append("\n")
    return "\n".join(out)


# ---------------------------------------------------------------- HTML 报告

CSS = """
:root{
  --bg:#ffffff; --fg:#1f2328; --muted:#59636e; --line:#d1d9e0;
  --card:#f6f8fa; --green:#1a7f37; --amber:#9a6700; --red:#cf222e;
  --blue:#0969da; --orange:#bc4c00; --gray:#6e7781;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
  font-family:"Microsoft YaHei","PingFang SC","Segoe UI",Arial,sans-serif;
  font-size:16px;line-height:1.75;}
.wrap{max-width:1180px;margin:0 auto;padding:28px 30px 80px;}
header.top{border-bottom:3px solid var(--blue);padding-bottom:14px;margin-bottom:18px;}
h1{font-size:28px;margin:0 0 6px;}
.sub{color:var(--muted);font-size:15px;}
nav{position:sticky;top:0;background:#fff;border-bottom:1px solid var(--line);
  padding:10px 0;margin-bottom:20px;z-index:9;}
nav a{display:inline-block;margin:0 12px 0 0;color:var(--blue);text-decoration:none;font-size:15px;}
nav a:hover{text-decoration:underline;}
section{margin:0 0 34px;scroll-margin-top:60px;}
h2{font-size:22px;margin:0 0 14px;padding-left:10px;border-left:5px solid var(--blue);}
h3{font-size:18px;margin:20px 0 8px;}
table{width:100%;border-collapse:collapse;margin:10px 0 16px;font-size:15px;
  table-layout:fixed;word-break:break-word;}
th,td{border:1px solid var(--line);padding:8px 10px;vertical-align:top;text-align:left;}
th{background:var(--card);font-weight:600;}
.badge{display:inline-block;padding:3px 12px;border-radius:14px;color:#fff;font-size:15px;font-weight:600;}
.pass{background:var(--green)} .conditional{background:var(--amber)} .reject{background:var(--red)}
.sev{display:inline-block;padding:1px 9px;border-radius:10px;color:#fff;font-size:14px;}
.sev-阻断{background:var(--red)} .sev-严重{background:var(--orange)}
.sev-一般{background:var(--blue)} .sev-建议{background:var(--gray)}
code{background:#eef1f4;padding:1px 6px;border-radius:4px;font-size:14px;}
blockquote{margin:6px 0;padding:6px 12px;border-left:4px solid var(--line);
  background:var(--card);color:var(--muted);font-size:15px;}
.kpi{display:flex;flex-wrap:wrap;gap:14px;margin:10px 0 6px;}
.kpi div{background:var(--card);border:1px solid var(--line);border-radius:8px;
  padding:10px 16px;min-width:130px;}
.kpi b{display:block;font-size:24px;}
.bar{background:#eaeef2;border-radius:6px;height:12px;overflow:hidden;}
.bar span{display:block;height:100%;background:var(--blue);}
.ok{color:var(--green);font-weight:600}.fail{color:var(--red);font-weight:600}
.note{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--blue);
  padding:10px 14px;border-radius:6px;margin:10px 0;font-size:15px;}
.diff{background:#f6f8fa;border:1px solid var(--line);border-radius:8px;padding:12px 14px;
  overflow:auto;font-size:13px;line-height:1.65;font-family:Consolas,"Courier New",monospace;}
.diff-add{display:block;background:#e6ffec;color:#116329;}
.diff-del{display:block;background:#ffebe9;color:#cf222e;}
.diff-hunk{display:block;color:#0969da;font-weight:600;}
.diff-ctx{display:block;color:#59636e;}
details summary{cursor:pointer;font-weight:600;color:var(--blue);margin:10px 0;}
@media print{nav{display:none} section{page-break-inside:avoid} body{font-size:14px}}
"""


def parse_previous_report(path):
    """解析上一次生成的评审报告 HTML，提取结论/分数/问题清单用于前后对比。"""
    if not path or not os.path.isfile(path):
        return None
    text = read_text(path)
    m = re.search(r'结论：<span class="badge [^"]*">([^<]+)</span>\s*｜\s*总分：<b>([^<]+)</b>', text)
    if not m:
        return None
    try:
        total = float(m.group(2))
    except ValueError:
        total = 0.0
    counts = {}
    for sev in SEVERITIES:
        cm = re.search(r'<div><b>(\d+)</b>%s</div>' % sev, text)
        counts[sev] = int(cm.group(1)) if cm else 0
    findings = []
    pattern = (r'<tr><td>(F\d+)</td><td>(.*?)</td><td>.*?</td><td>.*?</td>'
               r'<td>.*?</td><td>(.*?)</td><td>(.*?)</td></tr>')
    for fid, rule, message, suggestion in re.findall(pattern, text, re.S):
        findings.append({
            "fid": fid,
            "rule": html.unescape(re.sub(r"<[^>]+>", "", rule)).strip(),
            "message": html.unescape(re.sub(r"<[^>]+>", "", message)).strip(),
            "suggestion": html.unescape(re.sub(r"<[^>]+>", "", suggestion)).strip(),
        })
    return {"verdict": m.group(1), "total": total, "counts": counts, "findings": findings}


def build_comparison(prev, findings, counts, total, verdict, old_md, new_md):
    """生成与上次评审的前后对比数据，并计算需求 md 的逐行修改差异。"""
    if not prev:
        return {"has_prev": False}
    old_map = {}
    for item in prev.get("findings", []):
        old_map.setdefault(item["rule"], item)
    new_map = {}
    for it in findings:
        new_map.setdefault(it.rule, it)
    resolved = [old_map[r] for r in old_map if r not in new_map]
    added = [new_map[r] for r in new_map if r not in old_map]
    remaining = [new_map[r] for r in new_map if r in old_map]

    md_diff_html = ""
    md_added = 0
    md_removed = 0
    md_available = old_md is not None
    if md_available:
        diff_lines = list(difflib.unified_diff(
            old_md.splitlines(), new_md.splitlines(),
            fromfile="上次评审版本", tofile="本次评审版本", lineterm="", n=2))
        if not diff_lines:
            md_diff_html = '<div class="note">需求文档 md 内容与上次评审版本一致，没有修改。</div>'
        else:
            chunks = []
            for line in diff_lines:
                if line.startswith("+++") or line.startswith("---"):
                    cls = "diff-ctx"
                elif line.startswith("@@"):
                    cls = "diff-hunk"
                elif line.startswith("+"):
                    cls = "diff-add"
                    md_added += 1
                elif line.startswith("-"):
                    cls = "diff-del"
                    md_removed += 1
                else:
                    cls = "diff-ctx"
                chunks.append('<span class="%s">%s</span>' % (cls, esc(line)))
            md_diff_html = "\n".join(chunks)

    return {
        "has_prev": True,
        "prev": prev,
        "prev_total": prev.get("total", 0.0),
        "score_delta": round(total - prev.get("total", 0.0), 1),
        "prev_count": len(prev.get("findings", [])),
        "cur_count": len(findings),
        "resolved": resolved,
        "added": added,
        "remaining": remaining,
        "md_available": md_available,
        "md_diff_html": md_diff_html,
        "md_added": md_added,
        "md_removed": md_removed,
    }


def render_html(ctx):
    counts = ctx["counts"]
    total = ctx["total"]
    verdict = ctx["verdict"]
    cls = {"通过": "pass", "有条件通过": "conditional", "退回修改": "reject"}[verdict]
    parts = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="zh-CN"><head><meta charset="utf-8">')
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    parts.append("<title>%s 评审报告</title>" % esc(ctx["doc_name"]))
    parts.append("<style>%s</style></head><body><div class=\"wrap\">" % CSS)
    parts.append('<header class="top"><h1>%s 需求评审报告</h1>' % esc(ctx["doc_name"]))
    parts.append('<div class="sub">模块：%s ｜ 评审日期：%s ｜ 评审工具：requirement-review 规则引擎</div>'
                 % (esc(ctx["module"]), esc(ctx["date"])))
    parts.append("</header>")

    parts.append("<nav>")
    for sid, title in SECTIONS:
        parts.append('<a href="#%s">%s</a>' % (sid, title))
    parts.append("</nav>")

    # 1 summary
    parts.append('<section id="summary"><h2>评审结论</h2>')
    parts.append('<p>结论：<span class="badge %s">%s</span> ｜ 总分：<b>%s</b> / 100</p>'
                 % (cls, verdict, total))
    parts.append('<div class="kpi">')
    for sev in SEVERITIES:
        parts.append('<div><b>%d</b>%s</div>' % (counts.get(sev, 0), sev))
    parts.append("</div>")
    parts.append('<div class="note">%s</div>' % esc(ctx["conclusion_text"]))
    parts.append("</section>")

    # 1.5 前后对比
    comp = ctx.get("comparison") or {"has_prev": False}
    parts.append('<section id="diff"><h2>与上次评审对比</h2>')
    if not comp.get("has_prev"):
        parts.append('<div class="note">未找到上次评审报告，本次为首次评审。'
                     '若本次结论为「退回修改」，会自动保存需求原文快照；整改后重新评审时，'
                     '这里会自动显示前后结论、分数、问题清单差异和 md 逐行修改对比。</div>')
    else:
        prev = comp["prev"]
        parts.append("<p>已检测到上次评审报告，以下为本次评审与上次评审的前后对比。</p>")
        parts.append("<table><tr><th style=\"width:22%\">指标</th><th>上次评审</th><th>本次评审</th><th>变化</th></tr>")
        verdict_changed = "不变" if prev.get("verdict") == verdict else "已变化"
        parts.append("<tr><td>结论</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                     % (esc(prev.get("verdict", "")), esc(verdict), verdict_changed))
        delta = comp["score_delta"]
        delta_text = ("+%s" % delta) if delta > 0 else str(delta)
        parts.append("<tr><td>总分</td><td>%s</td><td>%s</td><td>%s</td></tr>"
                     % (prev.get("total", 0), total, delta_text))
        parts.append("<tr><td>问题总数</td><td>%d</td><td>%d</td><td>%+d</td></tr>"
                     % (comp["prev_count"], comp["cur_count"], comp["cur_count"] - comp["prev_count"]))
        for sev in SEVERITIES:
            old_c = prev.get("counts", {}).get(sev, 0)
            new_c = counts.get(sev, 0)
            parts.append("<tr><td>%s</td><td>%d</td><td>%d</td><td>%+d</td></tr>"
                         % (sev, old_c, new_c, new_c - old_c))
        parts.append("</table>")

        parts.append("<h3>已解决问题（上次有、本次无，共 %d 条）</h3>" % len(comp["resolved"]))
        if comp["resolved"]:
            parts.append("<table><tr><th style=\"width:24%\">规则编号</th><th>上次问题与影响</th></tr>")
            for item in comp["resolved"]:
                parts.append("<tr><td>%s</td><td>%s</td></tr>"
                             % (esc(item["rule"]), esc(item["message"])))
            parts.append("</table>")
        else:
            parts.append("<div class=\"note\">没有已解决的问题。</div>")

        parts.append("<h3>新增问题（上次无、本次有，共 %d 条）</h3>" % len(comp["added"]))
        if comp["added"]:
            parts.append("<table><tr><th style=\"width:24%\">规则编号</th><th style=\"width:10%\">级别</th>"
                         "<th>问题与影响</th><th>整改建议</th></tr>")
            for it in comp["added"]:
                parts.append("<tr><td>%s</td><td><span class=\"sev sev-%s\">%s</span></td><td>%s</td><td>%s</td></tr>"
                             % (esc(it.rule), it.severity, it.severity, esc(it.message), esc(it.suggestion)))
            parts.append("</table>")
        else:
            parts.append("<div class=\"note\">没有新增问题。</div>")

        parts.append("<h3>仍存在的问题（两次评审都有，共 %d 条）</h3>" % len(comp["remaining"]))
        if comp["remaining"]:
            parts.append("<table><tr><th style=\"width:24%\">规则编号</th><th style=\"width:10%\">级别</th>"
                         "<th>问题与影响</th><th>整改建议</th></tr>")
            for it in comp["remaining"]:
                parts.append("<tr><td>%s</td><td><span class=\"sev sev-%s\">%s</span></td><td>%s</td><td>%s</td></tr>"
                             % (esc(it.rule), it.severity, it.severity, esc(it.message), esc(it.suggestion)))
            parts.append("</table>")
        else:
            parts.append("<div class=\"note\">上次的问题已全部解决。</div>")

        parts.append("<h3>需求文档 md 修改对比</h3>")
        if comp["md_available"]:
            parts.append("<details><summary>查看需求文档 md 逐行修改明细（新增 %d 行，删除 %d 行）</summary>"
                         "<pre class=\"diff\">%s</pre></details>"
                         % (comp["md_added"], comp["md_removed"], comp["md_diff_html"]))
        else:
            parts.append("<div class=\"note\">上次评审未保存需求原文快照：仅评审结论为「退回修改」时才会保存 md 快照，"
                         "供整改后重新评审对比；上次结论不是退回修改，因此不显示 md 逐行修改对比。</div>")
    parts.append("</section>")

    # 2 scores
    parts.append('<section id="scores"><h2>六维评分</h2><table>')
    parts.append("<tr><th>维度</th><th>权重</th><th>得分</th><th>进度</th><th>主要扣分依据</th></tr>")
    for key in ("struct", "clarify", "verify", "data", "nfr", "trace"):
        s = ctx["dims"][key]
        parts.append("<tr><td>%s</td><td>%d%%</td><td>%d</td>"
                     "<td><div class=\"bar\"><span style=\"width:%d%%\"></span></div></td>"
                     "<td>%s</td></tr>"
                     % (DIM_NAME[key], int(DIM_WEIGHT[key] * 100), s, s,
                        esc(ctx["dim_reason"][key])))
    parts.append("</table>")
    parts.append('<div class="note">评分只反映可机械判定的问题；人工复核补充的语义问题计入结论与问题清单，不修改脚本分数。</div>')
    parts.append("</section>")

    # 3 stats
    parts.append('<section id="stats"><h2>问题分布</h2>')
    parts.append("<h3>按级别</h3><table><tr><th>级别</th><th>数量</th><th>占比</th></tr>")
    tot = len(ctx["findings"]) or 1
    for sev in SEVERITIES:
        c = counts.get(sev, 0)
        parts.append("<tr><td><span class=\"sev sev-%s\">%s</span></td><td>%d</td><td>%.0f%%</td></tr>"
                     % (sev, sev, c, c * 100.0 / tot))
    parts.append("</table>")
    parts.append("<h3>按类别</h3><table><tr><th>维度</th><th>数量</th></tr>")
    by_dim = {}
    for it in ctx["findings"]:
        by_dim[it.dimension] = by_dim.get(it.dimension, 0) + 1
    for key in ("struct", "clarify", "verify", "data", "nfr", "trace"):
        parts.append("<tr><td>%s</td><td>%d</td></tr>" % (DIM_NAME[key], by_dim.get(key, 0)))
    parts.append("</table></section>")

    # 4 findings
    parts.append('<section id="findings"><h2>问题清单（共 %d 条）</h2>' % len(ctx["findings"]))
    parts.append("<table><tr><th style=\"width:52px\">编号</th><th style=\"width:132px\">规则编号</th>"
                 "<th style=\"width:64px\">级别</th><th style=\"width:58px\">行号</th>"
                 "<th>原文证据</th><th>问题与影响</th><th>整改建议</th></tr>")
    for it in ctx["findings"]:
        line = ("<code>L%d</code>" % it.line) if it.line > 0 else "—"
        parts.append("<tr><td>%s</td><td>%s</td><td><span class=\"sev sev-%s\">%s</span></td>"
                     "<td>%s</td><td><blockquote>%s</blockquote></td><td>%s</td><td>%s</td></tr>"
                     % (it.fid, esc(it.rule), it.severity, it.severity, line,
                        esc(it.evidence), esc(it.message), esc(it.suggestion)))
    parts.append("</table></section>")

    # 5 highlights
    parts.append('<section id="highlights"><h2>需求质量亮点</h2><table>')
    parts.append("<tr><th>检查项</th><th>状态</th><th>说明</th></tr>")
    for name, ok, note in ctx["highlights"]:
        parts.append("<tr><td>%s</td><td class=\"%s\">%s</td><td>%s</td></tr>"
                     % (name, "ok" if ok else "fail", "已具备" if ok else "缺失", esc(note)))
    parts.append("</table></section>")

    # 6 revision
    parts.append('<section id="revision"><h2>需求说明修订结果</h2>')
    if ctx["revision_path"]:
        parts.append("<p>修订版文档：<code>%s</code></p>" % esc(os.path.basename(ctx["revision_path"])))
        parts.append("<h3>已自动补充内容</h3><ul>")
        for item in ctx["revision_added"]:
            parts.append("<li>%s</li>" % esc(item))
        parts.append("</ul>")
        parts.append("<h3>需人工确认项</h3><ul>")
        for item in ctx["revision_manual"]:
            parts.append("<li>%s</li>" % esc(item))
        parts.append("</ul>")
    elif ctx.get("revision_requested"):
        parts.append("<p>评审结论为「%s」，需求存在需整改问题，本次<strong>不生成修订版</strong>；"
                     "请先按报告修改需求并重新评审，结论达到「通过」或「有条件通过」后才会生成修订版需求说明。</p>" % esc(ctx["verdict"]))
    else:
        parts.append("<p>本次评审按 <code>--no-revise</code> 仅生成评审报告，未生成修订版需求说明；"
                     "去掉该参数重新运行即可自动生成。</p>")
    parts.append("</section>")

    # 7 selfcheck
    parts.append('<section id="selfcheck"><h2>自校验结果</h2><table>')
    parts.append("<tr><th style=\"width:80px\">编号</th><th>检查项</th><th style=\"width:80px\">结果</th><th>说明</th></tr>")
    for cid, name, ok, note in ctx["selfcheck"]:
        parts.append("<tr><td>%s</td><td>%s</td><td class=\"%s\">%s</td><td>%s</td></tr>"
                     % (cid, esc(name), "ok" if ok else "fail", "通过" if ok else "失败", esc(note)))
    parts.append("</table>")
    parts.append("<p>自校验结论：<b>%s</b></p>" % ("通过" if ctx["selfcheck_ok"] else "未通过，报告不得作为最终结论"))
    parts.append("</section>")

    # 8 basis
    parts.append('<section id="basis"><h2>评审依据</h2><ul>')
    for b in [
        "ISO/IEC/IEEE 29148:2018 系统工程—生命周期过程—需求工程（需求质量特征）",
        "INCOSE Requirements Quality 42 Rules（写作规则：无歧义、可验证、单一条目）",
        "GB/T 9385-2008 计算机软件需求规格说明规范",
        "ISO/IEC 25010 系统与软件质量模型（性能、安全、可靠、兼容、可维护）",
        "ISO/IEC/IEEE 29119 软件测试文档规范（验收标准与用例映射）",
        "本技能 references/评审规则库.md 中的中文模糊词词典与六级门禁",
    ]:
        parts.append("<li>%s</li>" % esc(b))
    parts.append("</ul></section>")
    parts.append("</div></body></html>")
    return "\n".join(parts)


# ---------------------------------------------------------------- 自校验

def selfcheck(ctx, original_text, revision_text, revision_path):
    checks = []
    findings = ctx["findings"]
    html_text = ctx["html"]

    bad = [it for it in findings
           if not it.rule or it.severity not in SEVERITIES
           or (it.line <= 0 and not it.evidence) or not it.message or not it.suggestion]
    checks.append(("SC-01", "问题要素完整", not bad,
                   "全部问题含规则/级别/证据/影响/建议" if not bad else "缺要素：%s" % "、".join(x.fid for x in bad)))

    checks.append(("SC-02", "级别合法", all(it.severity in SEVERITIES for it in findings),
                   "级别取值均在 阻断/严重/一般/建议 内"))

    sev_counts = dict((s, 0) for s in SEVERITIES)
    for it in findings:
        sev_counts[it.severity] = sev_counts.get(it.severity, 0) + 1
    consistent = all(sev_counts[s] == ctx["counts"].get(s, 0) for s in SEVERITIES)
    rows_in_html = len(re.findall(r"<tr><td>F\d+</td>", html_text))
    checks.append(("SC-03", "统计一致", consistent and rows_in_html == len(findings),
                   "统计 %d 条、清单 %d 行" % (len(findings), rows_in_html)))

    missing = [sid for sid, _ in SECTIONS if ('id="%s"' % sid) not in html_text]
    checks.append(("SC-04", "章节完整", not missing,
                   "%d 个章节齐全" % len(SECTIONS) if not missing else "缺章节：%s" % "、".join(missing)))

    o_s = html_text.count("<section")
    c_s = html_text.count("</section>")
    o_t = html_text.count("<table")
    c_t = html_text.count("</table>")
    o_d = html_text.count("<details")
    c_d = html_text.count("</details>")
    checks.append(("SC-05", "标签闭合", o_s == c_s and o_t == c_t and o_d == c_d,
                   "section %d/%d，table %d/%d，details %d/%d" % (o_s, c_s, o_t, c_t, o_d, c_d)))

    residue = [w for w in ("None", "null", "{{", "TODO", "待替换") if w in html_text]
    checks.append(("SC-06", "无占位残留", not residue,
                   "未发现未替换标记" if not residue else "发现：%s" % "、".join(residue)))

    size = len(html_text.encode("utf-8"))
    checks.append(("SC-07", "报告文件有效", size > 3000, "报告 %d 字节" % size))

    if revision_path:
        rsize = len(revision_text.encode("utf-8"))
        osize = max(len(original_text.encode("utf-8")), 1)
        checks.append(("SC-08", "修订版已生成", rsize >= osize * 0.7,
                       "修订版 %d 字节 / 原文 %d 字节" % (rsize, osize)))
        checks.append(("SC-09", "修订记录存在", "评审变更记录" in revision_text,
                       "含评审变更记录章节" if "评审变更记录" in revision_text else "缺评审变更记录"))
        rf = detect(revision_text.splitlines())
        rb = sum(1 for it in rf if it.severity == "阻断")
        rs = sum(1 for it in rf if it.severity == "严重")
        os_ = sum(1 for it in findings if it.severity == "严重")
        checks.append(("SC-10", "阻断项清零", rb == 0, "修订版重扫阻断项 %d 个" % rb))
        checks.append(("SC-11", "问题收敛", rs <= os_, "重扫严重项 %d / 原文 %d" % (rs, os_)))
        checks.append(("SC-12", "待确认标注", "[待确认]" in revision_text,
                       "自动补充项均带 [待确认]" if "[待确认]" in revision_text else "缺 [待确认] 标注"))
    else:
        for cid, name in (("SC-08", "修订版已生成"), ("SC-09", "修订记录存在"),
                          ("SC-10", "阻断项清零"), ("SC-11", "问题收敛"), ("SC-12", "待确认标注")):
            checks.append((cid, name, True, "本次未生成修订版，跳过"))
    return checks


# ---------------------------------------------------------------- 主流程

def main(argv=None):
    setup_stdout()
    ap = argparse.ArgumentParser(description="企业级需求评审规则引擎")
    ap.add_argument("doc", help="待评审需求文档 .md")
    ap.add_argument("--out-dir", dest="out_dir", default=None,
                    help="输出目录（默认：待评审文档同目录的 评审结果/）")
    ap.add_argument("--manual", default=None, help="人工复核结论 manual.json")
    ap.add_argument("--with-revision", dest="with_revision", action="store_true",
                    help="兼容旧参数；默认已在结论为「通过」或「有条件通过」时自动生成修订版")
    ap.add_argument("--with-data", dest="with_data", action="store_true",
                    help="同时输出评审数据 JSON（默认不生成）")
    ap.add_argument("--no-revise", action="store_true", help="只生成评审报告，不生成评审修订版 .md")
    ap.add_argument("--quiet", action="store_true", help="只输出结论行")
    args = ap.parse_args(argv)

    if not os.path.isfile(args.doc):
        print("找不到文档：%s" % args.doc)
        return 2

    doc_path = os.path.abspath(args.doc)
    doc_name = os.path.basename(doc_path)
    stem = os.path.splitext(doc_name)[0]
    out_dir = args.out_dir or os.path.join(os.path.dirname(doc_path), "评审结果")
    today = datetime.date.today().isoformat()

    original_text = read_text(doc_path)
    lines = original_text.splitlines()

    findings = detect(lines)
    manual_n = merge_manual(findings, args.manual)
    counts = count_by(findings, "severity")
    for sev in SEVERITIES:
        counts.setdefault(sev, 0)
    dims, total = score_of(findings)
    verdict = verdict_of(counts, total)

    module = detect_module(lines, doc_name)
    report_name = "%s-评审报告.html" % stem
    report_path = os.path.join(out_dir, report_name)
    baseline_dir = os.path.join(out_dir, ".review_baseline")
    baseline_md_path = os.path.join(baseline_dir, stem + ".md")
    prev_report = parse_previous_report(report_path)
    old_md = read_text(baseline_md_path) if os.path.isfile(baseline_md_path) else None
    data_path = os.path.join(out_dir, "%s-评审数据.json" % stem) if args.with_data else None
    # 评审结论为「通过」或「有条件通过」时自动生成修订版；「退回修改」的需求须先整改并重新评审
    revision_path = (os.path.join(out_dir, "%s-评审修订版.md" % stem)
                     if not args.no_revise and verdict in ("通过", "有条件通过") else None)

    revision_text = ""
    if revision_path:
        revision_text = build_revision(doc_path, doc_name, lines, findings, counts, total, verdict, report_name)
        write_text(revision_path, revision_text)

    conclusion = ("存在阻断项，需求不能作为测试设计基线，必须重建文档结构后重评。"
                  if counts["阻断"] else
                  "无阻断项，但仍有 %d 个严重问题需整改。" % counts["严重"]
                  if counts["严重"] else "未发现阻断与严重问题，可用于测试设计。")
    conclusion_text = "%s 共 %d 条问题（阻断 %d、严重 %d、一般 %d、建议 %d）。%s" % (
        doc_name, len(findings), counts["阻断"], counts["严重"], counts["一般"], counts["建议"], conclusion)

    dim_reason = {}
    for key in DIM_WEIGHT:
        rs = [it.rule for it in findings if it.dimension == key]
        uniq = []
        for r in rs:
            if r not in uniq:
                uniq.append(r)
        dim_reason[key] = "、".join(uniq[:5]) if uniq else "无扣分项"

    highlights = []
    for name, rules in (("模块范围与边界", ("RQ-STRUCT-01",)),
                        ("需求可追溯", ("RQ-TRACE-01",)),
                        ("异常与边界覆盖", ("RQ-STRUCT-05", "RQ-FUNC-01")),
                        ("字段与校验", ("RQ-STRUCT-04", "RQ-DATA-01", "RQ-DATA-02")),
                        ("非功能需求", ("RQ-STRUCT-08", "RQ-NFR-01", "RQ-UNV-01")),
                        ("验收标准", ("RQ-STRUCT-09",))):
        hit = [it for it in findings if it.rule in rules]
        highlights.append((name, not hit, "对应规则 %s" % "、".join(rules)))

    revision_added = [
        "模块范围与边界、依赖说明",
        "功能点清单（F-RV-xx）与业务规则编号（R-RV-xx）",
        "字段与校验补充表、异常与边界补充表",
        "权限与数据范围矩阵、非功能需求补充表、验收标准补充表",
        "待确认事项清单与评审变更记录",
    ]
    revision_manual = ["产品确认唯一性判重范围与停用生效时点",
                       "开发确认依赖不可用时的提示与降级行为",
                       "测试确认待确认项中标注为阻断用例设计的条目"]

    ctx = {
        "doc_name": doc_name, "module": module, "date": today,
        "findings": findings, "counts": counts, "dims": dims, "total": total,
        "verdict": verdict, "conclusion_text": conclusion_text,
        "dim_reason": dim_reason, "highlights": highlights,
        "revision_path": revision_path, "revision_requested": not args.no_revise,
        "revision_added": revision_added if revision_path else [],
        "revision_manual": revision_manual if revision_path else [],
        "selfcheck": [], "selfcheck_ok": True, "html": "",
        "comparison": build_comparison(prev_report, findings, counts, total, verdict,
                                       old_md, original_text),
    }

    html_text = render_html(ctx)
    ctx["html"] = html_text
    checks = selfcheck(ctx, original_text, revision_text, revision_path)
    ctx["selfcheck"] = checks
    ctx["selfcheck_ok"] = all(ok for _, _, ok, _ in checks)
    html_text = render_html(ctx)
    write_text(report_path, html_text)
    # 只有评审失败（退回修改）时才保存原文快照，供整改后重新评审做 md 修改对比
    if verdict == "退回修改":
        write_text(baseline_md_path, original_text)
    elif os.path.isfile(baseline_md_path):
        os.remove(baseline_md_path)

    def rel(p):
        if not p:
            return None
        try:
            return os.path.relpath(p, out_dir).replace("\\", "/")
        except ValueError:
            # 输出目录与文档不在同一盘符时退化为绝对路径
            return p.replace("\\", "/")

    if data_path:
        data = {
            "meta": {
                "doc": doc_name, "doc_path": rel(doc_path), "module": module, "date": today,
                "verdict": verdict, "total": total, "counts": counts,
                "dimensions": dict((DIM_NAME[k], dims[k]) for k in dims),
                "manual_injected": manual_n,
            },
            "findings": [it.as_dict() for it in findings],
            "selfcheck": [{"id": c[0], "name": c[1], "ok": c[2], "note": c[3]} for c in checks],
            "artifacts": {"report": rel(report_path), "revision": rel(revision_path), "data": rel(data_path)},
        }
        write_text(data_path, json.dumps(data, ensure_ascii=False, indent=2))

    if not args.quiet:
        print("=" * 68)
        print("需求评审：%s" % doc_name)
        print("结论：%s   总分：%s   阻断 %d / 严重 %d / 一般 %d / 建议 %d"
              % (verdict, total, counts["阻断"], counts["严重"], counts["一般"], counts["建议"]))
        print("报告：%s" % report_path)
        if prev_report:
            print("前后对比：报告已加入与上次评审的对比（结论 %s → %s，总分 %s → %s，问题 %d → %d 条）"
                  % (prev_report.get("verdict", ""), verdict, prev_report.get("total", 0), total,
                     len(prev_report.get("findings", [])), len(findings)))
        if revision_path:
            print("修订版：%s" % revision_path)
        elif not args.no_revise:
            print("修订版：未生成（评审结论为「%s」，请先整改需求并重新评审至「通过」或「有条件通过」）" % verdict)
        if data_path:
            print("数据：%s" % data_path)
        print("-" * 68)
        for cid, name, ok, note in checks:
            print("%s %s %s  %s" % (cid, "通过" if ok else "失败", name, note))
        print("自校验：%s" % ("通过" if ctx["selfcheck_ok"] else "未通过"))
    else:
        print("%s | %s | 总分 %s | 阻断 %d 严重 %d 一般 %d 建议 %d"
              % (doc_name, verdict, total, counts["阻断"], counts["严重"], counts["一般"], counts["建议"]))

    if not ctx["selfcheck_ok"]:
        return 3
    if counts["阻断"] > 0 or verdict == "退回修改":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
