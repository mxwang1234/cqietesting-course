#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""性能测试用例一条命令：用例 md 评估 + 合格导出插件 case。

命令方式与 skills/testcase-generation/scripts/generate_testcases.py 完全一致：
    python skills\\performance-test\\scripts\\generate_perf_testcases.py "<性能测试用例.md>"

两种输入自动识别：
  1) 课堂模板性能测试用例 md（表头 5 列 + 明细 6 列）-> 直接六维评估，
     合格才导出 .testcases.json/.testcases.md（case），不合格只出评价报告；不改写 md。
  2) 需求评审修订版 md -> 先生成性能测试用例 md，再走同样的评估与导出。
评分与报告规则内置于本脚本，无独立评价命令。
"""

import argparse
import datetime
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", "testcase-generation", "scripts"))
import generate_testcases as core  # 复用 collect / detect_module / parse_tables

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def parse_nfr(nfrs):
    """从非功能需求表提取并发数、P95 阈值与时长；缺省给出课堂基准值。"""
    concurrency, p95_ms, duration, note = 20, 1000, "5 分钟", ""
    for item in nfrs:
        text = " ".join(item.values())
        m = re.search(r"(\d+)\s*并发", text)
        if m:
            concurrency = int(m.group(1))
        m = re.search(r"[≤<=]+\s*(\d+(?:\.\d+)?)\s*(秒|s|ms)", text, re.I)
        if m:
            v, unit = float(m.group(1)), m.group(2).lower()
            p95_ms = int(v * 1000) if unit in ("秒", "s") else int(v)
        m = re.search(r"(\d+\s*(?:分钟|秒|小时))", text)
        if m:
            duration = m.group(1)
        if re.search(r"性能|响应时间|并发|吞吐", text):
            note = re.sub(r"\[待确认\]", "", text).strip()
            break
    return concurrency, p95_ms, duration, note


def detect_api_hint(doc_text, func_name, func_id):
    """仅从原文已有路径中取参考；不编造接口地址。"""
    for line in doc_text.splitlines():
        if func_name and func_name in line:
            m = re.search(r"(?:GET|POST|PUT|DELETE)\s+(/[A-Za-z0-9_/\-{}]+)", line)
            if m:
                return m.group(1)
    return "待按接口文档定位（%s）" % func_id


def build_cases(doc_text):
    lines = doc_text.splitlines()
    data = core.collect(doc_text)
    module = core.detect_module(lines, "")
    concurrency, p95_ms, duration, nfr_note = parse_nfr(data["nfrs"])
    funcs = data["funcs"]

    if not funcs:
        raise ValueError("未找到「功能点清单」表，请先对需求文档执行 requirement_review.py 生成评审修订版")

    cases = []
    has_permission = any("权限" in " ".join(t["header"]) for t in core.parse_tables(lines))

    for fc in funcs:
        fid, name, fdesc = fc["id"], fc["name"], fc["desc"]
        api = detect_api_hint(doc_text, name, fid)
        is_query = bool(re.search(r"列表|查询|筛选|分页|获取|详情|查看", name + " " + fdesc))
        method = "GET" if is_query else "POST"
        pre_base = "后端服务已启动；%s 模块可访问；账号与鉴权 token 已准备；接口地址以实际接口文档为准" % module
        auth = "Content-Type: application/json；Authorization: <token>（免登录接口忽略）"

        # 1 基准性能（正常场景 + 响应结构）
        cases.append({
            "group": name, "scene": "基准性能", "func": fid, "api": api, "method": method,
            "pre": pre_base + "；1 个并发用户",
            "desc": "正常场景：1 并发用户连续执行 10 次「%s」，核对业务规则与响应结构，记录单次响应时间基线" % name,
            "headers": auth, "params": "按接口文档填写合法请求参数", "status": "200",
            "expected": "响应结构含 success/code/message/data；业务 code=SUCCESS，关键 data 字段与需求及业务规则一致；平均响应时间 ≤ %dms，错误率 0，无 5xx" % p95_ms,
        })

        # 2 负载性能（采用 NFR 指标）
        cases.append({
            "group": name, "scene": "负载性能", "func": fid, "api": api, "method": method,
            "pre": pre_base + "；%d 个并发用户；测试数据按需求规模准备" % concurrency,
            "desc": "%d 并发用户持续压测「%s」%s%s" % (
                concurrency, name, duration,
                ("；指标依据：" + nfr_note) if nfr_note else ""),
            "headers": auth, "params": "按接口文档填写合法请求参数，覆盖不同筛选/分页条件", "status": "200",
            "expected": "业务 code=SUCCESS，关键 data 字段完整；P95 ≤ %dms，错误率 0，TPS ≥ %d，无 5xx；无连接超时或线程池耗尽" % (p95_ms, max(1, concurrency // 5)),
        })

        # 3 稳定性
        half = max(1, concurrency // 2)
        cases.append({
            "group": name, "scene": "稳定性", "func": fid, "api": api, "method": method,
            "pre": pre_base + "；%d 个并发用户；持续运行 30 分钟" % half,
            "desc": "%d 并发用户持续运行「%s」30 分钟，观察内存、连接池与错误率" % (half, name),
            "headers": auth, "params": "按接口文档填写合法请求参数并循环变更条件", "status": "200",
            "expected": "业务 code=SUCCESS；P95 ≤ %dms，错误率 0，无 5xx；内存与连接数无持续上涨，无 OOM" % p95_ms,
        })

        # 4 异常与边界并发
        peak = min(concurrency, 20)
        cases.append({
            "group": name, "scene": "异常并发", "func": fid, "api": api, "method": method,
            "pre": pre_base + "；%d 个并发用户；准备非法与边界参数" % peak,
            "desc": "参数校验与边界值：%d 并发用户混合发送必填缺失、格式非法、超长边界参数执行「%s」%s" % (peak, name, duration),
            "headers": auth, "params": "依次使用：必填字段为空、非法格式、超过字段长度上限 1 字符", "status": "200 或 400",
            "expected": "非法请求被业务规则与字段校验拒绝并返回明确 code/message，关键 data 字段不返回异常数据；错误率 0（不含预期校验失败），无 5xx，服务不崩溃",
        })

        # 5 鉴权与权限并发
        if has_permission:
            cases.append({
                "group": name, "scene": "鉴权并发", "func": fid, "api": api, "method": method,
                "pre": pre_base + "；%d 个并发用户；准备无 token、无效 token 与低权限账号" % peak,
                "desc": "%d 并发用户混合发送无 token、无效 token、越权账号请求「%s」%s" % (peak, name, duration),
                "headers": "Content-Type: application/json；不传 Authorization / 传无效 token / 传越权账号 token",
                "params": "按接口文档填写合法请求参数", "status": "200 或 403",
                "expected": "未鉴权与越权请求 100% 被拒绝并给出 LOGIN_ERROR/403；错误率 0（不含预期拒绝），无 5xx 与数据越权",
            })

    return cases, module, (concurrency, p95_ms, duration)


def render_md(cases, module, doc_name, prefix):
    lines = [
        "# %s-性能测试用例" % doc_name,
        "",
        "> 依据《%s》生成；模板与接口文档定位见《造口访问系统-接口文档与接口用例设计指导.html》。" % doc_name,
        "> 「接口地址」「请求头部」「请求参数」须对照实际接口文档逐项补全并实测校正；「实际结果」执行后填写。",
        "",
        "---",
        "",
    ]
    for i, c in enumerate(cases, 1):
        cid = "TC-%s-%03d" % (prefix, i)
        c["id"] = cid
        lines += [
            "## %s %s-%s" % (cid, c["group"], c["scene"]),
            "",
            "| 用例名称（模块/场景） | 用例名称（编号） | 接口地址 | 请求方式 | 前置条件 |",
            "| --- | --- | --- | --- | --- |",
            "| %s / %s | %s | %s | %s | %s |" % (
                c["group"], c["scene"], cid, c["api"], c["method"], c["pre"]),
            "",
            "| 描述 | 请求头部 | 请求参数 | 状态码 | 预期返回结果 | 实际结果 |",
            "| --- | --- | --- | --- | --- | --- |",
            "| %s | %s | %s | %s | %s |  |" % (
                c["desc"], c["headers"], c["params"], c["status"], c["expected"]),
            "",
        ]
    return "\n".join(lines)


# ---- 六维评价（评分与报告规则内置于本脚本，无独立评价命令） ----
HEAD_REQUIRED = ("用例名称（模块/场景）", "用例名称（编号）", "接口地址", "请求方式", "前置条件")
DETAIL_REQUIRED = ("描述", "请求头部", "请求参数", "状态码", "预期返回结果", "实际结果")
HTTP_METHODS = ("GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS")
VAGUE_WORDS = ("成功", "正常", "快", "通过", "没问题", "良好")
COVER_KINDS = (
    ("正常", ("正常调用", "正常", "正常场景")),
    ("鉴权", ("鉴权", "token", "未携带", "失效", "权限")),
    ("参数校验", ("必填", "缺失", "参数为空", "参数校验")),
    ("业务规则", ("业务规则", "密码错误", "未注册", "重复", "状态")),
    ("边界", ("边界", "非法", "超长", "负数", "0")),
    ("响应结构", ("响应结构", "结构校验", "返回结构", "列表结构", "关键字段", "关键数据")),
    ("性能场景", ("性能", "并发", "压测", "P95", "TPS")),
)


def ev_clean(text):
    if not text:
        return ""
    s = text.replace("<br/>", "<br>").replace("<br />", "<br>").replace("<BR>", "<br>")
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = s.replace("&lt;", "<").replace("&gt;", ">")
    return s.strip()


def ev_split_cells(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [ev_clean(c) for c in s.split("|")]


def ev_is_separator(line):
    return bool(re.match(r"^\s*\|[\s:\-|]+\|\s*$", line))


def ev_parse_tables(block):
    tables, header, rows = [], None, []
    for line in block.splitlines():
        s = line.strip()
        if s.startswith("|") and s.endswith("|"):
            if ev_is_separator(s):
                continue
            cells = ev_split_cells(s)
            if header is None:
                header, rows = cells, []
            else:
                rows.append(cells)
        else:
            if header is not None:
                tables.append((header, rows))
                header, rows = None, []
    if header is not None:
        tables.append((header, rows))
    return tables


def ev_parse_cases(text):
    cases, bad_format = [], []
    for chunk in re.split(r"(?m)^##\s+", text)[1:]:
        first_line, _, body = chunk.partition("\n")
        first_line = ev_clean(first_line)
        m = re.match(r"^(TC-[A-Za-z0-9]+-\d{3})\b", first_line)
        if not m:
            continue
        cid = m.group(1)
        tables = ev_parse_tables(body)
        head = next(({h[i]: r[0][i] for i in range(min(len(h), len(r[0])))}
                     for h, r in tables if all(k in h for k in HEAD_REQUIRED) and r), {})
        detail = next(({h[i]: r[0][i] for i in range(min(len(h), len(r[0])))}
                       for h, r in tables if all(k in h for k in DETAIL_REQUIRED) and r), {})
        if not head or not detail:
            bad_format.append(cid)
            continue
        cases.append({
            "id": ev_clean(head.get("用例名称（编号）") or cid),
            "title": re.sub(r"^(TC-[A-Za-z0-9]+-\d{3})\s*", "", first_line).strip(),
            "scene": ev_clean(head.get("用例名称（模块/场景）", "")),
            "apiPath": ev_clean(head.get("接口地址", "")),
            "httpMethod": ev_clean(head.get("请求方式", "")).upper(),
            "precondition": ev_clean(head.get("前置条件", "")),
            "desc": ev_clean(detail.get("描述", "")),
            "headers": ev_clean(detail.get("请求头部", "")),
            "params": ev_clean(detail.get("请求参数", "")),
            "statusCode": ev_clean(detail.get("状态码", "")),
            "expectedBody": ev_clean(detail.get("预期返回结果", "")),
            "actual": ev_clean(detail.get("实际结果", "")),
        })
    return cases, bad_format


def ev_find_coverage(cases):
    found = []
    all_text = " ".join((c["title"] + " " + c["desc"] + " " + c["expectedBody"]) for c in cases)
    for name, keys in COVER_KINDS:
        if any(k.lower() in all_text.lower() for k in keys):
            found.append(name)
    return found


def ev_score_case(c, coverage):
    s1, s2, s3, s5, s6 = 15, 20, 20, 15, 10
    issues, suggestions, veto = [], [], []
    is_perf = ("性能" in (c["title"] + " " + c["desc"])
               or "P95" in c["expectedBody"] or "TPS" in c["expectedBody"])

    # S1 模板格式规范（15）：表头与明细表齐全得 15 分；实际结果提前照抄预期 -5
    if c["actual"] and c["expectedBody"] and c["actual"].replace(" ", "") == c["expectedBody"].replace(" ", ""):
        s1 -= 5
        issues.append("「实际结果」与「预期返回结果」完全相同，疑似提前照抄")
        suggestions.append("实际结果留空，执行后按真实响应填写")

    # S2 前置条件与请求可执行（20）
    pre = c["precondition"] + " " + c["headers"] + " " + c["desc"]
    if is_perf and not re.search(r"\d+\s*(?:并发|用户|线程|VU)", c["desc"] + " " + c["precondition"] + " " + c["expectedBody"]):
        s2 -= 5
        issues.append("未写明并发数")
        suggestions.append("在「描述」或「前置条件」写明并发用户数，如 20 并发")
    if not any(k in pre.lower() for k in ("token", "账号", "登录", "无需登录", "免登录", "15088889999")):
        s2 -= 5
        issues.append("账号/token 来源不明")
        suggestions.append("写明是否需要 token 及获取方式（如先调 /baseUserInfo/login）")
    if not c["apiPath"].startswith("/") or c["httpMethod"] not in HTTP_METHODS:
        s2 -= 5
        issues.append("接口地址或请求方式缺失/不合法")
        suggestions.append("接口地址按 Swagger 路径原样填写，请求方式写 GET/POST 等大写")
    if not c["headers"] and not c["params"]:
        s2 -= 5
        issues.append("请求头部与请求参数均为空")
        suggestions.append("补全 Content-Type、Authorization 及请求参数（无参数写「无」）")

    # S3 预期结果可判定（20）
    exp = c["expectedBody"]
    if not c["statusCode"] or not re.search(r"\b[1-5]\d{2}\b", c["statusCode"]):
        s3 -= 5
        issues.append("未写明预期 HTTP 状态码")
        suggestions.append("写明预期状态码，如 200 / 400 / 404")
    if not re.search(r"\b(code|message)\b", exp, re.I):
        s3 -= 7
        issues.append("预期未写业务 code / message")
        suggestions.append("写清 code 与 message 断言，如 code=BUSINESS_ERROR、message=密码不能为空")
    if not re.search(r"\b(data|token|userId|id|name|列表|数组)\b", exp, re.I):
        s3 -= 4
        issues.append("预期未写关键 data 字段")
        suggestions.append("写明 data 中的关键字段或结构")
    if is_perf and not re.search(r"P95|错误率|TPS|响应时间|并发", exp, re.I):
        s3 -= 4
        issues.append("预期未含性能判定指标")
        suggestions.append("性能场景补充 P95、错误率、TPS 阈值")
    vague = [w for w in VAGUE_WORDS if w in exp]
    if vague and not re.search(r"code=|message=|P95|≤|≥|\d+\s*ms", exp):
        s3 -= 5
        issues.append("预期含不可判定措辞：%s" % "、".join(vague))
        suggestions.append("把「成功/正常/快」改为可判定的状态码、业务码与数值阈值")

    # S4 覆盖完整度（20）：按整份用例集覆盖的类别数计分，逐条显示同一文档分
    s4 = int(round(20.0 * len(coverage) / len(COVER_KINDS)))
    if s4 < 20:
        missing = [k for k, _ in COVER_KINDS if k not in coverage]
        issues.append("整份用例集未覆盖：%s" % "、".join(missing))
        suggestions.append("补充缺失场景的用例（正常、鉴权、参数校验、业务规则、边界、响应结构、性能场景）")

    # S5 性能要素完整度（15）：非性能场景不扣分
    if is_perf:
        perf_text = c["desc"] + " " + c["precondition"] + " " + c["expectedBody"]
        if not re.search(r"\d+\s*(?:并发|用户|线程|VU)", perf_text):
            s5 -= 4
            issues.append("性能要素缺并发数")
        if not re.search(r"\d+\s*(?:秒|分钟|分|小时|次|轮)", perf_text):
            s5 -= 4
            issues.append("性能要素缺持续时间/迭代次数")
        if not all(k in perf_text for k in ("P95", "错误率", "TPS")):
            s5 -= 4
            issues.append("性能要素缺 P95 / 错误率 / TPS 中某项")
        if not re.search(r"≤|≥|<|>|不超过|不低于", perf_text):
            s5 -= 3
            issues.append("性能要素缺通过标准（阈值符号与数值）")
        if s5 < 15:
            suggestions.append("性能场景写全：并发数、持续时间、P95/错误率/TPS 与通过标准")

    # S6 接口文档一致性（10）：机械可检部分；与 Swagger 逐字一致需人工复核
    if "<" in c["apiPath"] or ">" in c["apiPath"] or "示例" in c["apiPath"]:
        s6 -= 3
        issues.append("接口地址疑似占位符，与 Swagger 不一致")
        suggestions.append("按 Swagger 中的真实路径填写，不要写占位符")
    if "Bearer" in c["headers"]:
        s6 -= 3
        issues.append("鉴权头多写了 Bearer")
        suggestions.append("造口系统 Authorization 直接放 token，不加 Bearer")
    if not ("/" in c["scene"] or c["scene"]):
        s6 -= 2
        issues.append("未填写模块/场景")
    if not c["params"]:
        s6 -= 2

    # 一票否决
    if "Bearer" in c["headers"]:
        veto.append("鉴权头写错（造口系统 Authorization 直接放 token，不加 Bearer）")
    if not exp or (vague and not re.search(r"code=|message=|P95|≤|≥|\d+\s*ms", exp)):
        veto.append("预期结果无法判定（只写成功/正常/快等）")
    if re.search(r"200", c["statusCode"]) and not re.search(r"code|message", exp, re.I) and "无需登录" not in c["precondition"]:
        veto.append("把 HTTP 200 等同于业务成功，未区分业务 code/message")
    if any(k in c["apiPath"] for k in ("<", ">", "示例", "todo", "TODO")):
        veto.append("疑似编造接口文档中不存在的路径或参数（需人工确认）")

    total = s1 + s2 + s3 + s4 + s5 + s6
    return {
        "id": c["id"], "title": c["title"], "module": c["scene"].split("/")[0].strip() if "/" in c["scene"] else c["scene"],
        "S1": s1, "S2": s2, "S3": s3, "S4": s4, "S5": s5, "S6": s6,
        "total": total, "veto": veto, "issues": issues, "suggestions": suggestions,
    }


def ev_escape(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def ev_write_html(path, result):
    rows = []
    for r in result["cases"]:
        veto_text = "；".join(r["veto"]) if r["veto"] else "无"
        issue_text = "；".join(r["issues"]) if r["issues"] else "无"
        sug_text = "；".join(r["suggestions"]) if r["suggestions"] else "无"
        rows.append(
            "<tr><td>%s</td><td>%s</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td><td>%d</td>"
            "<td><b>%d</b></td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                ev_escape(r["id"]), ev_escape(r["title"]), r["S1"], r["S2"], r["S3"], r["S4"], r["S5"], r["S6"],
                r["total"], ev_escape(veto_text), ev_escape(issue_text), ev_escape(sug_text)))
    dims = result["dimensionAvg"]
    dim_rows = "".join(
        "<tr><td>%s</td><td>%d</td><td>%.1f</td></tr>" % (ev_escape(k), v[0], v[1])
        for k, v in dims.items())
    doc = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s · 用例评价报告</title><style>
:root{--fg:#1f2328;--muted:#59636e;--line:#d8dee4;--bg:#fff;--card:#f6f8fa;--blue:#0969da;--green:#1a7f37;--red:#cf222e;--amber:#9a6700}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font-family:"Microsoft YaHei","Segoe UI",Arial,sans-serif;font-size:15px;line-height:1.7}
.wrap{max-width:1280px;margin:0 auto;padding:30px 24px 80px}h1{font-size:28px;margin:0 0 6px}h2{font-size:20px;margin:34px 0 10px;padding-left:10px;border-left:5px solid var(--blue)}
.cards{display:flex;gap:14px;flex-wrap:wrap;margin:18px 0}.card{flex:1;min-width:150px;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px 16px}
.card .k{color:var(--muted);font-size:13px}.card .v{font-size:26px;font-weight:700}
.badge{display:inline-block;padding:3px 12px;border-radius:14px;color:#fff;font-weight:700}.ok{background:var(--green)}.warn{background:var(--amber)}.bad{background:var(--red)}
table{width:100%%;border-collapse:collapse;margin:12px 0;font-size:13px;table-layout:fixed;word-break:break-word}
th,td{border:1px solid var(--line);padding:7px 9px;vertical-align:top;text-align:left}th{background:var(--card)}
.note{background:#fff9e6;border:1px solid #f0d98c;border-radius:8px;padding:10px 14px;margin:14px 0}
</style></head><body><div class="wrap">
<h1>%s · 性能/接口用例评价报告</h1>
<p class="muted">评价依据：课堂用例评价 Skill（S1~S6，满分 100 + 4 条一票否决） ｜ 来源文档：<code>%s</code> ｜ 生成日期：%s</p>
<div class="cards">
<div class="card"><div class="k">用例总数</div><div class="v">%d</div></div>
<div class="card"><div class="k">平均分</div><div class="v">%.1f</div></div>
<div class="card"><div class="k">一票否决</div><div class="v">%d</div></div>
<div class="card"><div class="k">评价结论</div><div class="v"><span class="badge %s">%s</span></div></div>
</div>
<div class="note">%s</div>
<h2>一、六维平均分</h2>
<table style="width:520px"><tr><th style="width:45%%">维度</th><th style="width:25%%">满分</th><th>平均分</th></tr>%s</table>
<h2>二、覆盖情况</h2>
<p>已覆盖：%s</p><p>未覆盖：%s</p>
<h2>三、逐条评价明细</h2>
<table><tr><th style="width:9%%">编号</th><th style="width:14%%">标题</th><th style="width:4%%">S1</th><th style="width:4%%">S2</th><th style="width:4%%">S3</th><th style="width:4%%">S4</th><th style="width:4%%">S5</th><th style="width:4%%">S6</th><th style="width:5%%">总分</th><th style="width:12%%">否决项</th><th style="width:15%%">具体问题</th><th>修订建议</th></tr>%s</table>
<div class="note"><b>人工复核提示：</b>S6 的「与 Swagger 文档逐字一致」（路径、参数名、鉴权头）需对照 Swagger 可视化页面人工确认；机器只校验路径格式与 Bearer 误用等明显问题。</div>
</div></body></html>""" % (
        ev_escape(result["source"]), ev_escape(result["source"]), ev_escape(result["source"]), ev_escape(result["generatedAt"]),
        result["count"], result["average"], result["vetoCount"], result["badgeClass"], ev_escape(result["conclusion"]),
        ev_escape(result["exportNote"]),
        dim_rows, ev_escape("、".join(result["coverage"]) or "无"),
        ev_escape("、".join(result["missingCoverage"]) or "无"), "".join(rows))
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)


def ev_evaluate_md(md_path, note=None):
    """纯评分：只内存计算，不写任何文件；返回评分结果 dict（供生成命令复用）。"""
    with open(md_path, "r", encoding="utf-8-sig") as f:
        text = f.read()
    cases, bad_format = ev_parse_cases(text)
    coverage = ev_find_coverage(cases)
    scored = [ev_score_case(c, coverage) for c in cases]
    for cid in bad_format:
        scored.append({
            "id": cid, "title": "（表格格式不合格，未解析）", "module": "",
            "S1": 0, "S2": 0, "S3": 0, "S4": 0, "S5": 0, "S6": 0, "total": 0,
            "veto": ["模板两张表缺失或列名不正确"], "issues": ["表头五项或明细六列不全"],
            "suggestions": ["按课堂模板补齐两张表及全部列名"],
        })
    count = len(scored)
    average = round(sum(r["total"] for r in scored) / float(count), 1) if count else 0.0
    veto_count = sum(1 for r in scored if r["veto"])
    dims = {}
    for k in ("S1", "S2", "S3", "S4", "S5", "S6"):
        full = {"S1": 15, "S2": 20, "S3": 20, "S4": 20, "S5": 15, "S6": 10}[k]
        dims[k] = (full, round(sum(r[k] for r in scored) / float(count), 1) if count else 0.0)
    if veto_count:
        conclusion, badge_class = "退回重写（命中一票否决）", "bad"
    elif average >= 90:
        conclusion, badge_class = "优秀（可直接进入终稿）", "ok"
    elif average >= 75:
        conclusion, badge_class = "合格（小修后进入终稿）", "warn"
    else:
        conclusion, badge_class = "退回重写（低于 75 分）", "bad"
    return {
        "source": os.path.basename(md_path), "generatedAt": datetime.date.today().isoformat(),
        "count": count, "average": average, "vetoCount": veto_count,
        "conclusion": conclusion, "badgeClass": badge_class, "dimensionAvg": dims,
        "coverage": coverage,
        "missingCoverage": [k for k, _ in COVER_KINDS if k not in coverage],
        "passed": veto_count == 0 and average >= 75 and not bad_format,
        "parsedCases": cases, "badFormat": bad_format,
        "exportNote": note or ("本命令仅生成评价报告，不生成任何 json 或插件用例文件；请按报告修订 md 后重评。插件可加载的 .testcases.json 仅在评估合格时由本生成命令产出。"),
        "cases": scored,
    }


def split_items(text, seps=("；", ";", "<br>", "\n")):
    parts = [text or ""]
    for sep in seps:
        out = []
        for p in parts:
            out.extend(p.split(sep))
        parts = out
    return [x.strip() for x in parts if x.strip()]


def guess_type(title, desc):
    t = title + " " + desc
    if any(k in t for k in ("鉴权", "权限", "无 token", "无效 token")):
        return "权限"
    if any(k in t for k in ("异常", "边界", "非法", "参数校验")):
        return "异常"
    if any(k in t for k in ("性能", "并发", "压测", "稳定性")):
        return "性能"
    return "功能"


def extract_perf(text):
    out = {}
    m = re.search(r"(\d+)\s*并发", text)
    if m:
        out["concurrency"] = m.group(1)
    m = re.search(r"(\d+\s*(?:秒|分钟|分|小时))", text)
    if m:
        out["duration"] = m.group(1)
    m = re.search(r"P95\s*[≥>=≤<=]+\s*([0-9.]+\s*ms)", text, re.I)
    if m:
        out["p95Threshold"] = "≤ " + m.group(1)
    m = re.search(r"错误率\s*[≥>=≤<=]*\s*([0-9.]+%?)", text)
    if m:
        out["errorRateThreshold"] = m.group(1)
    m = re.search(r"TPS\s*[≥>=]+\s*([0-9.]+)", text, re.I)
    if m:
        out["tpsThreshold"] = "≥ %s TPS" % m.group(1)
    return out


def build_case_json(parsed, module, source):
    """把课堂模板用例映射为插件 V1 兼容字段 + 可选接口/性能扩展。"""
    cases = []
    for c in parsed:
        ctype = guess_type(c["title"], c["desc"])
        priority = {"权限": "P1", "异常": "P1", "性能": "P2", "功能": "P0"}.get(ctype, "P2")
        item = {
            "id": c["id"], "title": c["title"], "module": module or c["scene"].split("/")[0].strip(),
            "priority": priority, "type": ctype,
            "precondition": split_items(c["precondition"]) or ["系统已启动，接口文档可用"],
            "steps": ["请求：%s %s" % (c["httpMethod"], c["apiPath"]),
                      "请求头部：%s" % (c["headers"] or "无"),
                      "请求参数：%s" % (c["params"] or "无")],
            "expected": split_items(c["expectedBody"]) or ["按需求验收标准判定"],
            "trace": "需求功能点", "status": "未执行", "actual": "",
            "executor": "", "executedAt": "", "bugId": "",
            "apiPath": c["apiPath"], "httpMethod": c["httpMethod"],
            "requestHeaders": c["headers"], "requestParams": c["params"],
            "statusCode": c["statusCode"], "expectedBody": c["expectedBody"],
            "caseTemplate": "接口测试用例设计模板",
        }
        item.update(extract_perf(c["desc"] + " " + c["expectedBody"]))
        cases.append(item)
    return {
        "meta": {
            "project": "造口访问系统" if "造口" in source else source,
            "module": module, "source": source,
            "generatedAt": datetime.date.today().isoformat(),
            "generator": "performance-test (generate-and-evaluate)",
            "apiDocs": "", "modules": [module] if module else [], "count": len(cases),
        },
        "cases": cases,
    }


def write_case_markdown(path, data):
    lines = ["# %s 性能测试用例清单" % data["meta"]["project"], "",
             "| 编号 | 模块 | 优先级 | 类型 | 标题 | 执行情况 | 执行结果 | 缺陷编号 |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for c in data["cases"]:
        lines.append("| %s | %s | %s | %s | %s | %s | — | — |" % (
            c["id"], c["module"], c["priority"], c["type"], c["title"], c["status"]))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser(description="性能测试用例 md -> 六维评估 + 合格导出插件 case（也可输入评审修订版先生成用例 md）")
    ap.add_argument("doc", help="需求评审修订版 .md")
    ap.add_argument("--out-dir", help="输出目录（默认：输入文档同目录的 性能用例结果/）")
    ap.add_argument("--prefix", default="PT", help="用例编号前缀，默认 PT")
    ap.add_argument("--force", action="store_true", help="跳过评审修订版检查（不推荐）")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    if not os.path.isfile(args.doc):
        print("错误：找不到输入文档：%s" % args.doc)
        return 2
    doc_text = core.read_text(args.doc)
    doc_name = os.path.splitext(os.path.basename(args.doc))[0]

    # 两种输入，一条命令：
    #   1) 需求评审修订版 -> 生成性能测试用例 md -> 评估 -> 合格出 case
    #   2) 学生按课堂模板写的性能测试用例 md（如 samples\造口访问系统-性能测试用例示例.md）
    #      -> 直接评估 + 合格出 case，不生成/改写用例 md
    if "评审修订版" in doc_text.splitlines()[0] or args.force:
        try:
            cases, module, (conc, p95, dur) = build_cases(doc_text)
        except ValueError as e:
            print("错误：%s" % e)
            return 3
        out_dir = args.out_dir or os.path.join(os.path.dirname(os.path.abspath(args.doc)), "性能用例结果")
        out_path = os.path.join(out_dir, "%s-性能测试用例.md" % doc_name)
        core.write_text(out_path, render_md(cases, module, doc_name, args.prefix))
        generated = True
    else:
        cases, bad_format = ev_parse_cases(doc_text)
        if not cases:
            print("错误：输入既不是需求评审修订版，也没有解析到课堂模板用例（## TC-xxx + 两张表）。")
            print("请先按 docs\\造口访问系统-接口文档与接口用例设计指导.html 编写性能测试用例 md。")
            return 3
        module = cases[0]["scene"].split("/")[0].strip()
        out_path = os.path.abspath(args.doc)
        out_dir = args.out_dir or os.path.dirname(out_path)
        generated = False

    # 评估一体：始终出评价报告；评估合格才导出插件用例 case
    note = ("本性能测试用例由本命令自动评估：%s。"
            "评估合格才生成 .testcases.json（case）；不合格只出用例 md 与本报告，不生成 case。")
    result = ev_evaluate_md(out_path)
    result["exportNote"] = note % result["conclusion"]
    base = os.path.splitext(os.path.basename(out_path))[0]
    html_path = os.path.join(out_dir, base + "-用例评价报告.html")
    ev_write_html(html_path, result)
    json_path = os.path.join(out_dir, base + ".testcases.json")
    md_path = os.path.join(out_dir, base + ".testcases.md")
    passed = result["passed"] and result["count"] > 0
    if passed:
        data = build_case_json(result["parsedCases"], module, os.path.basename(out_path))
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        write_case_markdown(md_path, data)

    if not args.quiet:
        if generated:
            print("模块：%s ｜ 基准负载：%d 并发 / %s / P95 ≤ %dms" % (module, conc, dur, p95))
            print("已生成 %d 条性能测试用例：%s" % (len(cases), out_path))
        else:
            print("输入用例 md：%s（解析到 %d 条，不改写原文件）" % (out_path, len(cases)))
        print("六维评价：%.1f 分 ｜ %s ｜ 一票否决 %d" % (result["average"], result["conclusion"], result["vetoCount"]))
        print("评价报告：%s" % html_path)
        if passed:
            print("评估合格，已生成插件用例 case：%s" % json_path)
            print("用例清单 MD：%s" % md_path)
        else:
            print("评估未通过：不生成 case（.testcases.json），请按报告修订后重跑本命令")
    else:
        print("%s：%d 条 ｜ 评价 %.1f / %s ｜ %s" % (
            out_path, len(cases), result["average"], result["conclusion"],
            "已生成 case" if passed else "未生成 case"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
