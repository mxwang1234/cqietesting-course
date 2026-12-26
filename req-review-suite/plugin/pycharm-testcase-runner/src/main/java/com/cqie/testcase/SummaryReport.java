package com.cqie.testcase;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 生成自包含 HTML 执行汇总报告（白底、内联 SVG 环形饼图 + 各模块条形图 + 明细表）：
 * 1) write/build：当前打开的单个用例文件；
 * 2) writeAll/buildAll：项目内所有 *.testcases.json 汇总（所有用例表 + 各文件 + 各模块）。
 */
public class SummaryReport {

    private static final String C_PASS = "#2DA44E";
    private static final String C_FAIL = "#CF222E";
    private static final String C_SKIP = "#E08A00";
    private static final String C_TODO = "#C9D1D9";
    private static final String C_TEXT = "#24292F";
    private static final String C_MUTED = "#57606A";
    private static final String C_BORDER = "#D0D7DE";
    private static final String C_BLUE = "#2563EB";

    private static class Mod {
        String name;
        int total;
        int pass;
        int fail;
        int skip;
        int todo;

        int done() {
            return pass + fail + skip;
        }
    }

    // ==================== 单个用例文件 ====================

    public static File write(TestCaseDocument doc) throws IOException {
        return write(doc, null);
    }

    /** 写入指定目录；outDir 为 null 时写到用例文件所在目录。 */
    public static File write(TestCaseDocument doc, File outDir) throws IOException {
        File dir = outDir;
        if (dir == null) {
            dir = doc.file != null && doc.file.getParentFile() != null
                    ? doc.file.getParentFile() : new File(System.getProperty("user.dir"));
        }
        if (!dir.exists()) {
            dir.mkdirs();
        }
        String base = doc.file == null ? "测试用例" : doc.file.getName();
        if (base.toLowerCase().endsWith(".json")) {
            base = base.substring(0, base.length() - 5);
        }
        File out = new File(dir, base + "-执行汇总.html");
        Files.write(out.toPath(), build(doc).getBytes(StandardCharsets.UTF_8));
        return out;
    }

    public static String build(TestCaseDocument doc) {
        int total = doc.cases.size();
        int pass = doc.countByStatus(TestCase.STATUS_PASS);
        int fail = doc.countByStatus(TestCase.STATUS_FAIL);
        int skip = doc.countByStatus(TestCase.STATUS_SKIP);
        int todo = doc.countByStatus(TestCase.STATUS_TODO);
        int done = pass + fail + skip;
        List<Mod> mods = collectModules(doc.cases);

        String fileName = doc.file == null ? "（内存）" : doc.file.getName();
        String time = new SimpleDateFormat("yyyy-MM-dd HH:mm").format(new Date());

        StringBuilder h = newPage("测试用例执行汇总");
        h.append("<h1>测试用例执行汇总</h1>");
        appendIdentity(h, doc.cases);
        h.append("<div class='sub'>用例文件：").append(esc(fileName)).append("　｜　生成时间：").append(time)
                .append("　｜　由 PyCharm 插件「测试用例执行器」生成</div>");

        h.append("<div class='cards'>");
        card(h, "用例总数", String.valueOf(total), C_TEXT);
        card(h, "通过", String.valueOf(pass), C_PASS);
        card(h, "未通过", String.valueOf(fail), C_FAIL);
        card(h, "跳过", String.valueOf(skip), C_SKIP);
        card(h, "未执行", String.valueOf(todo), C_MUTED);
        card(h, "完成率", pct(done, total), C_BLUE);
        card(h, "通过率", pct(pass, total), C_PASS);
        h.append("</div>");

        appendModuleOverview(h, mods);
        appendDistribution(h, pass, fail, skip, todo, mods);
        appendModuleBar(h, mods);
        h.append("<p class='sub' style='margin-top:24px;'>说明：完成率 =（通过+未通过+跳过）/ 总数；通过率 = 通过 / 总数；某模块全部用例已执行（无“未执行”）即标记为“已完成”。</p>");
        h.append("</div></body></html>");
        return h.toString();
    }

    // ==================== 项目内全部用例文件汇总 ====================

    public static File writeAll(List<TestCaseDocument> docs, File dir) throws IOException {
        if (!dir.exists()) {
            dir.mkdirs();
        }
        File out = new File(dir, "全部用例执行汇总.html");
        Files.write(out.toPath(), buildAll(docs).getBytes(StandardCharsets.UTF_8));
        return out;
    }

    public static String buildAll(List<TestCaseDocument> docs) {
        int total = 0;
        int pass = 0;
        int fail = 0;
        int skip = 0;
        int todo = 0;
        List<TestCase> allCases = new ArrayList<TestCase>();
        List<String> caseFiles = new ArrayList<String>();
        Map<String, int[]> perFile = new LinkedHashMap<String, int[]>();
        for (TestCaseDocument d : docs) {
            String fn = d.file == null ? "（内存）" : d.file.getName();
            int[] pf = new int[5];
            for (TestCase c : d.cases) {
                allCases.add(c);
                caseFiles.add(fn);
                pf[0]++;
                total++;
                if (TestCase.STATUS_PASS.equals(c.status)) {
                    pf[1]++;
                    pass++;
                } else if (TestCase.STATUS_FAIL.equals(c.status)) {
                    pf[2]++;
                    fail++;
                } else if (TestCase.STATUS_SKIP.equals(c.status)) {
                    pf[3]++;
                    skip++;
                } else {
                    pf[4]++;
                    todo++;
                }
            }
            perFile.put(fn, pf);
        }
        int done = pass + fail + skip;
        List<Mod> mods = collectModules(allCases);
        String time = new SimpleDateFormat("yyyy-MM-dd HH:mm").format(new Date());

        StringBuilder h = newPage("全部测试用例执行汇总");
        h.append("<h1>全部测试用例执行汇总</h1>");
        appendIdentity(h, allCases);
        h.append("<div class='sub'>汇总范围：项目内全部 *.testcases.json　｜　用例文件 ").append(docs.size()).append(" 个")
                .append("　｜　生成时间：").append(time)
                .append("　｜　由 PyCharm 插件「测试用例执行器」生成</div>");

        h.append("<div class='cards'>");
        card(h, "用例文件数", String.valueOf(docs.size()), C_BLUE);
        card(h, "用例总数", String.valueOf(total), C_TEXT);
        card(h, "通过", String.valueOf(pass), C_PASS);
        card(h, "未通过", String.valueOf(fail), C_FAIL);
        card(h, "跳过", String.valueOf(skip), C_SKIP);
        card(h, "未执行", String.valueOf(todo), C_MUTED);
        card(h, "完成率", pct(done, total), C_BLUE);
        card(h, "通过率", pct(pass, total), C_PASS);
        h.append("</div>");

        appendModuleOverview(h, mods);
        appendDistribution(h, pass, fail, skip, todo, mods);
        appendModuleBar(h, mods);
        appendFileModuleTable(h, docs);

        // 用例文件汇总表
        h.append("<h2>用例文件汇总</h2>");
        h.append("<table><tr><th>用例文件</th><th>用例数</th><th>通过</th><th>未通过</th><th>跳过</th><th>未执行</th><th>完成率</th><th>状态</th></tr>");
        for (Map.Entry<String, int[]> e : perFile.entrySet()) {
            int[] pf = e.getValue();
            int fDone = pf[1] + pf[2] + pf[3];
            h.append("<tr><td style='text-align:left;'>").append(esc(e.getKey())).append("</td>")
                    .append("<td>").append(pf[0]).append("</td>")
                    .append("<td style='color:").append(C_PASS).append(";'>").append(pf[1]).append("</td>")
                    .append("<td style='color:").append(C_FAIL).append(";'>").append(pf[2]).append("</td>")
                    .append("<td style='color:").append(C_SKIP).append(";'>").append(pf[3]).append("</td>")
                    .append("<td>").append(pf[4]).append("</td>")
                    .append("<td>").append(pct(fDone, pf[0])).append("</td>")
                    .append("<td>").append(stateBadge(pf[4], fDone)).append("</td></tr>");
        }
        h.append("</table>");

        // 失败用例清单表：仅展示未通过的用例
        List<TestCase> failCases = new ArrayList<TestCase>();
        List<String> failFiles = new ArrayList<String>();
        for (int i = 0; i < allCases.size(); i++) {
            if (TestCase.STATUS_FAIL.equals(allCases.get(i).status)) {
                failCases.add(allCases.get(i));
                failFiles.add(caseFiles.get(i));
            }
        }
        h.append("<h2>失败用例清单（共 ").append(failCases.size()).append(" 条）</h2>");
        h.append("<table><tr><th>用例文件</th><th>编号</th><th>标题</th><th>模块</th><th>优先级</th><th>执行情况</th><th>执行人</th><th>执行时间</th><th>缺陷编号</th></tr>");
        if (failCases.isEmpty()) {
            h.append("<tr><td colspan='9' style='color:").append(C_MUTED).append(";'>暂无未通过的用例</td></tr>");
        }
        for (int i = 0; i < failCases.size(); i++) {
            TestCase c = failCases.get(i);
            h.append("<tr><td style='text-align:left;'>").append(esc(failFiles.get(i))).append("</td>")
                    .append("<td>").append(esc(c.id)).append("</td>")
                    .append("<td style='text-align:left;'>").append(esc(c.title)).append("</td>")
                    .append("<td>").append(esc(c.module)).append("</td>")
                    .append("<td>").append(esc(c.priority)).append("</td>")
                    .append("<td style='color:").append(statusColor(c.status)).append(";font-weight:bold;'>")
                    .append(esc(c.status)).append("</td>")
                    .append("<td>").append(esc(c.executor.length() == 0 ? "—" : c.executor)).append("</td>")
                    .append("<td>").append(esc(c.executedAt.length() == 0 ? "—" : c.executedAt)).append("</td>")
                    .append("<td>").append(esc(c.bugId.length() == 0 ? "—" : c.bugId)).append("</td></tr>");
        }
        h.append("</table>");

        h.append("<p class='sub' style='margin-top:24px;'>说明：完成率 =（通过+未通过+跳过）/ 总数；通过率 = 通过 / 总数；某模块/文件全部用例已执行（无“未执行”）即标记为“已完成”。</p>");
        h.append("</div></body></html>");
        return h.toString();
    }

    // ==================== 公共片段 ====================

    /** 从已标记用例中按多数取执行人、学号、电脑设备指纹，作为报告抬头身份标识。 */
    private static String[] identityOf(List<TestCase> cases) {
        Map<String, Integer> executors = new LinkedHashMap<String, Integer>();
        Map<String, Integer> studentIds = new LinkedHashMap<String, Integer>();
        Map<String, Integer> devices = new LinkedHashMap<String, Integer>();
        for (TestCase c : cases) {
            if (TestCase.STATUS_TODO.equals(c.status)) {
                continue;
            }
            bump(executors, c.executor);
            bump(studentIds, c.studentId);
            bump(devices, c.deviceId);
        }
        return new String[]{top(executors), top(studentIds), top(devices)};
    }

    private static void bump(Map<String, Integer> map, String value) {
        if (value == null) {
            return;
        }
        String v = value.trim();
        if (v.length() == 0) {
            return;
        }
        Integer old = map.get(v);
        map.put(v, old == null ? 1 : old + 1);
    }

    private static String top(Map<String, Integer> map) {
        String best = "";
        int bestCount = 0;
        for (Map.Entry<String, Integer> e : map.entrySet()) {
            if (e.getValue() > bestCount) {
                best = e.getKey();
                bestCount = e.getValue();
            }
        }
        return best.length() == 0 ? "—" : best;
    }

    /** 报告标题下方最显眼的身份标识：执行人 + 学号 + 电脑设备指纹。 */
    private static void appendIdentity(StringBuilder h, List<TestCase> cases) {
        String[] id = identityOf(cases);
        h.append("<div class='who'>")
                .append("<span>执行人：<b>").append(esc(id[0])).append("</b></span>")
                .append("<span>学号：<b>").append(esc(id[1])).append("</b></span>")
                .append("<span>电脑设备：<b>").append(esc(id[2])).append("</b></span>")
                .append("</div>");
    }

    private static List<Mod> collectModules(List<TestCase> cases) {
        Map<String, Mod> map = new LinkedHashMap<String, Mod>();
        for (TestCase c : cases) {
            String name = c.module == null || c.module.trim().length() == 0 ? "未分模块" : c.module.trim();
            Mod m = map.get(name);
            if (m == null) {
                m = new Mod();
                m.name = name;
                map.put(name, m);
            }
            m.total++;
            if (TestCase.STATUS_PASS.equals(c.status)) {
                m.pass++;
            } else if (TestCase.STATUS_FAIL.equals(c.status)) {
                m.fail++;
            } else if (TestCase.STATUS_SKIP.equals(c.status)) {
                m.skip++;
            } else {
                m.todo++;
            }
        }
        return new ArrayList<Mod>(map.values());
    }

    private static StringBuilder newPage(String title) {
        StringBuilder h = new StringBuilder();
        h.append("<!DOCTYPE html><html lang='zh-CN'><head><meta charset='UTF-8'>");
        h.append("<title>").append(esc(title)).append("</title><style>");
        h.append("body{margin:0;padding:24px;background:#FFFFFF;color:").append(C_TEXT)
                .append(";font-family:'Microsoft YaHei','PingFang SC',sans-serif;font-size:15px;line-height:1.7;}");
        h.append(".wrap{max-width:1100px;margin:0 auto;}");
        h.append("h1{font-size:24px;margin:0 0 4px;}h2{font-size:18px;margin:28px 0 10px;padding-left:10px;border-left:4px solid ").append(C_BLUE).append(";}");
        h.append(".sub{color:").append(C_MUTED).append(";font-size:13px;margin-bottom:16px;}");
        h.append(".who{display:flex;flex-wrap:wrap;gap:12px 30px;align-items:center;margin:10px 0 8px;padding:10px 18px;background:#E8F1FF;border:1px solid #BFD7FF;border-left:6px solid ").append(C_BLUE).append(";border-radius:8px;font-size:19px;color:#1E3A8A;}");
        h.append(".who b{font-size:22px;color:#0B3B8C;}");
        h.append(".cards{display:flex;flex-wrap:wrap;gap:12px;margin:12px 0;}");
        h.append(".card{flex:1;min-width:120px;border:1px solid ").append(C_BORDER)
                .append(";border-radius:10px;padding:12px 16px;background:#FFFFFF;}");
        h.append(".card .k{font-size:13px;color:").append(C_MUTED).append(";}");
        h.append(".card .v{font-size:26px;font-weight:bold;}");
        h.append(".grid{display:flex;flex-wrap:wrap;gap:24px;align-items:flex-start;}");
        h.append(".panel{border:1px solid ").append(C_BORDER).append(";border-radius:10px;padding:16px;background:#FFFFFF;}");
        h.append("table{border-collapse:collapse;width:100%;font-size:14px;}");
        h.append("th,td{border:1px solid ").append(C_BORDER).append(";padding:6px 8px;text-align:center;}");
        h.append("th{background:#F0F1F3;font-weight:bold;}");
        h.append(".legend span{display:inline-block;margin-right:16px;font-size:13px;color:").append(C_MUTED).append(";}");
        h.append(".dot{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px;vertical-align:-1px;}");
        h.append(".badge{display:inline-block;padding:1px 9px;border-radius:10px;font-size:12px;font-weight:bold;color:#FFFFFF;}");
        h.append(".bar{display:inline-block;width:120px;height:10px;background:#EEF1F4;border-radius:5px;vertical-align:middle;margin-right:6px;overflow:hidden;}");
        h.append(".bar-in{height:10px;border-radius:5px;}");
        h.append("</style></head><body><div class='wrap'>");
        return h;
    }

    private static void appendDistribution(StringBuilder h, int pass, int fail, int skip, int todo, List<Mod> mods) {
        int total = pass + fail + skip + todo;
        int done = pass + fail + skip;
        h.append("<h2>执行状态分布</h2><div class='grid'>");
        h.append("<div class='panel'>").append(pieSvg(pass, fail, skip, todo)).append("</div>");
        h.append("<div class='panel' style='flex:1;min-width:240px;'><div class='legend'>");
        legend(h, C_PASS, "通过", pass, total);
        legend(h, C_FAIL, "未通过", fail, total);
        legend(h, C_SKIP, "跳过", skip, total);
        legend(h, C_TODO, "未执行", todo, total);
        h.append("</div>");
        h.append("<p style='margin-top:14px;'>整体进度：已执行 <b>").append(done).append("</b> / 共 <b>").append(total)
                .append("</b> 条，完成率 <b>").append(pct(done, total)).append("</b>；通过率 <b>").append(pct(pass, total)).append("</b>。</p>");
        int doneMods = 0;
        for (Mod m : mods) {
            if (m.total > 0 && m.todo == 0) {
                doneMods++;
            }
        }
        h.append("<p>模块完成情况：已完成 <b>").append(doneMods).append("</b> / 共 <b>").append(mods.size()).append("</b> 个模块。</p>");
        h.append("</div></div>");
    }

    private static void appendModuleBar(StringBuilder h, List<Mod> mods) {
        h.append("<h2>各模块完成情况（条形图）</h2><div class='panel'>");
        h.append(barSvg(mods));
        h.append("<div class='legend' style='margin-top:10px;'>");
        h.append("<span><i class='dot' style='background:").append(C_PASS).append(";'></i>通过</span>");
        h.append("<span><i class='dot' style='background:").append(C_FAIL).append(";'></i>未通过</span>");
        h.append("<span><i class='dot' style='background:").append(C_SKIP).append(";'></i>跳过</span>");
        h.append("<span><i class='dot' style='background:").append(C_TODO).append(";'></i>未执行</span>");
        h.append("</div></div>");
    }

    /** 模块完成情况总览：放在最上方，每个模块一行 + 进度条 + 状态，一眼看出各模块完成情况。 */
    private static void appendModuleOverview(StringBuilder h, List<Mod> mods) {
        h.append("<h2>模块完成情况总览</h2>");
        h.append("<table><tr><th>模块</th><th>总数</th><th>通过</th><th>未通过</th><th>跳过</th><th>未执行</th><th style='width:210px;'>完成率</th><th>状态</th></tr>");
        for (Mod m : mods) {
            int rate = m.total == 0 ? 0 : (int) Math.round(100.0 * m.done() / m.total);
            String barColor;
            if (m.todo == 0 && m.done() > 0) {
                barColor = C_PASS;
            } else if (m.done() == 0) {
                barColor = "#C9D1D9";
            } else {
                barColor = C_SKIP;
            }
            h.append("<tr><td style='text-align:left;font-weight:bold;'>").append(esc(m.name)).append("</td>")
                    .append("<td>").append(m.total).append("</td>")
                    .append("<td style='color:").append(C_PASS).append(";'>").append(m.pass).append("</td>")
                    .append("<td style='color:").append(C_FAIL).append(";'>").append(m.fail).append("</td>")
                    .append("<td style='color:").append(C_SKIP).append(";'>").append(m.skip).append("</td>")
                    .append("<td>").append(m.todo).append("</td>")
                    .append("<td><div class='bar'><div class='bar-in' style='width:").append(rate).append("%;background:")
                    .append(barColor).append(";'></div></div> ").append(rate).append("%</td>")
                    .append("<td>").append(stateBadge(m.todo, m.done())).append("</td></tr>");
        }
        h.append("</table>");
    }

    /** 全部汇总用：每个用例文件 × 模块 的明细表，看清哪个文件的哪个模块完成到哪一步。 */
    private static void appendFileModuleTable(StringBuilder h, List<TestCaseDocument> docs) {
        h.append("<h2>各用例文件 · 模块明细</h2>");
        h.append("<table><tr><th>用例文件</th><th>模块</th><th>总数</th><th>通过</th><th>未通过</th><th>跳过</th><th>未执行</th><th>完成率</th><th>状态</th></tr>");
        for (TestCaseDocument d : docs) {
            String fn = d.file == null ? "（内存）" : d.file.getName();
            for (Mod m : collectModules(d.cases)) {
                h.append("<tr><td style='text-align:left;'>").append(esc(fn)).append("</td>")
                        .append("<td style='text-align:left;'>").append(esc(m.name)).append("</td>")
                        .append("<td>").append(m.total).append("</td>")
                        .append("<td style='color:").append(C_PASS).append(";'>").append(m.pass).append("</td>")
                        .append("<td style='color:").append(C_FAIL).append(";'>").append(m.fail).append("</td>")
                        .append("<td style='color:").append(C_SKIP).append(";'>").append(m.skip).append("</td>")
                        .append("<td>").append(m.todo).append("</td>")
                        .append("<td>").append(pct(m.done(), m.total)).append("</td>")
                        .append("<td>").append(stateBadge(m.todo, m.done())).append("</td></tr>");
            }
        }
        h.append("</table>");
    }

    private static String stateBadge(int todo, int done) {
        String state;
        String color;
        if (todo == 0 && done > 0) {
            state = "已完成";
            color = C_PASS;
        } else if (done == 0) {
            state = "未开始";
            color = "#8B949E";
        } else {
            state = "进行中";
            color = C_SKIP;
        }
        return "<span class='badge' style='background:" + color + ";'>" + state + "</span>";
    }

    private static String statusColor(String status) {
        if (TestCase.STATUS_PASS.equals(status)) {
            return C_PASS;
        }
        if (TestCase.STATUS_FAIL.equals(status)) {
            return C_FAIL;
        }
        if (TestCase.STATUS_SKIP.equals(status)) {
            return C_SKIP;
        }
        return C_MUTED;
    }

    private static void card(StringBuilder h, String k, String v, String color) {
        h.append("<div class='card'><div class='k'>").append(k).append("</div><div class='v' style='color:")
                .append(color).append(";'>").append(v).append("</div></div>");
    }

    private static void legend(StringBuilder h, String color, String label, int n, int total) {
        h.append("<div><span><i class='dot' style='background:").append(color).append(";'></i>")
                .append(label).append("：<b>").append(n).append("</b> 条（").append(pct(n, total)).append("）</span></div>");
    }

    private static String pct(int a, int total) {
        if (total <= 0) {
            return "0%";
        }
        return String.format("%.1f%%", 100.0 * a / total);
    }

    private static String f(double v) {
        return String.format("%.1f", v);
    }

    /** 环形饼图（内联 SVG）。 */
    private static String pieSvg(int pass, int fail, int skip, int todo) {
        int total = pass + fail + skip + todo;
        String[] colors = {C_PASS, C_FAIL, C_SKIP, C_TODO};
        int[] vals = {pass, fail, skip, todo};
        double cx = 160, cy = 160, r = 120;
        StringBuilder sb = new StringBuilder();
        sb.append("<svg viewBox='0 0 320 320' width='300' height='300' xmlns='http://www.w3.org/2000/svg'>");
        if (total == 0) {
            sb.append("<circle cx='160' cy='160' r='120' fill='").append(C_TODO).append("'/>");
        } else {
            boolean single = false;
            for (int i = 0; i < vals.length; i++) {
                if (vals[i] == total) {
                    sb.append("<circle cx='160' cy='160' r='120' fill='").append(colors[i]).append("'/>");
                    single = true;
                }
            }
            if (!single) {
                double angle = 0;
                for (int i = 0; i < vals.length; i++) {
                    if (vals[i] == 0) {
                        continue;
                    }
                    double sweep = 360.0 * vals[i] / total;
                    double a1 = Math.toRadians(angle);
                    double a2 = Math.toRadians(angle + sweep);
                    double x1 = cx + r * Math.sin(a1);
                    double y1 = cy - r * Math.cos(a1);
                    double x2 = cx + r * Math.sin(a2);
                    double y2 = cy - r * Math.cos(a2);
                    int large = sweep > 180 ? 1 : 0;
                    sb.append("<path d='M ").append(f(cx)).append(" ").append(f(cy))
                            .append(" L ").append(f(x1)).append(" ").append(f(y1))
                            .append(" A 120 120 0 ").append(large).append(" 1 ")
                            .append(f(x2)).append(" ").append(f(y2))
                            .append(" Z' fill='").append(colors[i]).append("' stroke='#FFFFFF' stroke-width='2'/>");
                    angle += sweep;
                }
            }
        }
        sb.append("<circle cx='160' cy='160' r='68' fill='#FFFFFF'/>");
        sb.append("<text x='160' y='156' text-anchor='middle' font-size='28' font-weight='bold' fill='").append(C_TEXT).append("'>")
                .append(total).append("</text>");
        sb.append("<text x='160' y='180' text-anchor='middle' font-size='13' fill='").append(C_MUTED).append("'>用例总数</text>");
        sb.append("</svg>");
        return sb.toString();
    }

    /** 各模块堆叠条形图（内联 SVG）。 */
    private static String barSvg(List<Mod> mods) {
        int labelW = 150;
        int barW = 520;
        int rightPad = 110;
        int rowH = 44;
        int w = labelW + barW + rightPad;
        int h = 14 + mods.size() * rowH;
        int maxTotal = 0;
        for (Mod m : mods) {
            maxTotal = Math.max(maxTotal, m.total);
        }
        String[] colors = {C_PASS, C_FAIL, C_SKIP, C_TODO};
        StringBuilder sb = new StringBuilder();
        sb.append("<svg viewBox='0 0 ").append(w).append(" ").append(h)
                .append("' width='100%' style='max-width:860px' xmlns='http://www.w3.org/2000/svg'>");
        int y = 10;
        for (Mod m : mods) {
            sb.append("<text x='4' y='").append(y + 20).append("' font-size='13' fill='").append(C_TEXT).append("'>")
                    .append(esc(shorten(m.name, 11))).append("</text>");
            int totalW = maxTotal == 0 ? 0 : (int) Math.round((double) barW * m.total / maxTotal);
            int x = labelW;
            int[] vals = {m.pass, m.fail, m.skip, m.todo};
            for (int i = 0; i < vals.length; i++) {
                if (vals[i] == 0 || m.total == 0) {
                    continue;
                }
                int sw = (int) Math.round((double) totalW * vals[i] / m.total);
                if (i == vals.length - 1) {
                    sw = Math.max(sw, labelW + totalW - x);
                }
                if (sw > 0) {
                    sb.append("<rect x='").append(x).append("' y='").append(y + 7)
                            .append("' width='").append(sw).append("' height='18' fill='").append(colors[i]).append("'/>");
                    x += sw;
                }
            }
            int p = m.total == 0 ? 0 : (int) Math.round(100.0 * m.done() / m.total);
            sb.append("<text x='").append(labelW + totalW + 8).append("' y='").append(y + 20)
                    .append("' font-size='12' fill='").append(C_MUTED).append("'>")
                    .append(m.done()).append("/").append(m.total).append("（").append(p).append("%）</text>");
            y += rowH;
        }
        sb.append("</svg>");
        return sb.toString();
    }

    private static String shorten(String s, int max) {
        return s.length() <= max ? s : s.substring(0, max) + "…";
    }

    private static String esc(String s) {
        if (s == null) {
            return "";
        }
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;");
    }
}
