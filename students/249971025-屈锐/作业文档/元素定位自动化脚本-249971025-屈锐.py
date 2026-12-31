# -*- coding: utf-8 -*-
"""造口患者术后回访应用系统 —— 元素定位自动化脚本（Selenium + unittest）

覆盖与接口自动化相同的 3 个模块：
  系统管理-科室管理、业务管理-问题管理、消息管理-活动管理
参数化：内置 TEST_DATA 配置，支持命令行 --base-url / --phone / --password / --data 覆盖
断言：显式等待 + 页面 URL / 面包屑 / 表格行 / 关键字 / 空态提示断言
运行：python 元素定位自动化脚本-249971025-屈锐.py [--headed] [--base-url http://127.0.0.1:8091]

环境依赖：Python 3.11+、selenium 4.x、Microsoft Edge（Selenium Manager 自动匹配 msedgedriver）
"""
import argparse
import json
import os
import sys
import time
import unittest

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

# 默认测试参数（参数化入口，可通过 --data 指向 JSON 文件整体替换）
DEFAULT_CONFIG = {
    "base_url": "http://127.0.0.1:8091",
    "phone": "15088889999",
    "password": "123456",
    "wait_seconds": 15,
    "modules": {
        "department": {
            "menu": "科室管理",
            "route": "/mamagement/department",
            "keyword": "胃肠外科",
            "search_input": "input[placeholder='请输入科室名称']",
            "expect_in_table": "胃肠外科",
            "expect_rows_min": 1,
            "expect_empty": False,
        },
        "problem": {
            "menu": "问题管理",
            "route": "/bussiness/problem",
            "keyword": "体重",
            "search_input": "input[placeholder*='请输入问卷描述']",
            "expect_in_table": "体重",
            "expect_rows_min": 1,
            "expect_empty": False,
        },
        "activity": {
            "menu": "活动管理",
            "route": "/message/activity",
            "keyword": "不存在的活动_9999",
            "search_input": "input[placeholder='请输入标题']",
            "expect_in_table": None,
            "expect_rows_min": 0,
            "expect_empty": True,
        },
    },
}

CONFIG = DEFAULT_CONFIG
CLI = argparse.Namespace()


class BaseUITest(unittest.TestCase):
    """所有页面用例共享一个浏览器会话，登录一次后复用。"""

    @classmethod
    def setUpClass(cls):
        opts = Options()
        if not CLI.headed:
            opts.add_argument("--headless=new")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--window-size=1440,900")
        cls.driver = webdriver.Edge(options=opts)
        cls.wait = WebDriverWait(cls.driver, CONFIG["wait_seconds"])
        cls.driver.get(CONFIG["base_url"] + "/")
        cls.login()

    @classmethod
    def login(cls):
        """登录：先 clear() 清除手机号输入框的预填值，避免字符串重复拼接。"""
        phone = cls.wait.until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'input[placeholder="请输入手机号"]'))
        )
        phone.clear()
        phone.send_keys(CONFIG["phone"])
        pwd = cls.driver.find_element(By.CSS_SELECTOR, 'input[placeholder="请输入密码"]')
        pwd.clear()
        pwd.send_keys(CONFIG["password"])
        cls.driver.find_element(By.XPATH, '//button[contains(.,"登录")]').click()
        cls.wait.until(EC.url_contains("/dashboard"))
        cls.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".el-menu")))

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "driver", None):
            cls.driver.quit()

    def open_module(self, key):
        """通过侧栏菜单/路由进入模块，返回模块配置。"""
        cfg = CONFIG["modules"][key]
        self.driver.get(CONFIG["base_url"] + "/#" + cfg["route"])
        self.wait.until(EC.url_contains(cfg["route"]))
        self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".app-container, .el-card")))
        self.assertIn(cfg["menu"], self.driver.find_element(By.TAG_NAME, "body").text,
                      "面包屑/菜单未出现：" + cfg["menu"])
        return cfg

    def search_and_assert(self, key):
        cfg = self.open_module(key)
        box = self.wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, cfg["search_input"])))
        box.clear()
        box.send_keys(cfg["keyword"])
        self.driver.find_element(By.XPATH, '//button[contains(.,"搜索")]').click()
        time.sleep(1.2)  # 等待 Vue 异步刷新表格
        body = self.driver.find_element(By.TAG_NAME, "body").text
        rows = self.driver.find_elements(By.CSS_SELECTOR, "table.el-table__body tbody tr")
        self.assertGreaterEqual(len(rows), cfg["expect_rows_min"], "表格行数不满足预期")
        if cfg["expect_in_table"]:
            self.assertIn(cfg["expect_in_table"], body, "搜索结果未包含关键字：" + cfg["expect_in_table"])
        if cfg["expect_empty"]:
            self.assertIn("暂无数据", body, "负向查询应返回空态提示")
        return len(rows)


class TestOstomyUI(BaseUITest):
    def test_00_login_and_menu(self):
        """登录成功并进入首页，显示三大菜单与当前账号。"""
        self.assertIn("/dashboard", self.driver.current_url)
        body = self.driver.find_element(By.TAG_NAME, "body").text
        for menu in ("系统管理", "业务管理", "消息管理", "admin"):
            self.assertIn(menu, body)

    def test_01_department(self):
        """[系统管理-科室管理] 按科室名称搜索，断言命中胃肠外科。"""
        n = self.search_and_assert("department")
        print("  [系统管理-科室管理] 搜索“胃肠外科”，命中行数 =", n)

    def test_02_problem(self):
        """[业务管理-问题管理] 按问题描述搜索，断言命中体重相关题目。"""
        n = self.search_and_assert("problem")
        print("  [业务管理-问题管理] 搜索“体重”，命中行数 =", n)

    def test_03_activity(self):
        """[消息管理-活动管理] 搜索不存在标题，断言空态提示。"""
        n = self.search_and_assert("activity")
        print("  [消息管理-活动管理] 搜索不存在标题，命中行数 =", n)


def parse_args():
    p = argparse.ArgumentParser(description="造口系统元素定位自动化脚本")
    p.add_argument("--base-url", default=None, help="系统地址，如 http://127.0.0.1:8091")
    p.add_argument("--phone", default=None, help="登录手机号")
    p.add_argument("--password", default=None, help="登录密码")
    p.add_argument("--data", default=None, help="参数化 JSON 配置文件路径（可选）")
    p.add_argument("--headed", action="store_true", help="显示浏览器窗口（默认无头运行）")
    return p.parse_args()


if __name__ == "__main__":
    CLI = parse_args()
    if CLI.data:
        with open(CLI.data, encoding="utf-8") as f:
            CONFIG.update(json.load(f))
    if CLI.base_url:
        CONFIG["base_url"] = CLI.base_url
    if CLI.phone:
        CONFIG["phone"] = CLI.phone
    if CLI.password:
        CONFIG["password"] = CLI.password
    print("参数化配置：base_url=%s phone=%s modules=%s" %
          (CONFIG["base_url"], CONFIG["phone"], ", ".join(CONFIG["modules"].keys())))
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(TestOstomyUI)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
