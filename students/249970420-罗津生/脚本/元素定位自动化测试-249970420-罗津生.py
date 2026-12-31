# -*- coding: utf-8 -*-
"""
元素定位自动化测试脚本（Selenium + Python）
被测系统：造口患者术后回访应用系统（造口手术后台管理系统） http://localhost:8091/
覆盖模块：系统管理-医院管理、业务管理-问卷管理、消息管理-护理知识
设计要点：
  1. 数据驱动：用例数据与预期结果集中在 DATA 中，逐条执行；
  2. 元素定位：XPath 按 placeholder / 按钮文案定位，CSS 定位表格行与弹窗，显式等待；
  3. 断言：列表行数、目标文本、空状态“暂无数据”、详情弹窗内容；
  4. 证据留存：每条用例截图，执行结束生成 JSON 与 HTML 报告。
运行：
  python 元素定位自动化测试-249970420-罗津生.py
  可选环境变量：BASE_URL、ADMIN_USER、ADMIN_PWD、HEADLESS(1/0)、CHROMEDRIVER_PATH、SCREENSHOT_DIR
依赖：selenium>=4.10（自带 Selenium Manager 可自动匹配驱动；离线环境用 CHROMEDRIVER_PATH 指定本地驱动）
"""
import json
import os
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8091").rstrip("/")
ADMIN_USER = os.environ.get("ADMIN_USER", "15088889999")
ADMIN_PWD = os.environ.get("ADMIN_PWD", "123456")
HEADLESS = os.environ.get("HEADLESS", "1") != "0"
CHROMEDRIVER_PATH = os.environ.get("CHROMEDRIVER_PATH", "").strip()
HERE = Path(__file__).resolve().parent
SHOT_DIR = Path(os.environ.get("SCREENSHOT_DIR", str(HERE / "元素定位自动化测试截图")))
REPORT_HTML = HERE / "元素定位自动化测试报告.html"
REPORT_JSON = HERE / "元素定位自动化测试结果.json"
WAIT = 12

# ---------------- 数据驱动：3 个模块的用例与参数 ----------------
DATA = {
    "医院管理": {
        "url": "/#/mamagement/hospital",
        "cases": [
            {"id": "UI-HOSP-01", "title": "医院管理列表加载", "action": "load", "expect_rows_min": 2,
             "expect_text": ["重庆医科大学附属第一医院", "重庆医科大学附属第二人民医院"]},
            {"id": "UI-HOSP-02", "title": "按医院名称精确搜索“第一医院”", "action": "search", "keyword": "第一医院",
             "expect_rows": 1, "expect_text": ["重庆医科大学附属第一医院"]},
            {"id": "UI-HOSP-03", "title": "点击“详情”查看医院授权信息弹窗", "action": "detail",
             "expect_text": ["查看授权医院", "医院名称", "联系方式", "授权人"]},
            {"id": "UI-HOSP-04", "title": "搜索不存在的医院返回“暂无数据”", "action": "search", "keyword": "不存在的医院XYZ",
             "expect_rows": 0, "expect_empty": "暂无数据"},
            {"id": "UI-HOSP-05", "title": "点击“重置”恢复完整列表", "action": "reset", "expect_rows": 2},
        ],
    },
    "问卷管理": {
        "url": "/#/bussiness/paper",
        "cases": [
            {"id": "UI-PAPER-01", "title": "问卷管理列表加载", "action": "load", "expect_rows_min": 7,
             "expect_text": ["OAI-20量表", "结直肠癌幸存者社会疏离感测评量表"]},
            {"id": "UI-PAPER-02", "title": "按问卷名称搜索“量表”", "action": "search", "keyword": "量表",
             "expect_rows_min": 1, "expect_text": ["OAI-20量表"]},
            {"id": "UI-PAPER-03", "title": "按问卷名称搜索“抑郁”", "action": "search", "keyword": "抑郁",
             "expect_rows": 1, "expect_text": ["抑郁自评量表试"]},
            {"id": "UI-PAPER-04", "title": "点击“重置”恢复完整列表", "action": "reset", "expect_rows": 7},
        ],
    },
    "护理知识": {
        "url": "/#/message/knowledge",
        "cases": [
            {"id": "UI-KN-01", "title": "护理知识列表加载", "action": "load", "expect_rows_min": 4,
             "expect_text": ["造口袋正确佩戴的方法和技巧", "患者的皮肤护理"]},
            {"id": "UI-KN-02", "title": "按标题搜索“护理”", "action": "search", "keyword": "护理",
             "expect_rows": 2, "expect_text": ["患者的皮肤护理", "肠造口患者须知-分类及护理"]},
            {"id": "UI-KN-03", "title": "点击“详情”查看护理知识弹窗", "action": "detail",
             "expect_text": ["查看护理知识", "标题", "内容"]},
            {"id": "UI-KN-04", "title": "搜索不存在的知识返回“暂无数据”", "action": "search", "keyword": "不存在的知识XYZ",
             "expect_rows": 0, "expect_empty": "暂无数据"},
        ],
    },
}


class CheckError(AssertionError):
    pass


def check(cond, msg):
    if not cond:
        raise CheckError(msg)


class UiRunner:
    def __init__(self):
        self.results = []
        self.started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        SHOT_DIR.mkdir(parents=True, exist_ok=True)

    # ---------- 浏览器与登录 ----------
    def start_driver(self):
        opts = Options()
        if HEADLESS:
            opts.add_argument("--headless=new")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--window-size=1600,950")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_experimental_option("excludeSwitches", ["enable-logging"])
        if CHROMEDRIVER_PATH:
            self.driver = webdriver.Chrome(service=Service(executable_path=CHROMEDRIVER_PATH), options=opts)
        else:
            self.driver = webdriver.Chrome(options=opts)
        self.driver.set_page_load_timeout(30)
        self.wait = WebDriverWait(self.driver, WAIT)

    def login(self):
        d, w = self.driver, self.wait
        d.get(BASE_URL + "/#/login")
        w.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input.el-input__inner")))
        inputs = d.find_elements(By.CSS_SELECTOR, "input.el-input__inner")
        check(len(inputs) >= 2, "登录页未找到手机号/密码输入框")
        inputs[0].clear()
        inputs[0].send_keys(ADMIN_USER)
        inputs[1].clear()
        inputs[1].send_keys(ADMIN_PWD)
        d.find_element(By.CSS_SELECTOR, "button.el-button--primary").click()
        w.until(EC.url_contains("dashboard"))
        w.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".el-menu")))
        self.shot("00-登录成功")

    # ---------- 元素定位辅助 ----------
    def _input(self, placeholder_part):
        return self.driver.find_element(By.XPATH, "//input[contains(@placeholder,'%s')]" % placeholder_part)

    def _button(self, text):
        return self.driver.find_element(By.XPATH, "//button[normalize-space(.)='%s']" % text)

    def _rows(self):
        return self.driver.find_elements(By.CSS_SELECTOR, ".el-table__body tbody tr")

    def _wait_table_idle(self, timeout=3):
        end = time.time() + timeout
        while time.time() < end:
            masks = [m for m in self.driver.find_elements(By.CSS_SELECTOR, ".el-loading-mask") if m.is_displayed()]
            if not masks:
                break
            time.sleep(0.2)
        time.sleep(0.6)

    def goto(self, url):
        self.driver.get(BASE_URL + url)
        self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".el-table")))
        self._wait_table_idle()

    def shot(self, name):
        safe = "".join(c if c.isalnum() or c in "-_（）()" else "_" for c in name)
        path = SHOT_DIR / (safe + ".png")
        try:
            self.driver.save_screenshot(str(path))
        except Exception:
            return ""
        return str(path)

    # ---------- 断言辅助 ----------
    def _table_text(self):
        return " ".join(r.text for r in self._rows())

    def _poll(self, cond, timeout=6):
        """显式等待：轮询直到条件满足或超时（避免表格重渲染瞬间取到空行）。"""
        end = time.time() + timeout
        while time.time() < end:
            if cond():
                return True
            time.sleep(0.25)
        return cond()

    def _assert_common(self, case, shot_name):
        if "expect_rows" in case:
            self._poll(lambda: len(self._rows()) == case["expect_rows"])
            rows = self._rows()
            check(len(rows) == case["expect_rows"],
                  "行数不符：期望 %d 行，实际 %d 行" % (case["expect_rows"], len(rows)))
        if "expect_rows_min" in case:
            self._poll(lambda: len(self._rows()) >= case["expect_rows_min"])
            rows = self._rows()
            check(len(rows) >= case["expect_rows_min"],
                  "行数不足：期望至少 %d 行，实际 %d 行" % (case["expect_rows_min"], len(rows)))
        if "expect_empty" in case:
            self._poll(lambda: bool([e for e in self.driver.find_elements(By.CSS_SELECTOR, ".el-table__empty-block") if e.is_displayed()]))
        text = self._table_text()
        for t in case.get("expect_text", []):
            check(t in text, "列表未包含预期文本：%s" % t)
        if "expect_empty" in case:
            empties = [e for e in self.driver.find_elements(By.CSS_SELECTOR, ".el-table__empty-block") if e.is_displayed()]
            check(bool(empties) and case["expect_empty"] in empties[0].text,
                  "空状态文案不符：期望包含“%s”" % case["expect_empty"])
        return self.shot(shot_name)

    # ---------- 用例动作 ----------
    def run_case(self, module, case, shot_prefix):
        d, w = self.driver, self.wait
        action = case["action"]
        shot = ""
        if action == "load":
            self.goto(DATA[module]["url"])
            shot = self._assert_common(case, "%s-%s" % (case["id"], case["title"]))
        elif action == "search":
            # 每条搜索用例独立：整页刷新让筛选条件回到初始空值，避免上一条用例关键词残留
            self.driver.get(BASE_URL + DATA[module]["url"])
            self.driver.refresh()
            self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".el-table")))
            self._wait_table_idle()
            inp = self._input(case["placeholder"]) if "placeholder" in case else self._input(self._placeholder_of(module))
            inp.click()
            inp.send_keys(case["keyword"])
            self._button("搜索").click()
            self._wait_table_idle()
            shot = self._assert_common(case, "%s-%s" % (case["id"], case["title"]))
        elif action == "reset":
            self.goto(DATA[module]["url"])
            self._button("重置").click()
            self._wait_table_idle()
            shot = self._assert_common(case, "%s-%s" % (case["id"], case["title"]))
        elif action == "detail":
            rows = self._rows()
            check(bool(rows), "列表为空，无法点击详情")
            btn = rows[0].find_element(By.XPATH, ".//button[normalize-space(.)='详情']")
            btn.click()
            dialogs = []
            end = time.time() + WAIT
            while time.time() < end:
                dialogs = [x for x in d.find_elements(By.CSS_SELECTOR, ".el-dialog__wrapper") if x.is_displayed()]
                if dialogs and dialogs[0].text.strip():
                    break
                time.sleep(0.3)
            check(bool(dialogs), "点击详情后未弹出详情弹窗")
            text = dialogs[0].text
            for t in case.get("expect_text", []):
                check(t in text, "详情弹窗未包含预期文本：%s" % t)
            shot = self.shot("%s-%s" % (case["id"], case["title"]))
            # 关闭弹窗，避免影响后续用例
            for b in dialogs[0].find_elements(By.TAG_NAME, "button"):
                if b.text.strip() in ("关 闭", "关闭", "取消", "确定"):
                    b.click()
                    break
            time.sleep(0.5)
        else:
            raise CheckError("未知动作类型：%s" % action)
        return shot

    @staticmethod
    def _placeholder_of(module):
        return {"医院管理": "请输入医院名称", "问卷管理": "请输入问卷名称", "护理知识": "请输入标题"}[module]

    def run(self):
        self.start_driver()
        try:
            self.login()
            for module, spec in DATA.items():
                self.goto(spec["url"])
                # 每个模块开始前先重置，保证用例间数据独立
                try:
                    self._button("重置").click()
                    self._wait_table_idle()
                except Exception:
                    pass
                for case in spec["cases"]:
                    t0 = time.time()
                    rec = {"module": module, "id": case["id"], "title": case["title"],
                           "action": case["action"], "status": "通过", "detail": "", "shot": ""}
                    try:
                        rec["shot"] = self.run_case(module, case, case["id"])
                        rec["detail"] = "断言通过"
                    except Exception as e:
                        rec["status"] = "未通过"
                        rec["detail"] = "%s: %s" % (type(e).__name__, str(e).split("\n")[0])
                        try:
                            rec["shot"] = self.shot("%s-失败" % case["id"])
                        except Exception:
                            pass
                        # 单条失败后回到模块首页并重置，避免影响后续用例
                        try:
                            self.driver.get(BASE_URL + DATA[module]["url"])
                            self.driver.refresh()
                            self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".el-table")))
                            self._wait_table_idle()
                        except Exception:
                            pass
                    rec["elapsed"] = round(time.time() - t0, 2)
                    self.results.append(rec)
                    print("[%s] %-11s %-34s %s (%.2fs)" % (rec["status"], rec["id"], rec["title"], rec["detail"], rec["elapsed"]))
        finally:
            self.driver.quit()
        self.write_report()

    # ---------- 报告 ----------
    def write_report(self):
        passed = sum(1 for r in self.results if r["status"] == "通过")
        failed = len(self.results) - passed
        ended = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        summary = {"executor": "罗津生", "studentId": "249970420", "baseUrl": BASE_URL,
                   "startedAt": self.started, "endedAt": ended, "total": len(self.results),
                   "passed": passed, "failed": failed, "cases": self.results}
        REPORT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

        mods = {}
        for r in self.results:
            m = mods.setdefault(r["module"], {"total": 0, "passed": 0, "failed": 0})
            m["total"] += 1
            m["passed" if r["status"] == "通过" else "failed"] += 1
        rows_html = ""
        for r in self.results:
            color = "#16794C" if r["status"] == "通过" else "#B42318"
            shot_cell = ""
            if r["shot"]:
                try:
                    rel = os.path.relpath(r["shot"], str(HERE)).replace("\\", "/")
                    shot_cell = '<a href="%s">查看截图</a>' % rel
                except Exception:
                    shot_cell = ""
            rows_html += ("<tr><td>%s</td><td>%s</td><td>%s</td><td style='color:%s;font-weight:600'>%s</td>"
                          "<td>%s</td><td>%s</td><td>%s</td></tr>") % (
                r["module"], r["id"], r["title"], color, r["status"], r["detail"], r["elapsed"], shot_cell)
        mod_rows = "".join("<tr><td>%s</td><td>%d</td><td>%d</td><td>%d</td><td>%.1f%%</td></tr>" % (
            m, v["total"], v["passed"], v["failed"], (v["passed"] / v["total"] * 100 if v["total"] else 0))
            for m, v in mods.items())
        html = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<title>元素定位自动化测试报告-249970420-罗津生</title>
<style>body{font-family:'Microsoft YaHei',sans-serif;background:#F3F6FA;color:#1F2937;margin:0;padding:28px}
.wrap{max-width:1080px;margin:0 auto}h1{font-size:22px;color:#102A43;margin:0 0 6px}
.sub{color:#6B7280;font-size:13px;margin-bottom:18px}.cards{display:flex;gap:14px;margin-bottom:18px}
.card{flex:1;background:#fff;border:1px solid #DCE4EC;border-radius:10px;padding:14px 18px}
.card .k{font-size:12px;color:#6B7280}.card .v{font-size:24px;font-weight:700;color:#102A43;margin-top:4px}
table{width:100%%;border-collapse:collapse;background:#fff;font-size:13px;margin-bottom:18px}
th,td{border:1px solid #DCE4EC;padding:8px 10px;text-align:left;vertical-align:top}
th{background:#EDF2F7;color:#102A43}code{background:#EEF2F6;padding:1px 5px;border-radius:4px}</style></head><body>
<div class="wrap"><h1>元素定位自动化测试报告</h1>
<div class="sub">被测系统：造口患者术后回访应用系统（%s）｜执行人：罗津生（249970420）｜执行时间：%s ～ %s｜工具：Python + Selenium（Chrome）</div>
<div class="cards"><div class="card"><div class="k">用例总数</div><div class="v">%d</div></div>
<div class="card"><div class="k">通过</div><div class="v" style="color:#16794C">%d</div></div>
<div class="card"><div class="k">未通过</div><div class="v" style="color:#B42318">%d</div></div>
<div class="card"><div class="k">通过率</div><div class="v">%.1f%%</div></div></div>
<table><thead><tr><th>模块</th><th>用例数</th><th>通过</th><th>未通过</th><th>通过率</th></tr></thead><tbody>%s</tbody></table>
<table><thead><tr><th>模块</th><th>编号</th><th>用例标题</th><th>结果</th><th>说明</th><th>耗时(s)</th><th>证据</th></tr></thead><tbody>%s</tbody></table>
<p style="color:#6B7280;font-size:12px">说明：脚本采用数据驱动（DATA 字典）+ 显式等待 + XPath/CSS 元素定位；每条用例独立截图；本报告与 JSON 结果由脚本自动生成。</p>
</div></body></html>""" % (
            BASE_URL, self.started, ended, len(self.results), passed, failed,
            (passed / len(self.results) * 100 if self.results else 0), mod_rows, rows_html)
        REPORT_HTML.write_text(html, encoding="utf-8")
        print("SUMMARY total=%d passed=%d failed=%d" % (len(self.results), passed, failed))
        print("REPORT", str(REPORT_HTML))
        if failed:
            sys.exit(1)


if __name__ == "__main__":
    try:
        UiRunner().run()
    except SystemExit:
        raise
    except Exception:
        traceback.print_exc()
        sys.exit(2)
