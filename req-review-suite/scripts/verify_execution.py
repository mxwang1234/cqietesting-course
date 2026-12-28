#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
教师端执行成果防抄袭校验脚本（Python 3.8+，仅标准库）。

校验对象：students/<学号-姓名>/ 下所有 *.testcases.json 中已标记（通过/未通过/跳过）的用例。
校验内容：
  1. 执行凭证签名（HMAC-SHA256，插件 ExecutionProof.java 写入的 signature 字段）是否有效；
  2. 用例中的 studentId / executor 是否与提交文件夹「学号-姓名」一致；
  3. 不同学生的用例是否出现完全相同的执行时间戳（秒级），判断是否直接拷贝他人执行成果；
  4. 同一设备指纹出现在多个学生名下时给出提示。

用法：
  python scripts/verify_execution.py                      # 默认扫描仓库根目录下的 students
  python scripts/verify_execution.py --root D:/xxx/students
  python scripts/verify_execution.py --out 执行成果校验报告.html
退出码：0 全部通过；1 存在可疑/未通过；2 参数或目录错误。
"""
import argparse
import hashlib
import hmac
import html
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

# 与插件 ExecutionProof.java 保持一致
KEY = "CQIE-EXEC-PROOF-2026-CQIE"
SIGN_FIELDS = ("id", "status", "actual", "executor", "studentId", "executedAt", "deviceId", "bugId")
MARKED = ("通过", "未通过", "跳过")
FOLDER_RE = re.compile(r"^(\d+)-(.+)$")


def canonical(case):
    return "|".join(str(case.get(k, "") or "") for k in SIGN_FIELDS)


def sign(case):
    return hmac.new(KEY.encode("utf-8"), canonical(case).encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def verify(case):
    sig = str(case.get("signature", "") or "")
    return bool(sig) and sig.lower() == sign(case)


def scan(root):
    """按学生收集所有用例文件与已标记用例。"""
    students = {}
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        m = FOLDER_RE.match(folder.name)
        sid, name = (m.group(1), m.group(2)) if m else ("", folder.name)
        files = sorted(folder.rglob("*.testcases.json"))
        entry = {
            "folder": folder.name,
            "sid": sid,
            "name": name,
            "files": [],
            "marked": 0,
            "valid": 0,
            "unsigned": 0,
            "invalid": 0,
            "sid_mismatch": 0,
            "name_mismatch": 0,
            "devices": set(),
            "stamps": [],  # (case_id, executedAt)
            "bad_files": [],
        }
        for f in files:
            rel = str(f.relative_to(root)).replace("\\", "/")
            entry["files"].append(rel)
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception as e:  # 文件损坏
                entry["bad_files"].append("%s（JSON 解析失败：%s）" % (rel, e))
                continue
            cases = data.get("cases", [])
            if not isinstance(cases, list):
                continue
            for c in cases:
                if not isinstance(c, dict):
                    continue
                status = str(c.get("status", "") or "")
                if status not in MARKED:
                    continue
                entry["marked"] += 1
                if not str(c.get("signature", "") or ""):
                    entry["unsigned"] += 1
                elif verify(c):
                    entry["valid"] += 1
                else:
                    entry["invalid"] += 1
                    if len(entry["bad_files"]) < 5:
                        entry["bad_files"].append("%s：%s 签名无效" % (rel, c.get("id", "")))
                if sid and str(c.get("studentId", "") or "") != sid:
                    entry["sid_mismatch"] += 1
                if str(c.get("executor", "") or "") != name:
                    entry["name_mismatch"] += 1
                dev = str(c.get("deviceId", "") or "")
                if dev:
                    entry["devices"].add(dev)
                entry["stamps"].append((str(c.get("id", "") or ""), str(c.get("executedAt", "") or "")))
        students[folder.name] = entry
    return students


def detect_copies(students):
    """跨学生检测：同一用例编号 + 完全相同执行时间（秒级）→ 拷贝嫌疑。"""
    stamp_map = defaultdict(set)
    for folder, e in students.items():
        for cid, ts in e["stamps"]:
            if cid and ts:
                stamp_map[(cid, ts)].add(folder)
    overlaps = defaultdict(set)  # folder -> 与之重合的其他学生
    overlap_cnt = defaultdict(int)
    copy_rows = []
    for (cid, ts), folders in sorted(stamp_map.items()):
        if len(folders) > 1:
            fl = sorted(folders)
            copy_rows.append((cid, ts, fl))
            for a in fl:
                for b in fl:
                    if a != b:
                        overlaps[a].add(b)
                        overlap_cnt[a] += 1
    # 同设备提示
    dev_map = defaultdict(set)
    for folder, e in students.items():
        for d in e["devices"]:
            dev_map[d].add(folder)
    shared_dev = {d: sorted(fs) for d, fs in dev_map.items() if len(fs) > 1}
    return overlaps, overlap_cnt, copy_rows, shared_dev


def evaluate(students, overlaps, overlap_cnt, shared_dev):
    results = []
    for folder, e in students.items():
        issues = []
        warns = []
        if not e["files"]:
            state = "未提交"
            issues.append("学生文件夹下没有 .testcases.json")
        elif e["marked"] == 0:
            state = "未标记执行"
            issues.append("用例文件存在但没有任何已标记（通过/未通过/跳过）的用例")
        else:
            if e["unsigned"] > 0:
                issues.append("存在 %d 条未签名用例（非本插件标记或被清除凭证）" % e["unsigned"])
            if e["invalid"] > 0:
                issues.append("存在 %d 条签名无效用例（文件内容被手工修改）" % e["invalid"])
            if e["sid_mismatch"] > 0:
                issues.append("有 %d 条用例的学号与文件夹学号不一致" % e["sid_mismatch"])
            if e["name_mismatch"] > 0:
                issues.append("有 %d 条用例的执行人与文件夹姓名不一致" % e["name_mismatch"])
            if overlaps.get(folder):
                partners = "、".join(sorted(overlaps[folder]))
                issues.append("与 %s 有 %d 条用例执行时间戳完全重合（疑似拷贝执行成果）" % (partners, overlap_cnt[folder]))
            for d, fs in shared_dev.items():
                if folder in fs:
                    others = [x for x in fs if x != folder]
                    if others:
                        warns.append("设备 %s 同时出现在：%s" % (d, "、".join(others)))
            state = "通过" if not issues else "可疑"
        results.append({"folder": folder, "entry": e, "state": state, "issues": issues, "warns": warns})
    return results


def build_html(root, results, copy_rows, shared_dev):
    total = len(results)
    submitted = sum(1 for r in results if r["entry"]["files"])
    marked = sum(r["entry"]["marked"] for r in results)
    passed = sum(1 for r in results if r["state"] == "通过")
    suspect = sum(1 for r in results if r["state"] == "可疑")
    pending = total - passed - suspect
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    h = []
    h.append("<!DOCTYPE html><html lang='zh-CN'><head><meta charset='UTF-8'><title>执行成果校验报告</title><style>")
    h.append("body{margin:0;padding:24px;background:#FFFFFF;color:#24292F;font-family:'Microsoft YaHei','PingFang SC',sans-serif;font-size:14px;line-height:1.7;}")
    h.append(".wrap{max-width:1150px;margin:0 auto;}h1{font-size:24px;margin:0 0 4px;}")
    h.append("h2{font-size:18px;margin:26px 0 10px;padding-left:10px;border-left:4px solid #2563EB;}")
    h.append(".sub{color:#57606A;font-size:13px;margin-bottom:16px;}")
    h.append(".cards{display:flex;flex-wrap:wrap;gap:12px;margin:12px 0;}")
    h.append(".card{flex:1;min-width:120px;border:1px solid #D0D7DE;border-radius:10px;padding:12px 16px;background:#FFF;}")
    h.append(".card .k{font-size:13px;color:#57606A;}.card .v{font-size:26px;font-weight:bold;}")
    h.append("table{border-collapse:collapse;width:100%;font-size:13px;}")
    h.append("th,td{border:1px solid #D0D7DE;padding:6px 8px;text-align:center;}th{background:#F0F1F3;}")
    h.append(".badge{display:inline-block;padding:1px 9px;border-radius:10px;font-size:12px;font-weight:bold;color:#FFF;}")
    h.append("</style></head><body><div class='wrap'>")
    h.append("<h1>执行成果校验报告</h1>")
    h.append("<div class='sub'>扫描目录：%s ｜ 生成时间：%s ｜ 由 verify_execution.py 生成</div>" % (html.escape(str(root)), now))
    h.append("<div class='cards'>")
    for k, v, color in (("学生总数", total, "#24292F"), ("已提交文件", submitted, "#2563EB"),
                        ("已标记用例", marked, "#24292F"), ("校验通过", passed, "#2DA44E"),
                        ("可疑", suspect, "#CF222E"), ("未提交/未标记", pending, "#57606A")):
        h.append("<div class='card'><div class='k'>%s</div><div class='v' style='color:%s;'>%s</div></div>" % (k, color, v))
    h.append("</div>")

    h.append("<h2>学生校验结果</h2>")
    h.append("<table><tr><th>学号</th><th>姓名</th><th>用例文件</th><th>已标记用例</th><th>凭证有效</th>"
             "<th>签名异常</th><th>身份一致</th><th>结论</th><th style='text-align:left;'>问题说明</th></tr>")
    for r in results:
        e = r["entry"]
        abnormal = e["unsigned"] + e["invalid"]
        identity = (e["sid_mismatch"] == 0 and e["name_mismatch"] == 0 and e["marked"] > 0)
        state_color = {"通过": "#2DA44E", "可疑": "#CF222E"}.get(r["state"], "#8B949E")
        notes = list(r["issues"]) + list(r["warns"])
        h.append("<tr><td>%s</td><td>%s</td><td>%d</td><td>%d</td><td style='color:#2DA44E;'>%d</td>"
                 "<td style='color:%s;'>%d</td><td>%s</td>"
                 "<td><span class='badge' style='background:%s;'>%s</span></td>"
                 "<td style='text-align:left;'>%s</td></tr>" % (
                     html.escape(e["sid"] or "—"), html.escape(e["name"] or "—"), len(e["files"]), e["marked"],
                     e["valid"], "#CF222E" if abnormal else "#24292F", abnormal,
                     "是" if identity else ("—" if e["marked"] == 0 else "否"),
                     state_color, r["state"],
                     html.escape("；".join(notes) if notes else "—")))
    h.append("</table>")

    h.append("<h2>抄袭检测：执行时间戳重合（同一用例编号 + 同一秒）</h2>")
    if not copy_rows:
        h.append("<p>未发现跨学生的时间戳完全重合。</p>")
    else:
        h.append("<table><tr><th>用例编号</th><th>执行时间</th><th>涉及学生</th></tr>")
        for cid, ts, folders in copy_rows[:300]:
            h.append("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (
                html.escape(cid), html.escape(ts), html.escape("、".join(folders))))
        h.append("</table>")

    h.append("<h2>提示：同一设备指纹出现在多个学生名下</h2>")
    if not shared_dev:
        h.append("<p>未发现。</p>")
    else:
        h.append("<table><tr><th>设备指纹</th><th>涉及学生</th></tr>")
        for d, fs in sorted(shared_dev.items()):
            h.append("<tr><td>%s</td><td>%s</td></tr>" % (html.escape(d), html.escape("、".join(fs))))
        h.append("</table>")

    h.append("<p class='sub' style='margin-top:20px;'>判定规则：签名无效/未签名、学号或执行人与文件夹不一致、"
             "与其他学生出现相同执行时间戳 → 可疑；同设备仅提示（机房共用电脑时属正常）。</p>")
    h.append("</div></body></html>")
    return "\n".join(h)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    default_root = Path(__file__).resolve().parents[2] / "students"
    ap = argparse.ArgumentParser(description="学生执行成果防抄袭校验")
    ap.add_argument("--root", default=str(default_root), help="学生文件夹所在目录（默认仓库 students）")
    ap.add_argument("--out", default="", help="HTML 报告输出路径（默认学生目录同级 执行成果校验报告.html）")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    if not root.is_dir():
        print("目录不存在：%s" % root)
        return 2
    students = scan(root)
    overlaps, overlap_cnt, copy_rows, shared_dev = detect_copies(students)
    results = evaluate(students, overlaps, overlap_cnt, shared_dev)
    out = Path(args.out) if args.out else root.parent / "执行成果校验报告.html"
    out.write_text(build_html(root, results, copy_rows, shared_dev), encoding="utf-8")

    passed = sum(1 for r in results if r["state"] == "通过")
    suspect = [r for r in results if r["state"] == "可疑"]
    print("学生 %d 人，校验通过 %d 人，可疑 %d 人，未提交/未标记 %d 人"
          % (len(results), passed, len(suspect), len(results) - passed - len(suspect)))
    for r in suspect:
        print("  [可疑] %s：%s" % (r["folder"], "；".join(r["issues"])))
    print("报告已生成：%s" % out)
    return 1 if suspect else 0


if __name__ == "__main__":
    sys.exit(main())
