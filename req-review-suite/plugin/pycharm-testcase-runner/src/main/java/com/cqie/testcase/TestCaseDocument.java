package com.cqie.testcase;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 用例文档：主格式 .testcases.json，兜底格式 .testcases.md（只读）。
 */
public class TestCaseDocument {

    public File file;
    public boolean readOnly;
    public Map<String, Object> root = new LinkedHashMap<String, Object>();
    public Map<String, Object> meta = new LinkedHashMap<String, Object>();
    public List<TestCase> cases = new ArrayList<TestCase>();
    public String parseNote = "";

    public static TestCaseDocument load(File f) throws IOException {
        String name = f.getName().toLowerCase();
        if (name.endsWith(".json")) {
            return loadJson(f);
        }
        return loadMarkdown(f);
    }

    @SuppressWarnings("unchecked")
    private static TestCaseDocument loadJson(File f) throws IOException {
        String text = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8);
        Object parsed = Json.parse(text);
        if (!(parsed instanceof Map)) {
            throw new IOException("用例 JSON 根节点必须是对象");
        }
        TestCaseDocument doc = new TestCaseDocument();
        doc.file = f;
        doc.root = (Map<String, Object>) parsed;
        Object metaObj = doc.root.get("meta");
        if (metaObj instanceof Map) {
            doc.meta = (Map<String, Object>) metaObj;
        }
        Object casesObj = doc.root.get("cases");
        if (!(casesObj instanceof List)) {
            throw new IOException("用例 JSON 缺少 cases 数组");
        }
        for (Object item : (List<Object>) casesObj) {
            if (item instanceof Map) {
                doc.cases.add(TestCase.fromMap((Map<String, Object>) item));
            }
        }
        return doc;
    }

    /**
     * Markdown 兜底：解析清单表得到基本字段，并解析每条用例明细中的前置条件、测试步骤、预期结果、追溯需求。
     * 仍为只读模式（不回写），执行与提交请使用同名 .testcases.json。
     */
    private static TestCaseDocument loadMarkdown(File f) throws IOException {
        TestCaseDocument doc = new TestCaseDocument();
        doc.file = f;
        doc.readOnly = true;
        String text = new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8);
        String[] lines = text.split("\n");
        int idIdx = -1, titleIdx = -1, modIdx = -1, prioIdx = -1, typeIdx = -1;
        int statusIdx = -1, actualIdx = -1, bugIdx = -1;
        for (String raw : lines) {
            String line = raw.trim();
            if (!line.startsWith("|")) {
                continue;
            }
            List<String> cells = splitRow(line);
            if (idIdx < 0 && cells.contains("编号") && cells.contains("标题")) {
                for (int i = 0; i < cells.size(); i++) {
                    String c = cells.get(i);
                    if (idIdx < 0 && c.equals("编号")) {
                        idIdx = i;
                    } else if (titleIdx < 0 && c.equals("标题")) {
                        titleIdx = i;
                    } else if (modIdx < 0 && c.equals("模块")) {
                        modIdx = i;
                    } else if (prioIdx < 0 && c.equals("优先级")) {
                        prioIdx = i;
                    } else if (typeIdx < 0 && c.equals("类型")) {
                        typeIdx = i;
                    } else if (statusIdx < 0 && (c.contains("执行情况") || c.contains("执行状态"))) {
                        statusIdx = i;
                    } else if (actualIdx < 0 && (c.contains("执行结果") || c.contains("实际结果"))) {
                        actualIdx = i;
                    } else if (bugIdx < 0 && (c.contains("缺陷") || c.contains("Bug"))) {
                        bugIdx = i;
                    }
                }
                continue;
            }
            if (idIdx < 0) {
                continue;
            }
            List<String> cells2 = splitRow(line);
            if (cells2.size() <= idIdx) {
                continue;
            }
            String id = cells2.get(idIdx);
            if (!id.startsWith("TC-")) {
                continue;
            }
            TestCase c = new TestCase();
            c.id = id;
            c.title = pick(cells2, titleIdx);
            c.module = pick(cells2, modIdx);
            c.priority = pick(cells2, prioIdx);
            c.type = pick(cells2, typeIdx);
            c.status = pick(cells2, statusIdx);
            if (c.status.length() == 0 || "—".equals(c.status)) {
                c.status = TestCase.STATUS_TODO;
            }
            c.actual = pick(cells2, actualIdx);
            if ("—".equals(c.actual)) {
                c.actual = "";
            }
            c.bugId = pick(cells2, bugIdx);
            if ("—".equals(c.bugId)) {
                c.bugId = "";
            }
            doc.cases.add(c);
        }

        Map<String, TestCase> byId = new LinkedHashMap<String, TestCase>();
        for (TestCase c : doc.cases) {
            byId.put(c.id, c);
        }
        TestCase cur = null;
        String section = null;
        for (String raw : lines) {
            String line = raw.trim();
            if (line.startsWith("### ")) {
                String rest = line.substring(4).trim();
                String id = rest.split("\\s+")[0];
                cur = byId.get(id);
                section = null;
                continue;
            }
            if (line.startsWith("## ") || line.startsWith("# ")) {
                cur = null;
                section = null;
                continue;
            }
            if (cur == null || line.length() == 0) {
                continue;
            }
            if (line.startsWith("- 优先级")) {
                for (String p : line.split("｜|\\|")) {
                    String part = p.trim();
                    if (part.startsWith("- 优先级")) {
                        String v = valueAfterColon(part);
                        if (v.length() > 0) {
                            cur.priority = v;
                        }
                    } else if (part.startsWith("类型")) {
                        String v = valueAfterColon(part);
                        if (v.length() > 0) {
                            cur.type = v;
                        }
                    } else if (part.startsWith("追溯")) {
                        String v = valueAfterColon(part);
                        if (v.length() > 0 && !"—".equals(v) && !"-".equals(v)) {
                            cur.trace = v;
                        }
                    }
                }
                section = null;
                continue;
            }
            if (line.startsWith("- 前置条件")) {
                section = "precondition";
                continue;
            }
            if (line.startsWith("- 测试步骤") || line.startsWith("- 复现步骤")) {
                section = "steps";
                continue;
            }
            if (line.startsWith("- 预期结果")) {
                section = "expected";
                continue;
            }
            if (line.startsWith("- 执行情况")) {
                String[] parts = line.split("｜");
                for (String p : parts) {
                    String part = p.trim();
                    if (part.startsWith("- ")) {
                        part = part.substring(2).trim();
                    }
                    String v = valueAfterColon(part);
                    if (part.startsWith("执行情况") && v.length() > 0 && !"—".equals(v)) {
                        cur.status = v;
                    } else if (part.startsWith("执行结果") && v.length() > 0 && !"—".equals(v)) {
                        cur.actual = v;
                    } else if (part.startsWith("缺陷") && v.length() > 0 && !"—".equals(v)) {
                        cur.bugId = v;
                    }
                }
                section = null;
                continue;
            }
            if (line.startsWith("- ") && line.contains("：")) {
                section = null;
                continue;
            }
            if (section != null) {
                String item = line.replaceFirst("^\\d+[.、]\\s*", "").replaceFirst("^-\\s*", "").trim();
                if (item.length() == 0) {
                    continue;
                }
                if ("precondition".equals(section)) {
                    cur.precondition.add(item);
                } else if ("steps".equals(section)) {
                    cur.steps.add(item);
                } else if ("expected".equals(section)) {
                    cur.expected.add(item);
                }
            }
        }
        doc.parseNote = "Markdown 只读模式：已解析清单表与前置条件、步骤、预期、追溯；"
                + "如需标记执行与写回，请打开同名的 .testcases.json 文件。";
        return doc;
    }

    private static String valueAfterColon(String s) {
        int i = s.indexOf('：');
        if (i < 0) {
            i = s.indexOf(':');
        }
        if (i < 0 || i + 1 >= s.length()) {
            return "";
        }
        return s.substring(i + 1).trim();
    }

    private static String pick(List<String> cells, int idx) {
        if (idx < 0 || idx >= cells.size()) {
            return "";
        }
        return cells.get(idx).trim();
    }

    private static List<String> splitRow(String line) {
        String t = line.trim();
        if (t.startsWith("|")) {
            t = t.substring(1);
        }
        if (t.endsWith("|")) {
            t = t.substring(0, t.length() - 1);
        }
        List<String> cells = new ArrayList<String>();
        for (String c : t.split("\\|", -1)) {
            cells.add(c.trim());
        }
        return cells;
    }

    public void save() throws IOException {
        if (readOnly) {
            throw new IOException("当前文档为只读模式，无法回写");
        }
        List<Object> list = new ArrayList<Object>();
        for (TestCase c : cases) {
            list.add(c.toMap());
        }
        root.put("meta", meta);
        root.put("cases", list);
        Files.write(file.toPath(), Json.write(root).getBytes(StandardCharsets.UTF_8));
    }

    public String stringMeta(String key, String def) {
        Object v = meta.get(key);
        return v == null ? def : String.valueOf(v);
    }

    public int countByStatus(String status) {
        int n = 0;
        for (TestCase c : cases) {
            if (status.equals(c.status)) {
                n++;
            }
        }
        return n;
    }
}
