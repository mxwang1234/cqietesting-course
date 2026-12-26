package com.cqie.testcase;

import java.io.IOException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 极简 JSON 解析与序列化，避免引入第三方依赖（插件需离线构建）。
 * 支持对象、数组、字符串、数值、布尔、null。
 */
public final class Json {

    private final String text;
    private int pos;

    private Json(String text) {
        this.text = text;
    }

    public static Object parse(String text) throws IOException {
        Json p = new Json(text);
        p.skipWs();
        Object v = p.readValue();
        p.skipWs();
        if (p.pos < p.text.length()) {
            throw new IOException("JSON 解析失败：位置 " + p.pos + " 存在多余字符");
        }
        return v;
    }

    private void skipWs() {
        while (pos < text.length()) {
            char c = text.charAt(pos);
            if (c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\uFEFF') {
                pos++;
            } else {
                break;
            }
        }
    }

    private Object readValue() throws IOException {
        skipWs();
        if (pos >= text.length()) {
            throw new IOException("JSON 意外结束");
        }
        char c = text.charAt(pos);
        if (c == '{') {
            return readObject();
        }
        if (c == '[') {
            return readArray();
        }
        if (c == '"') {
            return readString();
        }
        if (c == 't' || c == 'f' || c == 'n') {
            return readLiteral();
        }
        return readNumber();
    }

    private Map<String, Object> readObject() throws IOException {
        Map<String, Object> map = new LinkedHashMap<String, Object>();
        expect('{');
        skipWs();
        if (peek() == '}') {
            pos++;
            return map;
        }
        while (true) {
            skipWs();
            String key = readString();
            skipWs();
            expect(':');
            map.put(key, readValue());
            skipWs();
            char c = next();
            if (c == '}') {
                return map;
            }
            if (c != ',') {
                throw new IOException("JSON 对象缺少逗号，位置 " + pos);
            }
        }
    }

    private List<Object> readArray() throws IOException {
        List<Object> list = new ArrayList<Object>();
        expect('[');
        skipWs();
        if (peek() == ']') {
            pos++;
            return list;
        }
        while (true) {
            list.add(readValue());
            skipWs();
            char c = next();
            if (c == ']') {
                return list;
            }
            if (c != ',') {
                throw new IOException("JSON 数组缺少逗号，位置 " + pos);
            }
        }
    }

    private String readString() throws IOException {
        expect('"');
        StringBuilder sb = new StringBuilder();
        while (true) {
            if (pos >= text.length()) {
                throw new IOException("JSON 字符串未闭合");
            }
            char c = text.charAt(pos++);
            if (c == '"') {
                return sb.toString();
            }
            if (c == '\\') {
                if (pos >= text.length()) {
                    throw new IOException("JSON 转义不完整");
                }
                char e = text.charAt(pos++);
                if (e == '"') {
                    sb.append('"');
                } else if (e == '\\') {
                    sb.append('\\');
                } else if (e == '/') {
                    sb.append('/');
                } else if (e == 'b') {
                    sb.append('\b');
                } else if (e == 'f') {
                    sb.append('\f');
                } else if (e == 'n') {
                    sb.append('\n');
                } else if (e == 'r') {
                    sb.append('\r');
                } else if (e == 't') {
                    sb.append('\t');
                } else if (e == 'u') {
                    if (pos + 4 > text.length()) {
                        throw new IOException("JSON \\u 转义不完整");
                    }
                    sb.append((char) Integer.parseInt(text.substring(pos, pos + 4), 16));
                    pos += 4;
                } else {
                    throw new IOException("JSON 非法转义 \\" + e);
                }
            } else {
                sb.append(c);
            }
        }
    }

    private Object readLiteral() throws IOException {
        if (text.startsWith("true", pos)) {
            pos += 4;
            return Boolean.TRUE;
        }
        if (text.startsWith("false", pos)) {
            pos += 5;
            return Boolean.FALSE;
        }
        if (text.startsWith("null", pos)) {
            pos += 4;
            return null;
        }
        throw new IOException("JSON 非法字面量，位置 " + pos);
    }

    private Object readNumber() throws IOException {
        int start = pos;
        while (pos < text.length()) {
            char c = text.charAt(pos);
            if (c == '-' || c == '+' || c == '.' || c == 'e' || c == 'E' || (c >= '0' && c <= '9')) {
                pos++;
            } else {
                break;
            }
        }
        String num = text.substring(start, pos);
        if (num.isEmpty()) {
            throw new IOException("JSON 非法数值，位置 " + start);
        }
        if (num.indexOf('.') >= 0 || num.indexOf('e') >= 0 || num.indexOf('E') >= 0) {
            return Double.valueOf(num);
        }
        return Long.valueOf(num);
    }

    private char peek() throws IOException {
        if (pos >= text.length()) {
            throw new IOException("JSON 意外结束");
        }
        return text.charAt(pos);
    }

    private char next() throws IOException {
        char c = peek();
        pos++;
        return c;
    }

    private void expect(char c) throws IOException {
        skipWs();
        if (peek() != c) {
            throw new IOException("JSON 期望字符 '" + c + "'，位置 " + pos);
        }
        pos++;
    }

    public static String write(Object value) {
        StringBuilder sb = new StringBuilder();
        writeValue(sb, value, 0);
        return sb.toString();
    }

    private static void writeValue(StringBuilder sb, Object v, int indent) {
        if (v == null) {
            sb.append("null");
            return;
        }
        if (v instanceof String) {
            writeString(sb, (String) v);
            return;
        }
        if (v instanceof Boolean || v instanceof Long || v instanceof Integer || v instanceof Short) {
            sb.append(v.toString());
            return;
        }
        if (v instanceof Double || v instanceof Float) {
            double d = ((Number) v).doubleValue();
            if (d == Math.floor(d) && !Double.isInfinite(d)) {
                sb.append(Long.toString((long) d));
            } else {
                sb.append(Double.toString(d));
            }
            return;
        }
        if (v instanceof Number) {
            sb.append(v.toString());
            return;
        }
        if (v instanceof Map) {
            Map<?, ?> map = (Map<?, ?>) v;
            if (map.isEmpty()) {
                sb.append("{}");
                return;
            }
            sb.append("{\n");
            int i = 0;
            for (Map.Entry<?, ?> e : map.entrySet()) {
                pad(sb, indent + 1);
                writeString(sb, String.valueOf(e.getKey()));
                sb.append(": ");
                writeValue(sb, e.getValue(), indent + 1);
                if (++i < map.size()) {
                    sb.append(",");
                }
                sb.append("\n");
            }
            pad(sb, indent);
            sb.append("}");
            return;
        }
        if (v instanceof Iterable) {
            List<Object> items = new ArrayList<Object>();
            for (Object o : (Iterable<?>) v) {
                items.add(o);
            }
            if (items.isEmpty()) {
                sb.append("[]");
                return;
            }
            sb.append("[\n");
            for (int i = 0; i < items.size(); i++) {
                pad(sb, indent + 1);
                writeValue(sb, items.get(i), indent + 1);
                if (i < items.size() - 1) {
                    sb.append(",");
                }
                sb.append("\n");
            }
            pad(sb, indent);
            sb.append("]");
            return;
        }
        writeString(sb, String.valueOf(v));
    }

    private static void pad(StringBuilder sb, int indent) {
        for (int i = 0; i < indent; i++) {
            sb.append("  ");
        }
    }

    private static void writeString(StringBuilder sb, String s) {
        sb.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '"') {
                sb.append("\\\"");
            } else if (c == '\\') {
                sb.append("\\\\");
            } else if (c == '\n') {
                sb.append("\\n");
            } else if (c == '\r') {
                sb.append("\\r");
            } else if (c == '\t') {
                sb.append("\\t");
            } else if (c < 0x20) {
                sb.append(String.format("\\u%04x", (int) c));
            } else {
                sb.append(c);
            }
        }
        sb.append('"');
    }
}
