package com.cqie.testcase;

import com.intellij.notification.NotificationGroupManager;
import com.intellij.notification.NotificationType;
import com.intellij.openapi.application.ApplicationManager;
import com.intellij.openapi.fileChooser.FileChooser;
import com.intellij.openapi.fileChooser.FileChooserDescriptor;
import com.intellij.openapi.fileChooser.FileChooserDescriptorFactory;
import com.intellij.openapi.project.Project;
import com.intellij.openapi.vfs.VirtualFile;

import javax.swing.BorderFactory;
import javax.swing.JButton;
import javax.swing.JComponent;
import javax.swing.JEditorPane;
import javax.swing.JLabel;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JSplitPane;
import javax.swing.JTable;
import javax.swing.JTextField;
import javax.swing.ListSelectionModel;
import javax.swing.table.DefaultTableCellRenderer;
import javax.swing.table.TableColumn;
import java.awt.BorderLayout;
import java.awt.Color;
import java.awt.Component;
import java.awt.FlowLayout;
import java.awt.GridLayout;
import java.io.File;
import java.io.IOException;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.List;

/**
 * 用例执行面板：表格 + 明细 + 标记按钮 + 禅道提单。
 */
public class TestCasePanel extends JPanel {

    private static final Color BG_PASS = new Color(0xE6F4EA);
    private static final Color FG_PASS = new Color(0x1A7F37);
    private static final Color BG_FAIL = new Color(0xFFEBE9);
    private static final Color FG_FAIL = new Color(0xCF222E);
    private static final Color BG_SKIP = new Color(0xE8E8E8);
    private static final Color FG_SKIP = new Color(0x57606A);
    private static final Color BG_TODO = Color.WHITE;

    private final Project project;
    private final TestCaseService service;
    private final TestCaseTableModel model = new TestCaseTableModel();
    private final JTable table = new JTable(model);
    private final JEditorPane detail = new JEditorPane();
    private final JLabel fileLabel = new JLabel("未加载用例文件");
    private final JLabel statLabel = new JLabel("");
    private final Runnable refreshHook = new Runnable() {
        @Override
        public void run() {
            refresh();
        }
    };

    public TestCasePanel(Project project) {
        super(new BorderLayout(6, 6));
        this.project = project;
        this.service = TestCaseService.getInstance(project);
        setBorder(BorderFactory.createEmptyBorder(6, 6, 6, 6));

        add(buildToolbar(), BorderLayout.NORTH);
        add(buildCenter(), BorderLayout.CENTER);

        table.setRowHeight(24);
        table.setAutoResizeMode(JTable.AUTO_RESIZE_OFF);
        table.setSelectionMode(ListSelectionModel.SINGLE_SELECTION);
        int[] widths = {120, 340, 64, 64, 96, 280, 110};
        for (int i = 0; i < widths.length && i < table.getColumnCount(); i++) {
            TableColumn col = table.getColumnModel().getColumn(i);
            col.setPreferredWidth(widths[i]);
        }
        table.setDefaultRenderer(Object.class, new RowRenderer(model));
        table.getSelectionModel().addListSelectionListener(e -> {
            if (!e.getValueIsAdjusting()) {
                showDetail();
            }
        });

        model.onEdited = new Runnable() {
            @Override
            public void run() {
                persistQuietly();
            }
        };

        service.addListener(refreshHook);
        refresh();
    }

    private JComponent buildToolbar() {
        JPanel bar = new JPanel(new FlowLayout(FlowLayout.LEFT, 6, 2));
        bar.add(button("打开用例文件", new Runnable() {
            @Override
            public void run() {
                openFile();
            }
        }));
        bar.add(button("刷新", new Runnable() {
            @Override
            public void run() {
                reloadCurrent();
            }
        }));
        bar.add(button("标记通过", new Runnable() {
            @Override
            public void run() {
                mark(TestCase.STATUS_PASS);
            }
        }));
        bar.add(button("标记未通过", new Runnable() {
            @Override
            public void run() {
                mark(TestCase.STATUS_FAIL);
            }
        }));
        bar.add(button("标记跳过", new Runnable() {
            @Override
            public void run() {
                mark(TestCase.STATUS_SKIP);
            }
        }));
        bar.add(button("重置状态", new Runnable() {
            @Override
            public void run() {
                mark(TestCase.STATUS_TODO);
            }
        }));
        bar.add(button("提交禅道缺陷", new Runnable() {
            @Override
            public void run() {
                submitBug();
            }
        }));
        bar.add(button("测试连接", new Runnable() {
            @Override
            public void run() {
                testConnection();
            }
        }));

        JPanel wrap = new JPanel(new BorderLayout(6, 2));
        wrap.add(bar, BorderLayout.NORTH);
        JPanel info = new JPanel(new BorderLayout(12, 0));
        info.add(fileLabel, BorderLayout.WEST);
        info.add(statLabel, BorderLayout.EAST);
        wrap.add(info, BorderLayout.SOUTH);
        return wrap;
    }

    private JComponent buildCenter() {
        JScrollPane tableScroll = new JScrollPane(table);
        tableScroll.setBorder(BorderFactory.createTitledBorder("用例清单"));

        detail.setContentType("text/html");
        detail.setEditable(false);
        detail.putClientProperty(JEditorPane.HONOR_DISPLAY_PROPERTIES, Boolean.TRUE);
        detail.setText("<html><body style='font-family:Microsoft YaHei;font-size:13px;'>"
                + "<p>选择一条用例查看前置条件、测试步骤与预期结果。</p></body></html>");
        JScrollPane detailScroll = new JScrollPane(detail);
        detailScroll.setBorder(BorderFactory.createTitledBorder("用例详情"));

        JSplitPane split = new JSplitPane(JSplitPane.VERTICAL_SPLIT, tableScroll, detailScroll);
        split.setResizeWeight(0.62);
        split.setDividerLocation(320);
        return split;
    }

    private JButton button(String text, final Runnable action) {
        JButton b = new JButton(text);
        b.addActionListener(e -> action.run());
        return b;
    }

    private void refresh() {
        int selected = table.getSelectedRow();
        TestCaseDocument doc = service.getDocument();
        model.setDocument(doc);
        if (doc == null) {
            fileLabel.setText("未加载用例文件（点击「打开用例文件」或直接打开 .testcases.json）");
            statLabel.setText("");
            detail.setText("<html><body style='font-family:Microsoft YaHei;font-size:13px;'>"
                    + "<p>未加载用例。请在项目中打开由 testcase-generation 生成的 .testcases.json。</p>"
                    + "</body></html>");
            return;
        }
        String name = doc.file == null ? "（内存）" : doc.file.getName();
        fileLabel.setText("文件：" + name + (doc.readOnly ? "（只读：" + doc.parseNote + "）" : ""));
        statLabel.setText(String.format("共 %d 条 ｜ 通过 %d ｜ 未通过 %d ｜ 跳过 %d ｜ 未执行 %d",
                doc.cases.size(),
                doc.countByStatus(TestCase.STATUS_PASS),
                doc.countByStatus(TestCase.STATUS_FAIL),
                doc.countByStatus(TestCase.STATUS_SKIP),
                doc.countByStatus(TestCase.STATUS_TODO)));
        if (doc.cases.size() > 0) {
            int idx = selected >= 0 && selected < doc.cases.size() ? selected : 0;
            table.setRowSelectionInterval(idx, idx);
        }
        showDetail();
    }

    private void reloadCurrent() {
        TestCaseDocument doc = service.getDocument();
        if (doc == null || doc.file == null) {
            info("当前没有已加载的用例文件");
            return;
        }
        try {
            service.load(doc.file);
        } catch (IOException ex) {
            error("重新加载失败：" + ex.getMessage());
        }
    }

    private void openFile() {
        FileChooserDescriptor d = FileChooserDescriptorFactory.createSingleFileDescriptor("json");
        d.setTitle("选择 .testcases.json 用例文件");
        d.setDescription("由 testcase-generation 技能生成的用例文件");
        VirtualFile[] files = FileChooser.chooseFiles(d, project, null);
        if (files.length == 0) {
            return;
        }
        loadFile(new File(files[0].getPath()));
    }

    private void loadFile(File file) {
        try {
            service.load(file);
            info("已加载用例文件：" + file.getName());
        } catch (IOException ex) {
            error("加载失败：" + ex.getMessage());
        }
    }

    private TestCase selectedCase() {
        int row = table.getSelectedRow();
        return model.getCase(row);
    }

    private void mark(String status) {
        TestCase c = selectedCase();
        if (c == null) {
            info("请先在表格中选择一条用例");
            return;
        }
        TestCaseDocument doc = service.getDocument();
        if (doc == null || doc.readOnly) {
            info("当前为只读模式（Markdown 兜底），请打开同名 .testcases.json 后再标记");
            return;
        }
        if (!TestCase.STATUS_TODO.equals(status)) {
            c.executor = System.getProperty("user.name", "");
            c.executedAt = new SimpleDateFormat("yyyy-MM-dd HH:mm").format(new Date());
        } else {
            c.executor = "";
            c.executedAt = "";
            c.actual = "";
        }
        c.status = status;
        persistQuietly();
        refresh();
        info(c.id + " 已标记为「" + status + "」");
    }

    private void persistQuietly() {
        try {
            service.save();
        } catch (IOException ex) {
            error("保存用例文件失败：" + ex.getMessage());
        }
    }

    private void showDetail() {
        TestCase c = selectedCase();
        if (c == null) {
            return;
        }
        StringBuilder sb = new StringBuilder();
        sb.append("<html><body style='font-family:Microsoft YaHei;font-size:13px;'>");
        sb.append("<b>").append(esc(c.id)).append("　").append(esc(c.title)).append("</b><br/>");
        sb.append("<span style='color:#57606A;'>优先级 ").append(esc(c.priority))
                .append(" ｜ 类型 ").append(esc(c.type))
                .append(" ｜ 模块 ").append(esc(c.module))
                .append(" ｜ 状态 ").append(esc(c.status))
                .append(" ｜ 追溯 ").append(esc(c.trace)).append("</span>");
        sb.append("<h4 style='margin:8px 0 2px;'>前置条件</h4>");
        sb.append(list(c.precondition, false));
        sb.append("<h4 style='margin:8px 0 2px;'>测试步骤</h4>");
        sb.append(list(c.steps, true));
        sb.append("<h4 style='margin:8px 0 2px;'>预期结果</h4>");
        sb.append(list(c.expected, false));
        sb.append("<h4 style='margin:8px 0 2px;'>执行情况</h4>");
        sb.append("<div>").append(esc(c.status))
                .append("　执行人：").append(esc(c.executor.length() == 0 ? "—" : c.executor))
                .append("　执行时间：").append(esc(c.executedAt.length() == 0 ? "—" : c.executedAt))
                .append("　缺陷编号：").append(esc(c.bugId.length() == 0 ? "—" : c.bugId))
                .append("</div>");
        sb.append("<h4 style='margin:8px 0 2px;'>执行结果（实际）</h4>");
        sb.append("<div>").append(esc(c.actual.length() == 0 ? "—" : c.actual)).append("</div>");
        sb.append("</body></html>");
        detail.setText(sb.toString());
        detail.setCaretPosition(0);
    }

    private String list(List<String> items, boolean ordered) {
        String tag = ordered ? "ol" : "ul";
        if (items == null || items.isEmpty()) {
            return "<div style='color:#57606A;'>—</div>";
        }
        StringBuilder sb = new StringBuilder("<" + tag + ">");
        for (String item : items) {
            sb.append("<li>").append(esc(item)).append("</li>");
        }
        sb.append("</" + tag + ">");
        return sb.toString();
    }

    private void submitBug() {
        final TestCase c = selectedCase();
        if (c == null) {
            info("请先在表格中选择一条用例");
            return;
        }
        final ZenTaoSettings settings = ZenTaoSettings.getInstance();
        if (settings == null || !settings.isConfigured()) {
            info("禅道未配置。" + (settings == null ? "" : settings.missingHint())
                    + " 请到 Settings → 测试用例执行与禅道 填写。");
            return;
        }
        final ZenTaoSettings.State st = settings.getState();
        JTextField titleField = new JTextField("【" + c.id + "】" + c.title + " 执行未通过", 56);
        JTextField sevField = new JTextField(st.defaultSeverity, 4);
        JTextField priField = new JTextField(st.defaultPriority, 4);
        JPanel p = new JPanel(new GridLayout(0, 1, 4, 4));
        p.add(new JLabel("缺陷标题"));
        p.add(titleField);
        p.add(new JLabel("严重程度（1 致命 / 2 严重 / 3 一般 / 4 建议）"));
        p.add(sevField);
        p.add(new JLabel("优先级（1 最高 / 2 高 / 3 中 / 4 低）"));
        p.add(priField);
        p.add(new JLabel("缺陷内容将自动带上前置条件、步骤、预期与实际结果"));
        int r = JOptionPane.showConfirmDialog(this, p, "提交禅道缺陷 - " + c.id,
                JOptionPane.OK_CANCEL_OPTION, JOptionPane.PLAIN_MESSAGE);
        if (r != JOptionPane.OK_OPTION) {
            return;
        }
        final String title = titleField.getText().trim();
        if (title.length() == 0) {
            info("缺陷标题不能为空");
            return;
        }
        final int severity = parseInt(sevField.getText(), 3);
        final int pri = parseInt(priField.getText(), 3);
        final String steps = buildBugContent(c);

        ApplicationManager.getApplication().executeOnPooledThread(new Runnable() {
            @Override
            public void run() {
                try {
                    final String bugId = ZenTaoClient.createBug(st, title, severity, pri, steps);
                    ApplicationManager.getApplication().invokeLater(new Runnable() {
                        @Override
                        public void run() {
                            c.bugId = bugId;
                            persistQuietly();
                            refresh();
                            info("已提交禅道缺陷：" + bugId);
                        }
                    });
                } catch (final IOException ex) {
                    ApplicationManager.getApplication().invokeLater(new Runnable() {
                        @Override
                        public void run() {
                            error("提交禅道失败：" + ex.getMessage());
                        }
                    });
                }
            }
        });
    }

    private void testConnection() {
        final ZenTaoSettings settings = ZenTaoSettings.getInstance();
        if (settings == null || !settings.isConfigured()) {
            info("禅道未配置。" + (settings == null ? "" : settings.missingHint()));
            return;
        }
        final ZenTaoSettings.State st = settings.getState();
        ApplicationManager.getApplication().executeOnPooledThread(new Runnable() {
            @Override
            public void run() {
                try {
                    String url = st.url.trim();
                    while (url.endsWith("/")) {
                        url = url.substring(0, url.length() - 1);
                    }
                    final String token = ZenTaoClient.login(url, st.account, st.password);
                    ApplicationManager.getApplication().invokeLater(new Runnable() {
                        @Override
                        public void run() {
                            info("连接成功，已获取 token（长度 " + token.length() + "）");
                        }
                    });
                } catch (final IOException ex) {
                    ApplicationManager.getApplication().invokeLater(new Runnable() {
                        @Override
                        public void run() {
                            error("连接失败：" + ex.getMessage());
                        }
                    });
                }
            }
        });
    }

    private String buildBugContent(TestCase c) {
        StringBuilder sb = new StringBuilder();
        sb.append("【用例编号】").append(c.id).append("\n");
        sb.append("【用例标题】").append(c.title).append("\n");
        sb.append("【优先级】").append(c.priority).append("　【类型】").append(c.type).append("\n");
        sb.append("【追溯需求】").append(c.trace).append("\n\n");
        sb.append("【前置条件】\n");
        appendList(sb, c.precondition, false);
        sb.append("\n【复现步骤】\n");
        appendList(sb, c.steps, true);
        sb.append("\n【预期结果】\n");
        appendList(sb, c.expected, false);
        sb.append("\n【实际结果】\n");
        sb.append(c.actual.length() == 0 ? "（未填写）" : c.actual).append("\n");
        return sb.toString();
    }

    private void appendList(StringBuilder sb, List<String> items, boolean ordered) {
        if (items == null || items.isEmpty()) {
            sb.append("-\n");
            return;
        }
        int i = 1;
        for (String s : items) {
            sb.append(ordered ? (i++ + ". ") : "- ").append(s).append("\n");
        }
    }

    private int parseInt(String s, int def) {
        try {
            int v = Integer.parseInt(s.trim());
            return v >= 1 && v <= 4 ? v : def;
        } catch (Exception e) {
            return def;
        }
    }

    private void info(String msg) {
        NotificationGroupManager.getInstance().getNotificationGroup("CQIE TestCase")
                .createNotification("测试用例执行器", msg, NotificationType.INFORMATION).notify(project);
    }

    private void error(String msg) {
        NotificationGroupManager.getInstance().getNotificationGroup("CQIE TestCase")
                .createNotification("测试用例执行器", msg, NotificationType.ERROR).notify(project);
    }

    private static String esc(String s) {
        if (s == null) {
            return "";
        }
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;");
    }

    /** 按执行状态给整行上色：通过绿、未通过红、跳过灰、未执行白。 */
    private static class RowRenderer extends DefaultTableCellRenderer {

        private final TestCaseTableModel model;

        RowRenderer(TestCaseTableModel model) {
            this.model = model;
        }

        @Override
        public Component getTableCellRendererComponent(JTable t, Object value, boolean isSelected,
                                                       boolean hasFocus, int row, int column) {
            Component comp = super.getTableCellRendererComponent(t, value, isSelected, hasFocus, row, column);
            if (isSelected) {
                comp.setBackground(t.getSelectionBackground());
                comp.setForeground(t.getSelectionForeground());
                return comp;
            }
            TestCase c = model.getCase(row);
            Color bg = BG_TODO;
            Color fg = t.getForeground();
            if (c != null) {
                if (TestCase.STATUS_PASS.equals(c.status)) {
                    bg = BG_PASS;
                    fg = FG_PASS;
                } else if (TestCase.STATUS_FAIL.equals(c.status)) {
                    bg = BG_FAIL;
                    fg = FG_FAIL;
                } else if (TestCase.STATUS_SKIP.equals(c.status)) {
                    bg = BG_SKIP;
                    fg = FG_SKIP;
                }
            }
            comp.setBackground(bg);
            comp.setForeground(fg);
            if (comp instanceof JLabel) {
                JLabel label = (JLabel) comp;
                label.setToolTipText(column == 1 ? model.getCase(row).title : null);
            }
            return comp;
        }
    }

    public void dispose() {
        service.removeListener(refreshHook);
    }
}
