package com.cqie.testcase;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;

/**
 * 执行凭证：每条已标记用例写入 学号 + 设备指纹 + 签名（HMAC-SHA256），
 * 防止直接拷贝他人执行结果或手工改 JSON 冒充。
 * 签名覆盖：id|status|actual|executor|studentId|executedAt|deviceId|bugId。
 * 教师端校验脚本 req-review-suite/scripts/verify_execution.py 使用同一算法与密钥。
 */
public class ExecutionProof {

    /** 与 verify_execution.py 保持一致的签名密钥。 */
    private static final String KEY = "CQIE-EXEC-PROOF-2026-CQIE";

    private static final String DEVICE_ID = computeDeviceId();

    public static String deviceId() {
        return DEVICE_ID;
    }

    /** 签名覆盖的规范化字符串（字段顺序与校验脚本一致）。 */
    public static String canonical(TestCase c) {
        return c.id + "|" + c.status + "|" + c.actual + "|" + c.executor + "|" + c.studentId
                + "|" + c.executedAt + "|" + c.deviceId + "|" + c.bugId;
    }

    public static String sign(TestCase c) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(KEY.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            byte[] digest = mac.doFinal(canonical(c).getBytes(StandardCharsets.UTF_8));
            return hex(digest).substring(0, 32);
        } catch (Exception e) {
            return "";
        }
    }

    public static boolean verify(TestCase c) {
        if (c == null || c.signature == null || c.signature.length() == 0) {
            return false;
        }
        return c.signature.equalsIgnoreCase(sign(c));
    }

    /** 设备指纹：主机名 + 系统用户名 + 排序后的网卡 MAC，取 SHA-256 前 16 位。 */
    private static String computeDeviceId() {
        StringBuilder sb = new StringBuilder();
        try {
            sb.append(InetAddress.getLocalHost().getHostName());
        } catch (Exception ignore) {
            // 取不到主机名时用空串，不影响生成
        }
        sb.append('|').append(System.getProperty("user.name", ""));
        List<String> macs = new ArrayList<String>();
        try {
            Enumeration<NetworkInterface> nis = NetworkInterface.getNetworkInterfaces();
            while (nis != null && nis.hasMoreElements()) {
                NetworkInterface ni = nis.nextElement();
                byte[] mac = ni.getHardwareAddress();
                if (mac == null || mac.length == 0) {
                    continue;
                }
                StringBuilder m = new StringBuilder();
                for (byte b : mac) {
                    m.append(String.format("%02X", b));
                }
                macs.add(m.toString());
            }
        } catch (Exception ignore) {
            // 网卡信息不可用时仅用主机名与用户名
        }
        Collections.sort(macs);
        for (String m : macs) {
            sb.append('|').append(m);
        }
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            String h = hex(md.digest(sb.toString().getBytes(StandardCharsets.UTF_8)));
            String s = h.substring(0, 16).toUpperCase();
            return s.substring(0, 4) + "-" + s.substring(4, 8) + "-" + s.substring(8, 12) + "-" + s.substring(12, 16);
        } catch (Exception e) {
            return "0000-0000-0000-0000";
        }
    }

    private static String hex(byte[] bytes) {
        StringBuilder sb = new StringBuilder();
        for (byte b : bytes) {
            sb.append(String.format("%02x", b));
        }
        return sb.toString();
    }
}
