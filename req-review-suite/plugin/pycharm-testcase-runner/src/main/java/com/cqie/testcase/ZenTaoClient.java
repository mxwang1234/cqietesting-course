package com.cqie.testcase;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 禅道 REST API 客户端（v1），零第三方依赖。
 * 登录：POST {base}/api.php/v1/tokens   {"account":"...","password":"..."} → {"token":"..."}
 * 上传附件：POST {base}/api.php/v1/files?uid=xxx  multipart 字段 imgFile
 * 提缺陷：POST {base}/api.php/v1/products/{productId}/bugs  Header Token: xxx，body 带 uid 关联附件
 */
public final class ZenTaoClient {

    private ZenTaoClient() {
    }

    public static String createBug(ZenTaoSettings.State st, String title, int severity, int pri, String steps,
                                   List<File> attachments) throws IOException {
        String base = normalize(st.url);
        String token = login(base, st.account, st.password);

        String uid = null;
        if (attachments != null && !attachments.isEmpty()) {
            uid = "zt" + System.currentTimeMillis() + (int) (Math.random() * 1000);
            for (File f : attachments) {
                uploadFile(base, token, f, uid);
            }
        }

        Map<String, Object> body = new LinkedHashMap<String, Object>();
        body.put("title", title);
        body.put("severity", Long.valueOf(severity));
        body.put("pri", Long.valueOf(pri));
        body.put("type", "codeerror");
        body.put("steps", plainTextToHtml(steps));
        body.put("openedBuild", "trunk");
        if (uid != null) {
            body.put("uid", uid);
        }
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
        String resp = post(normalize(base) + "/api.php/v1/tokens", Json.write(body), null);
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

    /** 上传单个附件（截图/视频），返回禅道文件 id；需与后续创建缺陷使用同一个 token。 */
    private static String uploadFile(String base, String token, File file, String uid) throws IOException {
        if (file == null || !file.isFile()) {
            throw new IOException("附件不存在：" + (file == null ? "" : file.getAbsolutePath()));
        }
        if (file.length() > 50L * 1024 * 1024) {
            throw new IOException("附件超过 50MB：" + file.getName());
        }
        String boundary = "----CqieTestCase" + System.currentTimeMillis();
        String url = base + "/api.php/v1/files?uid=" + uid;
        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(url).openConnection();
            conn.setRequestMethod("POST");
            conn.setConnectTimeout(8000);
            conn.setReadTimeout(120000);
            conn.setDoOutput(true);
            conn.setRequestProperty("Content-Type", "multipart/form-data; boundary=" + boundary);
            conn.setRequestProperty("Accept", "application/json");
            if (token != null) {
                conn.setRequestProperty("Token", token);
            }
            String fileName = file.getName().replace("\"", "");
            byte[] fileBytes = Files.readAllBytes(file.toPath());
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            String head = "--" + boundary + "\r\n"
                    + "Content-Disposition: form-data; name=\"imgFile\"; filename=\"" + fileName + "\"\r\n"
                    + "Content-Type: application/octet-stream\r\n\r\n";
            bos.write(head.getBytes(StandardCharsets.UTF_8));
            bos.write(fileBytes);
            bos.write(("\r\n--" + boundary + "--\r\n").getBytes(StandardCharsets.UTF_8));
            byte[] data = bos.toByteArray();
            conn.setFixedLengthStreamingMode(data.length);
            OutputStream out = conn.getOutputStream();
            try {
                out.write(data);
            } finally {
                out.close();
            }
            int code = conn.getResponseCode();
            InputStream in = code >= 400 ? conn.getErrorStream() : conn.getInputStream();
            String resp = readAll(in);
            if (code >= 400) {
                throw new IOException("附件上传失败 HTTP " + code + "：" + truncate(resp));
            }
            Object parsed = null;
            try {
                parsed = Json.parse(resp);
            } catch (IOException ignore) {
                // 非 JSON 响应在下面统一报错
            }
            if (parsed instanceof Map) {
                if (((Map<?, ?>) parsed).get("error") != null) {
                    throw new IOException("附件上传失败：" + truncate(resp));
                }
                Object id = ((Map<?, ?>) parsed).get("id");
                return id == null ? "" : String.valueOf(id);
            }
            throw new IOException("附件上传返回异常：" + truncate(resp));
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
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

    /** 规范化禅道地址：去掉结尾斜杠；若误填了页面地址（如 /zentao/my.html）则截到页面所在目录。 */
    private static String normalize(String url) {
        String u = url == null ? "" : url.trim();
        while (u.endsWith("/")) {
            u = u.substring(0, u.length() - 1);
        }
        int html = u.indexOf(".html");
        if (html > 0) {
            int slash = u.lastIndexOf('/', html);
            if (slash > 0) {
                u = u.substring(0, slash);
            }
        }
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

    /**
     * 把弹窗里的纯文本缺陷内容转成 HTML，保证禅道「重现步骤」按分段、有序/无序列表展示，
     * 而不是把换行折叠成一片文字。
     */
    private static String plainTextToHtml(String text) {
        if (text == null) {
            return "";
        }
        StringBuilder html = new StringBuilder();
        String list = "";
        String[] lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n", -1);
        for (String raw : lines) {
            String line = raw.trim();
            if (line.length() == 0) {
                if (list.length() > 0) {
                    html.append("</").append(list).append(">");
                    list = "";
                }
                continue;
            }
            boolean heading = line.matches("^【[^】]+】$");
            if (heading) {
                if (list.length() > 0) {
                    html.append("</").append(list).append(">");
                    list = "";
                }
                html.append("<p><strong>").append(escHtml(line)).append("</strong></p>");
                continue;
            }
            java.util.regex.Matcher ordered = java.util.regex.Pattern.compile("^(\\d+)[.、]\\s*(.*)$").matcher(line);
            if (ordered.matches()) {
                if (!"ol".equals(list)) {
                    if (list.length() > 0) {
                        html.append("</").append(list).append(">");
                    }
                    html.append("<ol>");
                    list = "ol";
                }
                html.append("<li>").append(escHtml(ordered.group(2))).append("</li>");
                continue;
            }
            if (line.startsWith("- ") || line.startsWith("• ") || line.startsWith("* ")) {
                if (!"ul".equals(list)) {
                    if (list.length() > 0) {
                        html.append("</").append(list).append(">");
                    }
                    html.append("<ul>");
                    list = "ul";
                }
                html.append("<li>").append(escHtml(line.substring(2).trim())).append("</li>");
                continue;
            }
            if (list.length() > 0) {
                html.append("</").append(list).append(">");
                list = "";
            }
            String escaped = escHtml(line).replaceAll("(【[^】]+】)", "<strong>$1</strong>");
            html.append("<p>").append(escaped).append("</p>");
        }
        if (list.length() > 0) {
            html.append("</").append(list).append(">");
        }
        return html.toString();
    }

    private static String escHtml(String s) {
        if (s == null) {
            return "";
        }
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;");
    }

    private static String truncate(String s) {
        if (s == null) {
            return "";
        }
        String t = s.replaceAll("\\s+", " ").trim();
        return t.length() > 300 ? t.substring(0, 300) + "…" : t;
    }
}
