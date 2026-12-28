package com.cqie.testcase;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 用例模型，字段与 skills/testcase-generation/references/用例文档格式.md 一一对应。
 */
public class TestCase {

    public static final String STATUS_TODO = "未执行";
    public static final String STATUS_PASS = "通过";
    public static final String STATUS_FAIL = "未通过";
    public static final String STATUS_SKIP = "跳过";

    public String id = "";
    public String title = "";
    public String module = "";
    public String priority = "P1";
    public String type = "功能";
    public List<String> precondition = new ArrayList<String>();
    public List<String> steps = new ArrayList<String>();
    public List<String> expected = new ArrayList<String>();
    public String trace = "";
    public String status = STATUS_TODO;
    public String actual = "";
    public String executor = "";
    public String studentId = "";
    public String executedAt = "";
    public String deviceId = "";
    public String signature = "";
    public String bugId = "";

    /** 原始 JSON 中的未知字段，保存时原样写回，避免破坏用户自定义内容。 */
    public Map<String, Object> extras = new LinkedHashMap<String, Object>();

    private static final String[] KNOWN = {
            "id", "title", "module", "priority", "type", "precondition", "steps", "expected",
            "trace", "status", "actual", "executor", "studentId", "executedAt", "deviceId", "signature", "bugId"
    };

    @SuppressWarnings("unchecked")
    public static TestCase fromMap(Map<String, Object> map) {
        TestCase c = new TestCase();
        c.id = str(map.get("id"));
        c.title = str(map.get("title"));
        c.module = str(map.get("module"));
        c.priority = map.get("priority") == null ? "P1" : str(map.get("priority"));
        c.type = map.get("type") == null ? "功能" : str(map.get("type"));
        c.precondition = strList(map.get("precondition"));
        c.steps = strList(map.get("steps"));
        c.expected = strList(map.get("expected"));
        c.trace = str(map.get("trace"));
        c.status = map.get("status") == null ? STATUS_TODO : str(map.get("status"));
        c.actual = str(map.get("actual"));
        c.executor = str(map.get("executor"));
        c.studentId = str(map.get("studentId"));
        c.executedAt = str(map.get("executedAt"));
        c.deviceId = str(map.get("deviceId"));
        c.signature = str(map.get("signature"));
        c.bugId = str(map.get("bugId"));
        for (Map.Entry<String, Object> e : map.entrySet()) {
            if (!isKnown(e.getKey())) {
                c.extras.put(e.getKey(), e.getValue());
            }
        }
        return c;
    }

    private static boolean isKnown(String key) {
        for (String k : KNOWN) {
            if (k.equals(key)) {
                return true;
            }
        }
        return false;
    }

    public Map<String, Object> toMap() {
        Map<String, Object> m = new LinkedHashMap<String, Object>();
        m.put("id", id);
        m.put("title", title);
        m.put("module", module);
        m.put("priority", priority);
        m.put("type", type);
        m.put("precondition", new ArrayList<String>(precondition));
        m.put("steps", new ArrayList<String>(steps));
        m.put("expected", new ArrayList<String>(expected));
        m.put("trace", trace);
        m.put("status", status);
        m.put("actual", actual);
        m.put("executor", executor);
        m.put("studentId", studentId);
        m.put("executedAt", executedAt);
        m.put("deviceId", deviceId);
        m.put("signature", signature);
        m.put("bugId", bugId);
        for (Map.Entry<String, Object> e : extras.entrySet()) {
            if (!m.containsKey(e.getKey())) {
                m.put(e.getKey(), e.getValue());
            }
        }
        return m;
    }

    private static String str(Object o) {
        return o == null ? "" : String.valueOf(o);
    }

    private static List<String> strList(Object o) {
        List<String> out = new ArrayList<String>();
        if (o instanceof List) {
            for (Object item : (List<?>) o) {
                if (item != null) {
                    out.add(String.valueOf(item));
                }
            }
        } else if (o != null && String.valueOf(o).trim().length() > 0) {
            out.add(String.valueOf(o));
        }
        return out;
    }

    public boolean isFailed() {
        return STATUS_FAIL.equals(status);
    }
}
