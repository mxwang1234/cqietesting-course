# -*- coding: utf-8 -*-
"""真实执行造口系统接口用例，保存请求/响应证据；不修改 .testcases.json。"""
import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

BASE = "http://127.0.0.1:8080"
CASE_FILE = Path(r"E:\shixun-249971131\cqietesting-course\students\249971131-王贞沁\脚本\造口患者术后回访应用系统-接口测试用例-249971131-王贞沁.testcases.json")
OUT_FILE = Path(r"E:\shixun-249971131\cqietesting-course\students\249971131-王贞沁\20261231_testcase_execution\interface_execution_evidence_20261231.json")


def http_request(method, url, headers=None, body=None, timeout=20):
    data = None
    if body is not None:
        if isinstance(body, str):
            data = body.encode("utf-8")
        else:
            data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    started = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            status = resp.status
            resp_headers = dict(resp.headers.items())
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        status = e.code
        resp_headers = dict(e.headers.items()) if e.headers else {}
    except Exception as e:
        elapsed = round((time.time() - started) * 1000)
        return {
            "httpStatus": None,
            "elapsedMs": elapsed,
            "responseHeaders": {},
            "rawBody": "",
            "error": f"{type(e).__name__}: {e}",
        }
    elapsed = round((time.time() - started) * 1000)
    parsed = None
    try:
        parsed = json.loads(raw)
    except Exception:
        pass
    return {
        "httpStatus": status,
        "elapsedMs": elapsed,
        "responseHeaders": resp_headers,
        "rawBody": raw,
        "json": parsed,
        "error": "",
    }


def login():
    body = {"loginType": "010002", "phoneNumber": "15088889999", "password": "123456"}
    result = http_request("POST", BASE + "/baseUserInfo/login",
                          {"Content-Type": "application/json; charset=utf-8"}, body)
    token = ""
    if isinstance(result.get("json"), dict):
        token = ((result["json"].get("data") or {}).get("token") or "")
    return token, result


def build_headers(case, token):
    text = case.get("requestHeaders", "") or ""
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if "不传 Authorization" in text:
        return headers, False
    if "无需 Authorization" in text:
        return headers, False
    m = re.search(r"Authorization\s*[:：]\s*([^<\s]+(?:\s+[^<\s]+)?)", text)
    if m:
        value = m.group(1).strip()
        if "<有效token>" in value:
            value = token
        headers["Authorization"] = value
    elif "<有效token>" in text:
        headers["Authorization"] = token
    return headers, True


def build_url(case):
    path = case.get("apiPath", "")
    params_text = case.get("requestParams", "") or ""
    query = ""
    if params_text.startswith("Query"):
        m = re.search(r"([A-Za-z_][\w]*=([^，,；;\s（）()]+))", params_text)
        if m:
            query = "?" + m.group(1)
    return BASE + path + query


def build_body(case):
    params_text = case.get("requestParams", "") or ""
    if not params_text or params_text.strip() == "无" or params_text.startswith("Query"):
        return None
    try:
        return json.loads(params_text)
    except Exception:
        return params_text


def main():
    doc = json.loads(CASE_FILE.read_text(encoding="utf-8"))
    token, login_evidence = login()
    evidence = {
        "startedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "baseUrl": BASE,
        "login": {
            "httpStatus": login_evidence.get("httpStatus"),
            "elapsedMs": login_evidence.get("elapsedMs"),
            "success": bool(token),
            "tokenPrefix": token[:24] + "..." if token else "",
            "rawBody": login_evidence.get("rawBody", "")[:2000],
            "error": login_evidence.get("error", ""),
        },
        "results": [],
    }
    if not token:
        OUT_FILE.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit("登录失败，停止执行：" + login_evidence.get("rawBody", "") + login_evidence.get("error", ""))

    for case in doc["cases"]:
        cid = case["id"]
        headers, has_auth = build_headers(case, token)
        url = build_url(case)
        method = case.get("httpMethod", "GET").upper()
        body = build_body(case)
        # GET 且无请求体时不发送 body；POST 即使参数为“无”也发送空对象，保持接口语义。
        send_body = body
        if method == "GET":
            send_body = None
        elif send_body is None:
            send_body = {}
        result = http_request(method, url, headers, send_body)
        item = {
            "id": cid,
            "title": case.get("title", ""),
            "method": method,
            "url": url,
            "requestHeaders": {k: (v[:32] + "..." if k.lower() == "authorization" and len(v) > 32 else v)
                               for k, v in headers.items()},
            "requestBody": send_body,
            "expectedBody": case.get("expectedBody", ""),
            "httpStatus": result.get("httpStatus"),
            "elapsedMs": result.get("elapsedMs"),
            "responseJson": result.get("json"),
            "responseRaw": result.get("rawBody", "")[:6000],
            "error": result.get("error", ""),
            "executedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        evidence["results"].append(item)
        j = result.get("json") if isinstance(result.get("json"), dict) else {}
        data = j.get("data")
        data_preview = ""
        if data is not None:
            data_preview = json.dumps(data, ensure_ascii=False)
            if len(data_preview) > 180:
                data_preview = data_preview[:180] + "..."
        print(f"{cid} | {result.get('httpStatus')} | success={j.get('success')} code={j.get('code')} msg={j.get('message')} | data={data_preview}")

    evidence["finishedAt"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    OUT_FILE.write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf-8")
    print("EVIDENCE", OUT_FILE)


if __name__ == "__main__":
    main()
