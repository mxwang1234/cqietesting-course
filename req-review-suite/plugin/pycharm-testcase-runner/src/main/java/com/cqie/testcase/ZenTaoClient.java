package com.cqie.testcase;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 禅道 REST API 客户端（v1），零第三方依赖。
 * 登录：POST {base}/api.php/v1/tokens   {"account":"...","password":"..."} → {"token":"..."}
 * 提缺陷：POST {base}/api.php/v1/products/{productId}/bugs  Header Token: xxx
 */
public final class ZenTaoClient {

    private ZenTaoClient() {
    }

    public static String createBug(ZenTaoSettings.State st, String title, int severity, int pri, String steps)
            throws IOException {
        String base = normalize(st.url);
        String token = login(base, st.account, st.password);

        Map<String, Object> body = new LinkedHashMap<String, Object>();
        body.put("title", title);
        body.put("severity", Long.valueOf(severity));
        body.put("pri", Long.valueOf(pri));
        body.put("type", "codeerror");
        body.put("steps", steps);
        if (st.productId != null && st.productId.trim().length() > 0) {
            body.put("product", toNumber(st.productId));
        }
        if (st.moduleId != null && st.moduleId.trim().length() > 0) {
            body.put("module", toNumber(st.moduleId));
        }

        String url = base + "/api.php/v1/products/" + st.productId.trim() + "/bugs";
        String resp = post(url, Json.write(body), token);
        Object parsed = Json.parse(resp);
        if (parsed instanceof Map) {
            Object id = ((Map<?, ?>) parsed).get("id");
            if (id != null) {
                return String.valueOf(id);
            }
        }
        return "已提交";
    }

    public static String login(String base, String account, String password) throws IOException {
        Map<String, Object> body = new LinkedHashMap<String, Object>();
        body.put("account", account);
        body.put("password", password);
        String resp = post(base + "/api.php/v1/tokens", Json.write(body), null);
        Object parsed;
        try {
            parsed = Json.parse(resp);
        } catch (IOException e) {
            throw new IOException("禅道返回内容不是 JSON，请检查地址是否正确："
                    + truncate(resp), e);
        }
        if (parsed instanceof Map) {
            Object token = ((Map<?, ?>) parsed).get("token");
            if (token != null && String.valueOf(token).length() > 0) {
                return String.valueOf(token);
            }
        }
        throw new IOException("禅道登录失败，未返回 token：" + truncate(resp));
    }

    private static String post(String url, String json, String token) throws IOException {
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(url).openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(8000);
            conn.setReadTimeout(20000);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "application/json; charset=UTF-8");
            conn.setRequestProperty("Accept", "application/json");
            if (token != null) {
                conn.setRequestProperty("Token", token);
            }
            byte[] data = json.getBytes(StandardCharsets.UTF_8);
            conn.setRequestProperty("Content-Length", String.valueOf(data.length));
            OutputStream out = conn.getOutputStream();
            try {
                out.write(data);
            } finally {
                out.close();
            }
            int code = conn.getResponseCode();
            InputStream in = code >= 400 ? conn.getErrorStream() : conn.getInputStream();
            String body = readAll(in);
            if (code >= 400) {
                throw new IOException("禅道接口返回 HTTP " + code + "：" + truncate(body));
            }
            return body;
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    private static String readAll(InputStream in) throws IOException {
        if (in == null) {
            return "";
        }
        ByteArrayOutputStream bos = new ByteArrayOutputStream();
        byte[] buf = new byte[4096];
        int n;
        while ((n = in.read(buf)) > 0) {
            bos.write(buf, 0, n);
        }
        in.close();
        return new String(bos.toByteArray(), StandardCharsets.UTF_8);
    }

    private static String normalize(String url) {
        String u = url == null ? "" : url.trim();
        while (u.endsWith("/")) {
            u = u.substring(0, u.length() - 1);
        }
        return u;
    }

    private static Object toNumber(String value) {
        String v = value.trim();
        try {
            return Long.valueOf(Long.parseLong(v));
        } catch (NumberFormatException e) {
            return v;
        }
    }

    private static String truncate(String s) {
        if (s == null) {
            return "";
        }
        String t = s.replaceAll("\\s+", " ").trim();
        return t.length() > 300 ? t.substring(0, 300) + "…" : t;
    }
}
