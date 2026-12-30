package com.cqie.testcase;

import com.intellij.ide.util.PropertiesComponent;
import com.intellij.notification.NotificationGroupManager;
import com.intellij.notification.NotificationType;
import com.intellij.openapi.application.ApplicationManager;
import com.intellij.openapi.fileChooser.FileChooser;
import com.intellij.openapi.fileChooser.FileChooserDescriptor;
import com.intellij.openapi.fileChooser.FileChooserDescriptorFactory;
import com.intellij.openapi.fileEditor.FileEditorManager;
import com.intellij.openapi.options.ShowSettingsUtil;
import com.intellij.openapi.project.Project;
import com.intellij.openapi.vfs.LocalFileSystem;
import com.intellij.openapi.vfs.VirtualFile;

import javax.swing.BorderFactory;
import javax.swing.BoxLayout;
import javax.swing.DefaultCellEditor;
import javax.swing.DefaultListCellRenderer;
import javax.swing.JButton;
import javax.swing.JCheckBox;
import javax.swing.JComboBox;
import javax.swing.JComponent;
import javax.swing.JDialog;
import javax.swing.JEditorPane;
import javax.swing.JLabel;
import javax.swing.JList;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JPasswordField;
import javax.swing.JScrollPane;
import javax.swing.JSplitPane;
import javax.swing.JTable;
import javax.swing.JTextArea;
import javax.swing.JTextField;
import javax.swing.ListSelectionModel;
import javax.swing.SwingConstants;
import javax.swing.SwingUtilities;
import javax.swing.WindowConstants;
import javax.swing.border.TitledBorder;
import javax.swing.plaf.basic.BasicComboBoxUI;
import javax.swing.plaf.basic.BasicScrollBarUI;
import javax.swing.plaf.basic.BasicSplitPaneDivider;
import javax.swing.plaf.basic.BasicSplitPaneUI;
import javax.swing.table.DefaultTableCellRenderer;
import javax.swing.table.TableCellRenderer;
import javax.swing.table.TableColumn;
import java.awt.BasicStroke;
import java.awt.BorderLayout;
import java.awt.Color;
import java.awt.Component;
import java.awt.Cursor;
import java.awt.Dialog;
import java.awt.Dimension;
import java.awt.FlowLayout;
import java.awt.Font;
import java.awt.FontMetrics;
import java.awt.Graphics;
import java.awt.Graphics2D;
import java.awt.GridLayout;
import java.awt.Rectangle;
import java.awt.RenderingHints;
import java.awt.Window;
import java.awt.event.FocusAdapter;
import java.awt.event.FocusEvent;
import java.awt.event.MouseAdapter;
import java.awt.event.MouseEvent;
import java.io.File;
import java.io.IOException;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

/**
 * 用例执行面板：白色背景（不跟随 IDE 暗色主题），
 * 顶部精简工具栏（打开/刷新/禅道配置/提交缺陷/测试连接），
 * 表格首列勾选、末列行内操作按钮（实心色块+白字），下方详情区把执行情况/执行结果放在最上面。
 */
public class TestCasePanel extends JPanel {

    // 统一浅色配色
    private static final Color C_BG = Color.WHITE;
    private static final Color C_TEXT = new Color(0x24292F);
    private static final Color C_MUTED = new Color(0x57606A);
    private static final Color C_BORDER = new Color(0xD0D7DE);
    private static final Color C_HEADER_BG = new Color(0xF0F1F3);
    private static final Color C_SEL_BG = new Color(0xDDEBFF);
    private static final Color C_ACCENT = new Color(0x0D6EFD);
    // 行状态底色 / 文字色
    private static final Color BG_PASS = new Color(0xE6F4EA);
    private static final Color FG_PASS = new Color(0x1A7F37);
    private static final Color BG_FAIL = new Color(0xFFEBE9);
    private static final Color FG_FAIL = new Color(0xCF222E);
    private static final Color BG_SKIP = new Color(0xFFF0DC);
    private static final Color FG_SKIP = new Color(0xC25E00);
    // 行内操作按钮：实心色块 + 白字
    private static final Color BTN_PASS = new Color(0x2DA44E);
    private static final Color BTN_PASS_ON = new Color(0x1A7F37);
    private static final Color BTN_FAIL = new Color(0xCF222E);
    private static final Color BTN_FAIL_ON = new Color(0xA40E26);
    private static final Color BTN_SKIP = new Color(0xE08A00);
    private static final Color BTN_SKIP_ON = new Color(0xB45309);
    private static final Color BTN_RESET = new Color(0x8B949E);
    // 顶部工具按钮 / 信息块
    private static final Color BTN_BLUE = new Color(0x2563EB);
    private static final Color BTN_BLUE_HOVER = new Color(0x1D4ED8);
    private static final Color INFO_BG = new Color(0xE8F1FF);
    private static final Color INFO_BORDER = new Color(0xBFD7FF);
    private static final Color INFO_FG = new Color(0x1E3A8A);

    private final Project project;
    private final TestCaseService service;
    private final TestCaseTableModel model = new TestCaseTableModel();
    private final ActionRenderer actionRenderer = new ActionRenderer(model);
    private final JLabel infoLabel = new JLabel("未加载用例文件");
    private final JTextField executorField = new JTextField(8);
    private final JTextField studentIdField = new JTextField(9);
    private final JTextField reportDirField = new JTextField(26);
    private final JComboBox<String> moduleBox = new JComboBox<String>(new String[]{"全部模块"});
    private String selectedModule = "全部模块";
    private boolean updatingModules = false;
    private String lastExecutor = "";
    private String lastStudentId = "";
    private final JTable table = new JTable(model) {
        @Override
        public String getToolTipText(MouseEvent e) {
            int row = rowAtPoint(e.getPoint());
            int col = columnAtPoint(e.getPoint());
            if (row < 0 || col < 0) {
                return null;
            }
            TestCase c = model.getCase(row);
            if (c == null) {
                return null;
            }
            if (col == TestCaseTableModel.COL_ACTION) {
                String hit = hitAction(row, col, e.getX(), e.getY());
                return hit == null ? null : tooltipFor(hit);
            }
            if (col == 2) {
                return c.id + "　" + c.title;
            }
            return null;
        }
    };
    private final JEditorPane detail = new JEditorPane();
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
        setBackground(C_BG);
        setOpaque(true);
        setBorder(BorderFactory.createEmptyBorder(6, 6, 6, 6));

        add(buildToolbar(), BorderLayout.NORTH);
        add(buildCenter(), BorderLayout.CENTER);

        table.setRowHeight(28);
        table.setAutoResizeMode(JTable.AUTO_RESIZE_OFF);
        table.setSelectionMode(ListSelectionModel.SINGLE_SELECTION);
        table.setBackground(C_BG);
        table.setForeground(C_TEXT);
        table.setGridColor(new Color(0xE1E4E8));
        table.setSelectionBackground(C_SEL_BG);
        table.setSelectionForeground(C_TEXT);
        table.setFillsViewportHeight(true);
        table.getTableHeader().setDefaultRenderer(new HeaderRenderer());
        table.getTableHeader().setBackground(C_HEADER_BG);
        table.getTableHeader().setForeground(C_TEXT);

        int[] widths = {44, 92, 220, 56, 52, 76, 96, 140, 76, 236};
        for (int i = 0; i < widths.length && i < table.getColumnCount(); i++) {
            TableColumn col = table.getColumnModel().getColumn(i);
            col.setPreferredWidth(widths[i]);
        }
        table.setDefaultRenderer(Object.class, new RowRenderer(model));
        table.setDefaultRenderer(Boolean.class, new CheckRenderer(model));
        table.getColumnModel().getColumn(TestCaseTableModel.COL_ACTION).setCellRenderer(actionRenderer);
        // 单元格编辑器固定白底深色字，避免跟随 IDE 暗色主题导致看不清
        JTextField editorField = new JTextField();
        editorField.setBackground(Color.WHITE);
        editorField.setForeground(C_TEXT);
        editorField.setCaretColor(C_TEXT);
        editorField.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        editorField.setBorder(BorderFactory.createLineBorder(C_ACCENT, 1));
        table.setDefaultEditor(Object.class, new DefaultCellEditor(editorField));

        // 表头第一列：自绘全选框（不用 IDE 主题的复选框，避免暗色图标看不清）
        table.getColumnModel().getColumn(TestCaseTableModel.COL_CHECK).setHeaderRenderer(
                new TableCellRenderer() {
                    @Override
                    public Component getTableCellRendererComponent(JTable t, Object value, boolean isSelected,
                                                                   boolean hasFocus, int row, int column) {
                        boolean all = model.getRowCount() > 0
                                && model.getCheckedCount() == model.getRowCount();
                        return new HeaderCheck(all);
                    }
                });
        table.getTableHeader().addMouseListener(new MouseAdapter() {
            @Override
            public void mouseClicked(MouseEvent e) {
                int col = table.getTableHeader().columnAtPoint(e.getPoint());
                if (col == TestCaseTableModel.COL_CHECK) {
                    model.setAllChecked(model.getCheckedCount() < model.getRowCount());
                    table.getTableHeader().repaint();
                }
            }
        });

        // 勾选列：点击自行切换（不用主题复选框编辑器）；行内操作列：通过 / 未通过 / 跳过 / 重置
        table.addMouseListener(new MouseAdapter() {
            @Override
            public void mousePressed(MouseEvent e) {
                int row = table.rowAtPoint(e.getPoint());
                int col = table.columnAtPoint(e.getPoint());
                if (row < 0) {
                    return;
                }
                if (col == TestCaseTableModel.COL_CHECK) {
                    model.setChecked(row, !model.isChecked(row));
                    table.getTableHeader().repaint();
                    return;
                }
                if (col != TestCaseTableModel.COL_ACTION) {
                    return;
                }
                String hit = hitAction(row, col, e.getX(), e.getY());
                if (hit == null) {
                    return;
                }
                if ("通过".equals(hit)) {
                    markRow(row, TestCase.STATUS_PASS);
                } else if ("未通过".equals(hit)) {
                    markRow(row, TestCase.STATUS_FAIL);
                } else if ("跳过".equals(hit)) {
                    markRow(row, TestCase.STATUS_SKIP);
                } else if ("重置".equals(hit)) {
                    markRow(row, TestCase.STATUS_TODO);
                }
            }
        });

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
        autoTestConnection();
    }

    private static TitledBorder titled(String title) {
        TitledBorder tb = BorderFactory.createTitledBorder(BorderFactory.createLineBorder(C_BORDER), title);
        tb.setTitleColor(C_TEXT);
        tb.setTitleFont(new Font("Microsoft YaHei", Font.BOLD, 12));
        return tb;
    }

    private static String tooltipFor(String hit) {
        if ("通过".equals(hit)) {
            return "标记为「通过」：整行亮绿色";
        }
        if ("未通过".equals(hit)) {
            return "标记为「未通过」：整行亮红色";
        }
        if ("跳过".equals(hit)) {
            return "标记为「跳过」：整行亮橙色";
        }
        return "重置为「未执行」";
    }

    /** 根据鼠标坐标找到行内操作列中被点中的按钮文字，没点中返回 null。 */
    private String hitAction(int row, int col, int x, int y) {
        Rectangle rect = table.getCellRect(row, col, false);
        int rx = x - rect.x;
        int ry = y - rect.y;
        for (int i = 0; i < ActionRenderer.LABELS.length; i++) {
            Rectangle b = ActionRenderer.rectAt(i, rect.width, rect.height);
            if (b.contains(rx, ry)) {
                return ActionRenderer.LABELS[i];
            }
        }
        return null;
    }

    /**
     * 顶部两行：
     * 第一行：「打开用例文件」蓝色按钮 + 带浅蓝底的文件/统计信息块；
     * 第二行：刷新、禅道配置、提交禅道缺陷、测试连接 蓝色按钮。
     */
    private JComponent buildToolbar() {
        JPanel wrap = new JPanel(new GridLayout(3, 1, 0, 4));
        wrap.setBackground(C_BG);

        JPanel row1 = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 3));
        row1.setBackground(C_BG);
        row1.add(blueButton("打开用例文件", new Runnable() {
            @Override
            public void run() {
                openFile();
            }
        }));
        JLabel sidLabel = new JLabel("学号：");
        sidLabel.setForeground(C_TEXT);
        sidLabel.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        row1.add(sidLabel);
        String savedSid = PropertiesComponent.getInstance(project).getValue("cqie.testcase.studentId", "");
        lastStudentId = savedSid;
        studentIdField.setText(savedSid);
        styleInput(studentIdField);
        studentIdField.setToolTipText("你的学号：标记执行结果前必须填写，会写入执行凭证并与提交文件夹「学号-姓名」核对");
        studentIdField.addActionListener(e -> onIdentityChanged());
        studentIdField.addFocusListener(new FocusAdapter() {
            @Override
            public void focusLost(FocusEvent e) {
                onIdentityChanged();
            }
        });
        row1.add(studentIdField);

        JLabel execLabel = new JLabel("执行人：");
        execLabel.setForeground(C_TEXT);
        execLabel.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        row1.add(execLabel);
        String savedExecutor = PropertiesComponent.getInstance(project)
                .getValue("cqie.testcase.executor", System.getProperty("user.name", ""));
        lastExecutor = savedExecutor;
        executorField.setText(savedExecutor);
        styleInput(executorField);
        executorField.setToolTipText("执行人姓名：标记用例时填入，修改后同步到本文件已标记的用例，并体现在汇总报告中");
        executorField.addActionListener(e -> onIdentityChanged());
        executorField.addFocusListener(new FocusAdapter() {
            @Override
            public void focusLost(FocusEvent e) {
                onIdentityChanged();
            }
        });
        row1.add(executorField);

        JLabel dirLabel = new JLabel("报告目录：");
        dirLabel.setForeground(C_TEXT);
        dirLabel.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        row1.add(dirLabel);
        String savedDir = PropertiesComponent.getInstance(project)
                .getValue("cqie.testcase.reportDir", defaultReportDir());
        reportDirField.setText(savedDir);
        styleInput(reportDirField);
        reportDirField.setToolTipText("汇总报告的输出文件夹（支持相对项目路径；留空则输出到用例文件所在目录）");
        reportDirField.addActionListener(e -> saveReportDir());
        reportDirField.addFocusListener(new FocusAdapter() {
            @Override
            public void focusLost(FocusEvent e) {
                saveReportDir();
            }
        });
        row1.add(reportDirField);

        JPanel row2 = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 3));
        row2.setBackground(C_BG);
        JLabel modLabel = new JLabel("业务模块：");
        modLabel.setForeground(C_TEXT);
        modLabel.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        row2.add(modLabel);
        styleWhiteCombo(moduleBox);
        moduleBox.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        moduleBox.setToolTipText("按业务模块筛选用例；选择「全部模块」显示全部");
        moduleBox.addActionListener(e -> {
            if (updatingModules) {
                return;
            }
            Object v = moduleBox.getSelectedItem();
            selectedModule = v == null ? "全部模块" : String.valueOf(v);
            refresh();
        });
        row2.add(moduleBox);
        row2.add(blueButton("刷新", new Runnable() {
            @Override
            public void run() {
                reloadCurrent();
            }
        }));
        row2.add(blueButton("汇总报告", new Runnable() {
            @Override
            public void run() {
                generateSummary();
            }
        }));
        row2.add(blueButton("全部汇总", new Runnable() {
            @Override
            public void run() {
                generateAllSummary();
            }
        }));
        row2.add(blueButton("禅道配置", new Runnable() {
            @Override
            public void run() {
                openZenTaoConfig();
            }
        }));
        row2.add(blueButton("提交禅道缺陷", new Runnable() {
            @Override
            public void run() {
                submitBug();
            }
        }));
        row2.add(blueButton("测试连接", new Runnable() {
            @Override
            public void run() {
                testConnection();
            }
        }));

        JPanel row3 = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 3));
        row3.setBackground(C_BG);
        infoLabel.setOpaque(true);
        infoLabel.setBackground(INFO_BG);
        infoLabel.setForeground(INFO_FG);
        infoLabel.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        infoLabel.setBorder(BorderFactory.createCompoundBorder(
                BorderFactory.createLineBorder(INFO_BORDER),
                BorderFactory.createEmptyBorder(5, 10, 5, 10)));
        row3.add(infoLabel);

        wrap.add(row1);
        wrap.add(row2);
        wrap.add(row3);
        return wrap;
    }

    /** 输入框统一样式：白底深色字 + 浅蓝边框。 */
    private static void styleInput(JTextField f) {
        f.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        f.setBackground(Color.WHITE);
        f.setForeground(C_TEXT);
        f.setCaretColor(C_TEXT);
        f.setBorder(BorderFactory.createCompoundBorder(
                BorderFactory.createLineBorder(INFO_BORDER),
                BorderFactory.createEmptyBorder(4, 6, 4, 6)));
    }

    private String defaultReportDir() {
        String base = project.getBasePath();
        return base == null ? "" : base;
    }

    private void saveReportDir() {
        PropertiesComponent.getInstance(project).setValue("cqie.testcase.reportDir", reportDirField.getText().trim());
    }

    /** 解析报告输出目录：填写框为空返回 null；相对路径按项目根目录解析；自动创建不存在的目录。 */
    private File resolveReportDir() {
        String text = reportDirField.getText().trim();
        if (text.length() == 0) {
            return null;
        }
        File dir = new File(text);
        if (!dir.isAbsolute()) {
            String base = project.getBasePath();
            dir = base == null ? dir : new File(base, text);
        }
        if (!dir.exists() && !dir.mkdirs()) {
            error("无法创建报告目录：" + dir.getAbsolutePath());
            return null;
        }
        return dir;
    }

    private JButton blueButton(String text, final Runnable action) {
        SolidButton b = new SolidButton(text);
        b.addActionListener(e -> action.run());
        return b;
    }

    /** 自绘蓝底白字按钮（不依赖 IDE 主题的按钮外观）。 */
    private static class SolidButton extends JButton {

        private final Color base;
        private final Color hover;

        SolidButton(String text) {
            this(text, BTN_BLUE, BTN_BLUE_HOVER);
        }

        SolidButton(String text, Color base, Color hover) {
            super(text);
            this.base = base;
            this.hover = hover;
            setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
            setForeground(Color.WHITE);
            setContentAreaFilled(false);
            setBorderPainted(false);
            setFocusPainted(false);
            setOpaque(false);
            setBorder(BorderFactory.createEmptyBorder(6, 14, 6, 14));
            setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
        }

        @Override
        protected void paintComponent(Graphics g) {
            Graphics2D g2 = (Graphics2D) g.create();
            g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g2.setColor(getModel().isRollover() ? hover : base);
            g2.fillRoundRect(0, 0, getWidth(), getHeight(), 8, 8);
            g2.dispose();
            super.paintComponent(g);
        }
    }

    /** 自绘白底描边按钮：白底 + 彩色边框 + 彩色文字，悬停浅蓝底。 */
    private static class OutlineButton extends JButton {

        private final Color borderColor;

        OutlineButton(String text, Color fg, Color borderColor) {
            super(text);
            this.borderColor = borderColor;
            setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
            setForeground(fg);
            setContentAreaFilled(false);
            setBorderPainted(false);
            setFocusPainted(false);
            setOpaque(false);
            setBorder(BorderFactory.createEmptyBorder(6, 14, 6, 14));
            setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
        }

        @Override
        protected void paintComponent(Graphics g) {
            Graphics2D g2 = (Graphics2D) g.create();
            g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g2.setColor(getModel().isRollover() ? new Color(0xE8F1FF) : Color.WHITE);
            g2.fillRoundRect(0, 0, getWidth(), getHeight(), 8, 8);
            g2.setColor(borderColor);
            g2.drawRoundRect(0, 0, getWidth() - 1, getHeight() - 1, 8, 8);
            g2.dispose();
            super.paintComponent(g);
        }
    }

    private JComponent buildCenter() {
        JScrollPane tableScroll = new JScrollPane(table);
        tableScroll.setBackground(C_BG);
        tableScroll.getViewport().setBackground(C_BG);
        tableScroll.setBorder(titled("用例清单"));
        tableScroll.setMinimumSize(new Dimension(120, 120));
        applyLightScrollBar(tableScroll);

        detail.setContentType("text/html");
        detail.setEditable(false);
        detail.setBackground(C_BG);
        detail.setForeground(C_TEXT);
        detail.putClientProperty(JEditorPane.HONOR_DISPLAY_PROPERTIES, Boolean.TRUE);
        detail.setText("<html><body style='font-family:Microsoft YaHei;font-size:13px;color:#24292F;'>"
                + "<p>选择一条用例查看执行情况、前置条件、测试步骤与预期结果。</p></body></html>");
        JScrollPane detailScroll = new JScrollPane(detail);
        detailScroll.setBackground(C_BG);
        detailScroll.getViewport().setBackground(C_BG);
        detailScroll.setBorder(titled("用例详情"));
        detailScroll.setMinimumSize(new Dimension(120, 170));
        applyLightScrollBar(detailScroll);

        // 上下可拖动分隔条：浅色自绘，避免暗色主题下的黑色分隔条
        JSplitPane split = new JSplitPane(JSplitPane.VERTICAL_SPLIT, tableScroll, detailScroll);
        split.setResizeWeight(0.55);
        split.setContinuousLayout(true);
        split.setDividerSize(10);
        split.setBorder(null);
        split.setBackground(C_BG);
        split.setUI(new BasicSplitPaneUI() {
            @Override
            public BasicSplitPaneDivider createDefaultDivider() {
                return new BasicSplitPaneDivider(this) {
                    @Override
                    public void paint(Graphics g) {
                        Graphics2D g2 = (Graphics2D) g.create();
                        g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
                        g2.setColor(Color.WHITE);
                        g2.fillRect(0, 0, getWidth(), getHeight());
                        g2.setColor(new Color(0xBFD7FF));
                        g2.fillRect(0, getHeight() / 2 - 2, getWidth(), 4);
                        g2.setColor(C_ACCENT);
                        int cx = getWidth() / 2;
                        int cy = getHeight() / 2;
                        g2.fillOval(cx - 18, cy - 2, 4, 4);
                        g2.fillOval(cx - 2, cy - 2, 4, 4);
                        g2.fillOval(cx + 14, cy - 2, 4, 4);
                        g2.dispose();
                    }
                };
            }
        });
        return split;
    }

    /** 把滚动条换成浅色样式，避免暗色主题的黑滚动条。 */
    private static void applyLightScrollBar(JScrollPane sp) {
        sp.getVerticalScrollBar().setUI(new LightScrollBarUI());
        sp.getVerticalScrollBar().setUnitIncrement(16);
        sp.getHorizontalScrollBar().setUI(new LightScrollBarUI());
        sp.getHorizontalScrollBar().setUnitIncrement(16);
    }

    /** 浅色滚动条：浅灰轨道 + 灰色圆角滑块，无箭头按钮。 */
    private static class LightScrollBarUI extends BasicScrollBarUI {

        @Override
        protected void configureScrollBarColors() {
            trackColor = new Color(0xF6F8FA);
            thumbColor = new Color(0xC8CDD3);
        }

        @Override
        protected JButton createDecreaseButton(int orientation) {
            return zeroButton();
        }

        @Override
        protected JButton createIncreaseButton(int orientation) {
            return zeroButton();
        }

        private static JButton zeroButton() {
            JButton b = new JButton();
            Dimension zero = new Dimension(0, 0);
            b.setPreferredSize(zero);
            b.setMinimumSize(zero);
            b.setMaximumSize(zero);
            return b;
        }

        @Override
        protected void paintTrack(Graphics g, JComponent c, Rectangle r) {
            g.setColor(trackColor);
            g.fillRect(r.x, r.y, r.width, r.height);
        }

        @Override
        protected void paintThumb(Graphics g, JComponent c, Rectangle r) {
            if (r.isEmpty()) {
                return;
            }
            Graphics2D g2 = (Graphics2D) g.create();
            g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g2.setColor(thumbColor);
            g2.fillRoundRect(r.x + 2, r.y + 2, r.width - 4, r.height - 4, 6, 6);
            g2.dispose();
        }
    }

    /** 根据当前文档的业务模块刷新下拉框，保留已选模块。 */
    private void updateModuleBox(TestCaseDocument doc) {
        updatingModules = true;
        try {
            List<String> mods = new ArrayList<String>();
            mods.add("全部模块");
            if (doc != null) {
                for (TestCase c : doc.cases) {
                    String m = c.module == null || c.module.trim().length() == 0 ? "未分模块" : c.module.trim();
                    if (!mods.contains(m)) {
                        mods.add(m);
                    }
                }
            }
            if (!mods.contains(selectedModule)) {
                selectedModule = "全部模块";
            }
            moduleBox.removeAllItems();
            for (String m : mods) {
                moduleBox.addItem(m);
            }
            moduleBox.setSelectedItem(selectedModule);
        } finally {
            updatingModules = false;
        }
    }

    private void refresh() {
        int selected = table.getSelectedRow();
        // 保留刷新前的勾选状态
        List<String> keep = new ArrayList<String>();
        for (int i = 0; i < model.getRowCount(); i++) {
            if (model.isChecked(i) && model.getCase(i) != null) {
                keep.add(model.getCase(i).id);
            }
        }
        TestCaseDocument doc = service.getDocument();
        updateModuleBox(doc);
        model.setDocument(doc, "全部模块".equals(selectedModule) ? null : selectedModule);
        for (int i = 0; i < model.getRowCount(); i++) {
            TestCase c = model.getCase(i);
            if (c != null && keep.contains(c.id)) {
                model.setChecked(i, true);
            }
        }
        if (doc == null) {
            infoLabel.setText("未加载用例文件（点「打开用例文件」或双击 .testcases.json）");
            detail.setText("<html><body style='font-family:Microsoft YaHei;font-size:13px;color:#24292F;'>"
                    + "<p>未加载用例。请在项目中打开由 testcase-generation / performance-test 生成的 .testcases.json。</p>"
                    + "</body></html>");
            repaint();
            return;
        }
        String name = doc.file == null ? "（内存）" : doc.file.getName();
        infoLabel.setText(String.format("文件：%s%s　%s共 %d 条（当前显示 %d 条）｜ 通过 %d ｜ 未通过 %d ｜ 跳过 %d ｜ 未执行 %d",
                name,
                doc.readOnly ? "（只读：" + doc.parseNote + "）" : "",
                "全部模块".equals(selectedModule) ? "" : "业务模块「" + selectedModule + "」｜ ",
                doc.cases.size(),
                model.getRowCount(),
                doc.countByStatus(TestCase.STATUS_PASS),
                doc.countByStatus(TestCase.STATUS_FAIL),
                doc.countByStatus(TestCase.STATUS_SKIP),
                doc.countByStatus(TestCase.STATUS_TODO)));
        if (doc.cases.size() > 0) {
            int idx = selected >= 0 && selected < doc.cases.size() ? selected : 0;
            table.setRowSelectionInterval(idx, idx);
        }
        repaint();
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
        d.setDescription("由 testcase-generation 或 performance-test 技能生成的 .testcases.json 用例文件");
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

    /** 打开蓝白配色的禅道连接配置弹窗（可修改 IP/地址并测试连接）。 */
    private void openZenTaoConfig() {
        openZenTaoConfigDialog("禅道连接配置", "保存并测试", null);
    }

    /** 生成执行汇总 HTML（白底、饼图 + 条形图 + 模块明细）并在编辑器中打开。 */
    private void generateSummary() {
        TestCaseDocument doc = service.getDocument();
        if (doc == null || doc.cases.isEmpty()) {
            info("请先打开 .testcases.json 用例文件并标记执行结果");
            return;
        }
        // 生成前按填写框同步执行人与学号并重签，保证报告和凭证与填写框一致
        if (!doc.readOnly && applyIdentityToMarked(doc, currentExecutorName(), currentStudentId())) {
            persistQuietly();
            refresh();
        }
        File dir = resolveReportDir();
        if (dir == null && reportDirField.getText().trim().length() > 0) {
            return;
        }
        try {
            File out = SummaryReport.write(doc, dir);
            VirtualFile vf = LocalFileSystem.getInstance().refreshAndFindFileByIoFile(out);
            if (vf != null) {
                FileEditorManager.getInstance(project).openFile(vf, true);
            }
            info("已生成执行汇总报告：" + out.getAbsolutePath());
        } catch (IOException ex) {
            error("生成汇总报告失败：" + ex.getMessage());
        }
    }

    /** 扫描项目内所有 *.testcases.json，让用户勾选要汇总的文件，再生成「全部用例执行汇总.html」。 */
    private void generateAllSummary() {
        String base = project.getBasePath();
        if (base == null) {
            info("无法获取项目目录，不能做全部汇总");
            return;
        }
        File baseDir = new File(base);
        List<File> files = new ArrayList<File>();
        collectTestCaseFiles(baseDir, files);
        if (files.isEmpty()) {
            info("项目中没有找到 *.testcases.json 用例文件");
            return;
        }
        List<File> loadable = new ArrayList<File>();
        List<TestCaseDocument> loadedDocs = new ArrayList<TestCaseDocument>();
        for (File f : files) {
            try {
                loadedDocs.add(TestCaseDocument.load(f));
                loadable.add(f);
            } catch (IOException ignore) {
                // 单个文件损坏不影响其余文件
            }
        }
        if (loadable.isEmpty()) {
            info("没有可读取的用例文件");
            return;
        }

        // 选择对话框：白底蓝钮（不跟随 IDE 暗色主题），列出所有找到的用例文件，默认全选
        JPanel listPanel = new JPanel();
        listPanel.setLayout(new BoxLayout(listPanel, BoxLayout.Y_AXIS));
        listPanel.setBackground(C_BG);
        final List<JCheckBox> boxes = new ArrayList<JCheckBox>();
        for (int i = 0; i < loadable.size(); i++) {
            String rel = relPath(baseDir, loadable.get(i));
            JCheckBox cb = new JCheckBox(rel + "　（" + loadedDocs.get(i).cases.size() + " 条）");
            cb.setSelected(true);
            cb.setOpaque(true);
            cb.setBackground(C_BG);
            cb.setForeground(C_TEXT);
            cb.setFont(new Font("Microsoft YaHei", Font.PLAIN, 13));
            cb.setAlignmentX(Component.LEFT_ALIGNMENT);
            cb.setBorder(BorderFactory.createEmptyBorder(4, 8, 4, 8));
            boxes.add(cb);
            listPanel.add(cb);
        }
        JPanel ops = new JPanel(new FlowLayout(FlowLayout.LEFT, 8, 0));
        ops.setBackground(C_BG);
        JButton allBtn = new OutlineButton("全选", BTN_BLUE, BTN_BLUE);
        allBtn.addActionListener(e -> {
            for (JCheckBox cb : boxes) {
                cb.setSelected(true);
            }
        });
        JButton noneBtn = new OutlineButton("取消全选", BTN_BLUE, BTN_BLUE);
        noneBtn.addActionListener(e -> {
            for (JCheckBox cb : boxes) {
                cb.setSelected(false);
            }
        });
        ops.add(allBtn);
        ops.add(noneBtn);

        JScrollPane sp = new JScrollPane(listPanel);
        sp.setBackground(C_BG);
        sp.getViewport().setBackground(C_BG);
        sp.setBorder(BorderFactory.createLineBorder(C_BORDER));
        applyLightScrollBar(sp);
        sp.setPreferredSize(new Dimension(620, Math.min(320, 34 * boxes.size() + 16)));

        final boolean[] confirmed = {false};
        Window owner = SwingUtilities.getWindowAncestor(this);
        final JDialog dlg = new JDialog(owner, "选择要汇总的用例文件", Dialog.ModalityType.APPLICATION_MODAL);
        JButton okBtn = new SolidButton("确定", BTN_BLUE, BTN_BLUE_HOVER);
        okBtn.addActionListener(e -> {
            confirmed[0] = true;
            dlg.dispose();
        });
        JButton cancelBtn = new OutlineButton("取消", C_MUTED, C_BORDER);
        cancelBtn.addActionListener(e -> dlg.dispose());
        JPanel actions = new JPanel(new FlowLayout(FlowLayout.RIGHT, 8, 0));
        actions.setBackground(C_BG);
        actions.add(okBtn);
        actions.add(cancelBtn);
        JPanel south = new JPanel(new BorderLayout());
        south.setBackground(C_BG);
        south.add(ops, BorderLayout.WEST);
        south.add(actions, BorderLayout.EAST);

        JLabel tip = new JLabel("勾选要纳入汇总的用例文件（默认全选）：");
        tip.setForeground(C_TEXT);
        tip.setFont(new Font("Microsoft YaHei", Font.PLAIN, 13));
        JPanel content = new JPanel(new BorderLayout(0, 10));
        content.setBackground(C_BG);
        content.setBorder(BorderFactory.createEmptyBorder(14, 16, 14, 16));
        content.add(tip, BorderLayout.NORTH);
        content.add(sp, BorderLayout.CENTER);
        content.add(south, BorderLayout.SOUTH);

        dlg.setContentPane(content);
        dlg.getRootPane().setDefaultButton(okBtn);
        dlg.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE);
        dlg.pack();
        dlg.setLocationRelativeTo(this);
        dlg.setVisible(true);
        if (!confirmed[0]) {
            return;
        }
        List<TestCaseDocument> docs = new ArrayList<TestCaseDocument>();
        for (int i = 0; i < boxes.size(); i++) {
            if (boxes.get(i).isSelected()) {
                docs.add(loadedDocs.get(i));
            }
        }
        if (docs.isEmpty()) {
            info("未选择任何用例文件");
            return;
        }
        // 生成前按填写框同步执行人与学号并重签，保证报告和凭证与填写框一致
        String execName = currentExecutorName();
        String sid = currentStudentId();
        for (TestCaseDocument d : docs) {
            if (!d.readOnly && applyIdentityToMarked(d, execName, sid)) {
                try {
                    d.save();
                } catch (IOException ex) {
                    error("保存执行凭证失败：" + ex.getMessage());
                }
            }
        }
        TestCaseDocument current = service.getDocument();
        if (current != null && !current.readOnly && applyIdentityToMarked(current, execName, sid)) {
            persistQuietly();
            refresh();
        }
        File outDir = resolveReportDir();
        if (outDir == null && reportDirField.getText().trim().length() > 0) {
            return;
        }
        if (outDir == null) {
            outDir = baseDir;
        }
        try {
            File out = SummaryReport.writeAll(docs, outDir);
            VirtualFile vf = LocalFileSystem.getInstance().refreshAndFindFileByIoFile(out);
            if (vf != null) {
                FileEditorManager.getInstance(project).openFile(vf, true);
            }
            info("已汇总 " + docs.size() + " 个用例文件，生成：" + out.getAbsolutePath());
        } catch (IOException ex) {
            error("生成全部汇总失败：" + ex.getMessage());
        }
    }

    private static String relPath(File base, File f) {
        String b = base.getAbsolutePath();
        String p = f.getAbsolutePath();
        if (p.startsWith(b)) {
            String r = p.substring(b.length());
            if (r.startsWith(File.separator)) {
                r = r.substring(1);
            }
            return r;
        }
        return f.getName();
    }

    private static void collectTestCaseFiles(File dir, List<File> out) {
        File[] kids = dir.listFiles();
        if (kids == null) {
            return;
        }
        for (File k : kids) {
            if (k.isDirectory()) {
                String n = k.getName();
                if (n.startsWith(".") || n.equals("build") || n.equals("dist") || n.equals("node_modules")) {
                    continue;
                }
                collectTestCaseFiles(k, out);
            } else if (k.getName().toLowerCase().endsWith(".testcases.json")) {
                out.add(k);
            }
        }
    }

    private TestCase selectedCase() {
        int row = table.getSelectedRow();
        return model.getCase(row);
    }

    /** 顶部没有批量标记按钮：行内按钮逐条标记。 */
    private void markRow(int row, String status) {
        List<Integer> rows = new ArrayList<Integer>();
        rows.add(row);
        markRows(rows, status);
    }

    private void markRows(List<Integer> rows, String status) {
        if (rows.isEmpty()) {
            info("请先选中一条用例");
            return;
        }
        TestCaseDocument doc = service.getDocument();
        if (doc == null || doc.readOnly) {
            info("当前为只读模式（Markdown 兜底），请打开同名 .testcases.json 后再标记");
            return;
        }
        if (!TestCase.STATUS_TODO.equals(status) && currentStudentId().length() == 0) {
            info("请先在工具栏「学号」填写你的学号，再标记执行结果（执行凭证需要学号）");
            return;
        }
        for (int r : rows) {
            TestCase c = model.getCase(r);
            if (c == null) {
                continue;
            }
            if (!TestCase.STATUS_TODO.equals(status)) {
                c.executor = currentExecutorName();
                c.studentId = currentStudentId();
                c.executedAt = new SimpleDateFormat("yyyy-MM-dd HH:mm:ss").format(new Date());
                c.deviceId = ExecutionProof.deviceId();
                c.status = status;
                c.signature = ExecutionProof.sign(c);
            } else {
                c.executor = "";
                c.studentId = "";
                c.executedAt = "";
                c.deviceId = "";
                c.signature = "";
                c.actual = "";
                c.status = status;
            }
        }
        persistQuietly();
        refresh();
        if (rows.size() == 1) {
            int r = rows.get(0);
            if (r >= 0 && r < model.getRowCount()) {
                table.setRowSelectionInterval(r, r);
            }
        }
        if (rows.size() == 1 && model.getCase(rows.get(0)) != null) {
            info(model.getCase(rows.get(0)).id + " 已标记为「" + status + "」");
        } else {
            info("已标记 " + rows.size() + " 条用例为「" + status + "」");
        }
    }

    /** 当前执行人：优先取工具栏输入框，留空时退回系统用户名。 */
    private String currentExecutorName() {
        String v = executorField.getText().trim();
        if (v.length() == 0) {
            v = System.getProperty("user.name", "");
            executorField.setText(v);
        }
        return v;
    }

    /** 当前学号：取工具栏输入框，去掉首尾空白。 */
    private String currentStudentId() {
        return studentIdField.getText().trim();
    }

    /** 学号或执行人输入框变化：记住新值，并把本文件已标记用例的身份信息同步并重新签名。 */
    private void onIdentityChanged() {
        String name = currentExecutorName();
        String sid = currentStudentId();
        PropertiesComponent.getInstance(project).setValue("cqie.testcase.executor", name);
        PropertiesComponent.getInstance(project).setValue("cqie.testcase.studentId", sid);
        lastExecutor = name;
        lastStudentId = sid;
        TestCaseDocument doc = service.getDocument();
        if (doc == null || doc.readOnly) {
            return;
        }
        if (applyIdentityToMarked(doc, name, sid)) {
            persistQuietly();
            refresh();
        }
    }

    /**
     * 把文档中所有已标记（非“未执行”）用例的执行人、学号改为填写框中的值；
     * 身份有变化的行重新计算签名（保留原执行时间，拷贝他人文件会被时间戳重合检测发现）。
     */
    private static boolean applyIdentityToMarked(TestCaseDocument doc, String name, String sid) {
        boolean changed = false;
        for (TestCase c : doc.cases) {
            if (TestCase.STATUS_TODO.equals(c.status)) {
                continue;
            }
            boolean rowChanged = false;
            if (!name.equals(c.executor)) {
                c.executor = name;
                rowChanged = true;
            }
            if (!sid.equals(c.studentId)) {
                c.studentId = sid;
                rowChanged = true;
            }
            if (rowChanged) {
                if (c.deviceId.length() == 0) {
                    c.deviceId = ExecutionProof.deviceId();
                }
                c.signature = ExecutionProof.sign(c);
                changed = true;
            }
        }
        return changed;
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
        sb.append("<html><body style='font-family:Microsoft YaHei;font-size:13px;color:#24292F;'>");
        sb.append("<b>").append(esc(c.id)).append("　").append(esc(c.title)).append("</b><br/>");
        sb.append("<span style='color:#57606A;'>优先级 ").append(esc(c.priority))
                .append(" ｜ 类型 ").append(esc(c.type))
                .append(" ｜ 模块 ").append(esc(c.module))
                .append(" ｜ 状态 ").append(esc(c.status))
                .append(" ｜ 追溯 ").append(esc(c.trace)).append("</span>");
        // 执行情况与执行结果放在最上面，不用滚动就能看到
        sb.append("<h4 style='margin:8px 0 2px;color:#24292F;'>执行情况</h4>");
        sb.append("<div>").append(esc(c.status))
                .append("　执行人：").append(esc(c.executor.length() == 0 ? "—" : c.executor))
                .append("　学号：").append(esc(c.studentId.length() == 0 ? "—" : c.studentId))
                .append("　执行时间：").append(esc(c.executedAt.length() == 0 ? "—" : c.executedAt))
                .append("　缺陷编号：").append(esc(c.bugId.length() == 0 ? "—" : c.bugId))
                .append("</div>");
        String proof;
        String proofColor;
        if (TestCase.STATUS_TODO.equals(c.status)) {
            proof = "未执行（无凭证）";
            proofColor = "#57606A";
        } else if (ExecutionProof.verify(c)) {
            proof = "有效（设备 " + esc(c.deviceId) + "）";
            proofColor = "#1A7F37";
        } else if (c.signature.length() == 0) {
            proof = "缺失（非本插件标记，请用插件重新标记）";
            proofColor = "#CF222E";
        } else {
            proof = "无效（内容与签名不符，疑似被修改）";
            proofColor = "#CF222E";
        }
        sb.append("<div style='color:").append(proofColor).append(";'>执行凭证：").append(proof).append("</div>");
        sb.append("<h4 style='margin:8px 0 2px;color:#24292F;'>执行结果（实际）</h4>");
        sb.append("<div>").append(esc(c.actual.length() == 0 ? "—" : c.actual)).append("</div>");
        appendApiInfo(sb, c);
        sb.append("<h4 style='margin:8px 0 2px;color:#24292F;'>前置条件</h4>");
        sb.append(list(c.precondition, false));
        sb.append("<h4 style='margin:8px 0 2px;color:#24292F;'>测试步骤</h4>");
        sb.append(list(c.steps, true));
        sb.append("<h4 style='margin:8px 0 2px;color:#24292F;'>预期结果</h4>");
        sb.append(list(c.expected, false));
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

    /** 展示 performance-test 生成的可选接口与性能字段；旧版 V1 用例无这些字段时自动隐藏。 */
    private void appendApiInfo(StringBuilder sb, TestCase c) {
        if (c.extras == null || c.extras.isEmpty()) {
            return;
        }
        String[][] fields = {
                {"apiPath", "接口地址"}, {"httpMethod", "请求方式"},
                {"requestHeaders", "请求头部"}, {"requestParams", "请求参数"},
                {"statusCode", "状态码"}, {"expectedBody", "预期返回"},
                {"caseTemplate", "用例类别"}, {"apiSource", "接口文档"},
                {"concurrency", "并发用户数"}, {"duration", "持续时间"},
                {"p95Threshold", "P95 阈值"}, {"errorRateThreshold", "错误率阈值"},
                {"tpsThreshold", "TPS 阈值"}
        };
        boolean any = false;
        for (String[] f : fields) {
            Object v = c.extras.get(f[0]);
            if (v != null && String.valueOf(v).trim().length() > 0) {
                any = true;
                break;
            }
        }
        if (!any) {
            return;
        }
        sb.append("<h4 style='margin:8px 0 2px;color:#0D6EFD;'>接口与性能信息</h4>");
        sb.append("<table style='width:100%;border-collapse:collapse;font-size:12px;'>");
        for (String[] f : fields) {
            Object v = c.extras.get(f[0]);
            if (v == null || String.valueOf(v).trim().length() == 0) {
                continue;
            }
            String val = esc(String.valueOf(v)).replace("\n", "<br/>");
            sb.append("<tr><td style='border:1px solid #D0D7DE;padding:4px 6px;background:#F0F1F3;width:110px;'>")
                    .append(f[1])
                    .append("</td><td style='border:1px solid #D0D7DE;padding:4px 6px;word-break:break-all;'>")
                    .append(val).append("</td></tr>");
        }
        sb.append("</table>");
    }

    private void submitBug() {
        final TestCase c = selectedCase();
        if (c == null) {
            info("请先在表格中选择一条用例");
            return;
        }
        final ZenTaoSettings settings = ZenTaoSettings.getInstance();
        if (settings == null || !settings.isConfigured()) {
            info("禅道未配置，请先填写禅道地址、账号、密码、产品ID");
            openZenTaoConfigDialog("禅道连接配置", "保存并测试", null);
            return;
        }
        final ZenTaoSettings.State st = settings.getState();
        // 先检查连接：如果 IP 变化连接失败，直接弹出配置框修改地址，避免填完缺陷才报错
        info("正在检查禅道连接…");
        ApplicationManager.getApplication().executeOnPooledThread(new Runnable() {
            @Override
            public void run() {
                try {
                    ZenTaoClient.login(st.url, st.account, st.password);
                    ApplicationManager.getApplication().invokeLater(new Runnable() {
                        @Override
                        public void run() {
                            openBugDialog(c, st);
                        }
                    });
                } catch (final IOException ex) {
                    ApplicationManager.getApplication().invokeLater(new Runnable() {
                        @Override
                        public void run() {
                            error("禅道连接失败：" + ex.getMessage() + "，请修改禅道地址/IP 后重试");
                            openZenTaoConfigDialog("禅道连接配置", "测试连接",
                                    "连接失败：" + ex.getMessage() + "，请检查或修改禅道地址/IP 后重试");
                        }
                    });
                }
            }
        });
    }

    private void openBugDialog(final TestCase c, final ZenTaoSettings.State st) {
        final String today = new SimpleDateFormat("yyyyMMdd").format(new Date());
        final JTextField titleField = new JTextField("【" + c.id + "】" + c.title + " 执行未通过_" + today, 50);
        final JComboBox<String> sevBox = new JComboBox<String>(new String[]{"1 致命", "2 严重", "3 一般", "4 建议"});
        final JComboBox<String> priBox = new JComboBox<String>(new String[]{"1 最高", "2 高", "3 中", "4 低"});
        styleWhiteCombo(sevBox);
        styleWhiteCombo(priBox);
        int defSev = parseInt(st.defaultSeverity, 3);
        int defPri = parseInt(st.defaultPriority, 3);
        sevBox.setSelectedIndex(Math.max(0, Math.min(3, defSev - 1)));
        priBox.setSelectedIndex(Math.max(0, Math.min(3, defPri - 1)));
        styleWhiteField(titleField);
        final JTextArea contentArea = new JTextArea(buildBugContent(c), 15, 60);
        contentArea.setLineWrap(true);
        contentArea.setWrapStyleWord(true);
        contentArea.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        contentArea.setBackground(Color.WHITE);
        contentArea.setForeground(C_TEXT);
        contentArea.setCaretColor(C_TEXT);
        contentArea.setBorder(BorderFactory.createEmptyBorder(6, 8, 6, 8));

        final List<File> attachments = new ArrayList<File>();
        final JTextField pathField = new JTextField(40);
        styleWhiteField(pathField);
        final JLabel attachLabel = new JLabel("未选择附件（可选，不传附件只填文字描述也可以）");
        attachLabel.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        attachLabel.setForeground(C_MUTED);
        JButton chooseBtn = secondaryButton("选择截图/视频…");
        chooseBtn.addActionListener(e -> {
            FileChooserDescriptor desc = FileChooserDescriptorFactory.createMultipleFilesNoJarsDescriptor()
                    .withTitle("选择截图或视频")
                    .withDescription("支持 png / jpg / jpeg / gif / bmp 截图，mp4 / mov / avi 视频，单个文件不超过 50MB");
            VirtualFile[] chosen = FileChooser.chooseFiles(desc, project, null);
            for (VirtualFile vf : chosen) {
                File f = new File(vf.getPath());
                if (!isAllowedAttachment(f.getName())) {
                    error("不支持的附件类型：" + f.getName() + "（仅支持截图 png/jpg/jpeg/gif/bmp 和视频 mp4/mov/avi）");
                    continue;
                }
                if (f.length() > 50L * 1024 * 1024) {
                    error("附件超过 50MB：" + f.getName());
                    continue;
                }
                if (!attachments.contains(f)) {
                    attachments.add(f);
                }
            }
            updateAttachLabel(attachLabel, attachments);
        });
        JButton clearBtn = secondaryButton("清空附件");
        clearBtn.addActionListener(e -> {
            attachments.clear();
            updateAttachLabel(attachLabel, attachments);
        });
        JPanel attachRow = new JPanel(new FlowLayout(FlowLayout.LEFT, 6, 2));
        attachRow.setBackground(Color.WHITE);
        attachRow.add(chooseBtn);
        attachRow.add(clearBtn);
        attachRow.add(attachLabel);
        JPanel pathRow = new JPanel(new BorderLayout(6, 2));
        pathRow.setBackground(Color.WHITE);
        pathRow.add(formLabel("或粘贴附件路径（可选，多个用分号分隔）："), BorderLayout.WEST);
        pathRow.add(pathField, BorderLayout.CENTER);
        JPanel attachPanel = new JPanel(new GridLayout(2, 1, 2, 2));
        attachPanel.setBackground(Color.WHITE);
        attachPanel.add(attachRow);
        attachPanel.add(pathRow);

        JPanel form = new JPanel(new GridLayout(0, 1, 4, 4));
        form.setBackground(Color.WHITE);
        form.add(formLabel("缺陷标题（自动生成格式：【用例编号】用例标题 执行未通过_年月日，可修改）"));
        form.add(titleField);
        JPanel numRow = new JPanel(new GridLayout(1, 4, 8, 4));
        numRow.setBackground(Color.WHITE);
        numRow.add(formLabel("严重程度"));
        numRow.add(sevBox);
        numRow.add(formLabel("优先级"));
        numRow.add(priBox);
        form.add(numRow);

        JPanel contentPanel = new JPanel(new BorderLayout(4, 4));
        contentPanel.setBackground(Color.WHITE);
        contentPanel.add(formLabel("缺陷内容（自动带入前置条件、复现步骤、预期结果、实际结果，可修改）"),
                BorderLayout.NORTH);
        JScrollPane contentScroll = new JScrollPane(contentArea);
        contentScroll.setBorder(BorderFactory.createLineBorder(C_ACCENT, 1));
        contentScroll.getViewport().setBackground(Color.WHITE);
        styleWhiteScrollBar(contentScroll);
        contentPanel.add(contentScroll, BorderLayout.CENTER);
        contentPanel.add(attachPanel, BorderLayout.SOUTH);

        JPanel body = new JPanel(new BorderLayout(8, 8));
        body.setBackground(Color.WHITE);
        body.setBorder(BorderFactory.createEmptyBorder(12, 14, 8, 14));
        body.add(form, BorderLayout.NORTH);
        body.add(contentPanel, BorderLayout.CENTER);

        JPanel header = new JPanel(new BorderLayout());
        header.setBackground(C_ACCENT);
        JLabel headerLabel = new JLabel("提交禅道缺陷 · " + c.id);
        headerLabel.setFont(new Font("Microsoft YaHei", Font.BOLD, 16));
        headerLabel.setForeground(Color.WHITE);
        headerLabel.setBorder(BorderFactory.createEmptyBorder(10, 14, 10, 14));
        header.add(headerLabel, BorderLayout.CENTER);

        final boolean[] confirmed = {false};
        Window owner = SwingUtilities.getWindowAncestor(this);
        final JDialog dialog = new JDialog(owner, "提交禅道缺陷 - " + c.id, Dialog.ModalityType.APPLICATION_MODAL);
        dialog.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE);
        JButton okBtn = primaryButton("确定");
        JButton cancelBtn = secondaryButton("取消");
        JPanel footer = new JPanel(new FlowLayout(FlowLayout.RIGHT, 10, 8));
        footer.setBackground(Color.WHITE);
        footer.setBorder(BorderFactory.createMatteBorder(1, 0, 0, 0, new Color(0xBFD7FF)));
        footer.add(cancelBtn);
        footer.add(okBtn);

        JPanel root = new JPanel(new BorderLayout());
        root.setBackground(Color.WHITE);
        root.add(header, BorderLayout.NORTH);
        root.add(body, BorderLayout.CENTER);
        root.add(footer, BorderLayout.SOUTH);
        dialog.setContentPane(root);
        dialog.setSize(840, 680);
        dialog.setMinimumSize(new Dimension(720, 520));
        dialog.setLocationRelativeTo(this);

        cancelBtn.addActionListener(e -> dialog.dispose());
        okBtn.addActionListener(e -> {
            if (titleField.getText().trim().length() == 0) {
                error("缺陷标题不能为空");
                return;
            }
            if (contentArea.getText().trim().length() == 0) {
                error("缺陷内容不能为空");
                return;
            }
            String rawPaths = pathField.getText().trim();
            if (rawPaths.length() > 0) {
                for (String part : rawPaths.split("[;；\\r\\n]+")) {
                    String path = part.trim();
                    if (path.length() > 1 && ((path.startsWith("\"") && path.endsWith("\""))
                            || (path.startsWith("'") && path.endsWith("'")))) {
                        path = path.substring(1, path.length() - 1).trim();
                    }
                    if (path.length() == 0) {
                        continue;
                    }
                    File f = new File(path);
                    if (!f.isFile()) {
                        error("附件路径不存在：" + path);
                        return;
                    }
                    if (!isAllowedAttachment(f.getName())) {
                        error("不支持的附件类型：" + f.getName()
                                + "（仅支持截图 png/jpg/jpeg/gif/bmp 和视频 mp4/mov/avi）");
                        return;
                    }
                    if (f.length() > 50L * 1024 * 1024) {
                        error("附件超过 50MB：" + f.getName());
                        return;
                    }
                    if (!attachments.contains(f)) {
                        attachments.add(f);
                    }
                }
            }
            confirmed[0] = true;
            dialog.dispose();
        });
        dialog.setVisible(true);
        if (!confirmed[0]) {
            return;
        }
        final String title = titleField.getText().trim();
        final String steps = contentArea.getText().trim();
        final int severity = parseComboNumber(sevBox.getSelectedItem(), 3);
        final int pri = parseComboNumber(priBox.getSelectedItem(), 3);
        final List<File> files = new ArrayList<File>(attachments);

        ApplicationManager.getApplication().executeOnPooledThread(new Runnable() {
            @Override
            public void run() {
                try {
                    final String bugId = ZenTaoClient.createBug(st, title, severity, pri, steps, files);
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

    private static boolean isAllowedAttachment(String name) {
        if (name == null) {
            return false;
        }
        int dot = name.lastIndexOf('.');
        if (dot < 0) {
            return false;
        }
        String ext = name.substring(dot + 1).toLowerCase();
        return ext.equals("png") || ext.equals("jpg") || ext.equals("jpeg") || ext.equals("gif") || ext.equals("bmp")
                || ext.equals("mp4") || ext.equals("mov") || ext.equals("avi");
    }

    private static void updateAttachLabel(JLabel label, List<File> files) {
        if (files.isEmpty()) {
            label.setText("未选择附件（可选，不传附件只填文字描述也可以）");
            return;
        }
        StringBuilder sb = new StringBuilder("已选 " + files.size() + " 个：");
        for (int i = 0; i < files.size(); i++) {
            if (i > 0) {
                sb.append("、");
            }
            sb.append(files.get(i).getName());
        }
        label.setText(sb.toString());
    }

    private static JLabel formLabel(String text) {
        JLabel label = new JLabel(text);
        label.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        label.setForeground(C_TEXT);
        return label;
    }

    private static void styleWhiteField(JTextField field) {
        field.setBackground(Color.WHITE);
        field.setForeground(C_TEXT);
        field.setCaretColor(C_TEXT);
        field.setFont(new Font("Microsoft YaHei", Font.PLAIN, 13));
        field.setBorder(BorderFactory.createCompoundBorder(
                BorderFactory.createLineBorder(C_ACCENT, 1),
                BorderFactory.createEmptyBorder(5, 7, 5, 7)));
    }

    /** 白底蓝边的下拉框，显示区与箭头全部自绘，彻底避免暗色主题下看不清。 */
    private static void styleWhiteCombo(JComboBox<String> combo) {
        combo.setFont(new Font("Microsoft YaHei", Font.PLAIN, 13));
        combo.setUI(new BasicComboBoxUI() {
            @Override
            protected JButton createArrowButton() {
                JButton button = new JButton() {
                    @Override
                    protected void paintComponent(Graphics g) {
                        Graphics2D g2 = (Graphics2D) g.create();
                        g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
                        g2.setColor(Color.WHITE);
                        g2.fillRect(0, 0, getWidth(), getHeight());
                        g2.setColor(new Color(0xBFD7FF));
                        g2.drawLine(0, 0, 0, getHeight());
                        g2.setColor(C_ACCENT);
                        int cx = getWidth() / 2;
                        int cy = getHeight() / 2;
                        int[] xs = {cx - 5, cx + 5, cx};
                        int[] ys = {cy - 2, cy - 2, cy + 4};
                        g2.fillPolygon(xs, ys, 3);
                        g2.dispose();
                    }
                };
                button.setPreferredSize(new Dimension(30, 28));
                button.setBorder(BorderFactory.createEmptyBorder());
                button.setOpaque(false);
                button.setContentAreaFilled(false);
                button.setBorderPainted(false);
                button.setFocusPainted(false);
                button.setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
                return button;
            }

            @Override
            public void paintCurrentValueBackground(Graphics g, Rectangle bounds, boolean hasFocus) {
                g.setColor(Color.WHITE);
                g.fillRect(bounds.x, bounds.y, bounds.width, bounds.height);
            }

            @Override
            public void paintCurrentValue(Graphics g, Rectangle bounds, boolean hasFocus) {
                Object value = combo.getSelectedItem();
                String text = value == null ? "" : String.valueOf(value);
                g.setColor(C_TEXT);
                g.setFont(new Font("Microsoft YaHei", Font.PLAIN, 13));
                FontMetrics fm = g.getFontMetrics();
                int y = bounds.y + (bounds.height - fm.getHeight()) / 2 + fm.getAscent();
                g.drawString(text, bounds.x + 8, y);
            }
        });
        combo.setBackground(Color.WHITE);
        combo.setForeground(C_TEXT);
        combo.setBorder(BorderFactory.createLineBorder(C_ACCENT, 1));
        combo.setRenderer(new DefaultListCellRenderer() {
            @Override
            public Component getListCellRendererComponent(JList<?> list, Object value, int index,
                                                          boolean isSelected, boolean cellHasFocus) {
                JLabel label = (JLabel) super.getListCellRendererComponent(list, value, index, isSelected, cellHasFocus);
                label.setFont(new Font("Microsoft YaHei", Font.PLAIN, 13));
                label.setOpaque(true);
                label.setBackground(isSelected && index >= 0 ? new Color(0xDDEBFF) : Color.WHITE);
                label.setForeground(C_TEXT);
                label.setBorder(BorderFactory.createEmptyBorder(5, 8, 5, 8));
                return label;
            }
        });
    }

    private static int parseComboNumber(Object item, int def) {
        if (item == null) {
            return def;
        }
        String s = String.valueOf(item).trim();
        if (s.length() == 0) {
            return def;
        }
        try {
            int v = Integer.parseInt(s.substring(0, 1));
            return v >= 1 && v <= 4 ? v : def;
        } catch (Exception e) {
            return def;
        }
    }

    /** 自绘扁平按钮：彻底避开 IDE 暗色主题，保证蓝白配色清晰可见。 */
    private static class FlatButton extends JButton {
        private final Color bg;
        private final Color borderColor;

        FlatButton(String text, Color bg, Color fg, Color borderColor) {
            super(text);
            this.bg = bg;
            this.borderColor = borderColor;
            setFont(new Font("Microsoft YaHei", Font.BOLD, 13));
            setForeground(fg);
            setBackground(bg);
            setOpaque(false);
            setContentAreaFilled(false);
            setBorderPainted(false);
            setFocusPainted(false);
            setCursor(Cursor.getPredefinedCursor(Cursor.HAND_CURSOR));
            setBorder(BorderFactory.createEmptyBorder(6, 14, 6, 14));
        }

        @Override
        protected void paintComponent(Graphics g) {
            Graphics2D g2 = (Graphics2D) g.create();
            g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g2.setColor(bg);
            g2.fillRoundRect(0, 0, getWidth() - 1, getHeight() - 1, 8, 8);
            if (borderColor != null) {
                g2.setColor(borderColor);
                g2.drawRoundRect(0, 0, getWidth() - 1, getHeight() - 1, 8, 8);
            }
            g2.dispose();
            super.paintComponent(g);
        }
    }

    private static JButton primaryButton(String text) {
        FlatButton button = new FlatButton(text, C_ACCENT, Color.WHITE, C_ACCENT);
        button.setPreferredSize(new Dimension(96, 34));
        return button;
    }

    private static JButton secondaryButton(String text) {
        return new FlatButton(text, Color.WHITE, C_ACCENT, C_ACCENT);
    }

    /** 把滚动条改成浅色轨道 + 蓝色滑块，避免暗色主题下看不清。 */
    private static void styleWhiteScrollBar(JScrollPane scrollPane) {
        scrollPane.getVerticalScrollBar().setUI(new BasicScrollBarUI() {
            @Override
            protected void configureScrollBarColors() {
                this.thumbColor = C_ACCENT;
                this.trackColor = new Color(0xEEF4FF);
            }

            @Override
            protected JButton createDecreaseButton(int orientation) {
                return zeroScrollButton();
            }

            @Override
            protected JButton createIncreaseButton(int orientation) {
                return zeroScrollButton();
            }

            private JButton zeroScrollButton() {
                JButton b = new JButton();
                Dimension zero = new Dimension(0, 0);
                b.setPreferredSize(zero);
                b.setMinimumSize(zero);
                b.setMaximumSize(zero);
                return b;
            }
        });
    }

    /** 面板启动时如果已配置禅道，自动测试一次连接。 */
    private void autoTestConnection() {
        final ZenTaoSettings settings = ZenTaoSettings.getInstance();
        if (settings == null || !settings.isConfigured()) {
            return;
        }
        final ZenTaoSettings.State st = settings.getState();
        ApplicationManager.getApplication().executeOnPooledThread(new Runnable() {
            @Override
            public void run() {
                try {
                    String token = ZenTaoClient.login(st.url, st.account, st.password);
                    final String msg = "禅道自动连接成功，已获取 token（长度 " + token.length() + "）";
                    ApplicationManager.getApplication().invokeLater(new Runnable() {
                        @Override
                        public void run() {
                            info(msg);
                        }
                    });
                } catch (final IOException ex) {
                    ApplicationManager.getApplication().invokeLater(new Runnable() {
                        @Override
                        public void run() {
                            error("禅道自动连接失败：" + ex.getMessage() + "（IP 可能已变化，请点击「测试连接」修改禅道地址）");
                        }
                    });
                }
            }
        });
    }

    /** 点击「测试连接」时先弹出配置弹窗，预填当前 IP/账号，修改后再测试并保存。 */
    private void testConnection() {
        openZenTaoConfigDialog("测试禅道连接", "测试连接", null);
    }

    /**
     * 蓝白配色的禅道连接配置弹窗：地址/IP、账号、密码、产品ID、模块ID、默认严重程度/优先级。
     * 测试成功后自动保存配置并关闭；失败时保留弹窗方便直接修改 IP 后重试。
     */
    private void openZenTaoConfigDialog(final String title, final String actionText, String initialError) {
        final ZenTaoSettings settings = ZenTaoSettings.getInstance();
        if (settings == null) {
            error("无法读取禅道配置");
            return;
        }
        final ZenTaoSettings.State st = settings.getState();
        final JTextField urlField = new JTextField(st.url == null ? "" : st.url, 42);
        final JTextField accountField = new JTextField(st.account == null ? "" : st.account, 24);
        final JPasswordField passwordField = new JPasswordField(st.password == null ? "" : st.password, 24);
        final JTextField productField = new JTextField(st.productId == null ? "" : st.productId, 12);
        final JTextField moduleField = new JTextField(st.moduleId == null ? "" : st.moduleId, 12);
        styleWhiteField(urlField);
        styleWhiteField(accountField);
        styleWhiteField(passwordField);
        styleWhiteField(productField);
        styleWhiteField(moduleField);

        final JComboBox<String> sevBox = new JComboBox<String>(new String[]{"1 致命", "2 严重", "3 一般", "4 建议"});
        final JComboBox<String> priBox = new JComboBox<String>(new String[]{"1 最高", "2 高", "3 中", "4 低"});
        styleWhiteCombo(sevBox);
        styleWhiteCombo(priBox);
        sevBox.setSelectedIndex(Math.max(0, Math.min(3, parseInt(st.defaultSeverity, 3) - 1)));
        priBox.setSelectedIndex(Math.max(0, Math.min(3, parseInt(st.defaultPriority, 3) - 1)));

        final JLabel statusLabel = new JLabel(initialError == null
                ? "请确认或修改禅道地址（本机 IP），点击「" + actionText + "」验证连接"
                : initialError);
        statusLabel.setFont(new Font("Microsoft YaHei", Font.PLAIN, 12));
        statusLabel.setForeground(initialError == null ? C_MUTED : new Color(0xC62828));

        JPanel form = new JPanel(new GridLayout(0, 1, 4, 4));
        form.setBackground(Color.WHITE);
        form.add(formLabel("禅道地址（如 http://本机IP/zentao，换 IP 后在这里修改）"));
        form.add(urlField);
        JPanel accountRow = new JPanel(new GridLayout(1, 4, 8, 4));
        accountRow.setBackground(Color.WHITE);
        accountRow.add(formLabel("账号"));
        accountRow.add(accountField);
        accountRow.add(formLabel("密码"));
        accountRow.add(passwordField);
        form.add(accountRow);
        JPanel productRow = new JPanel(new GridLayout(1, 4, 8, 4));
        productRow.setBackground(Color.WHITE);
        productRow.add(formLabel("产品ID"));
        productRow.add(productField);
        productRow.add(formLabel("模块ID（可留空）"));
        productRow.add(moduleField);
        form.add(productRow);
        JPanel defaultRow = new JPanel(new GridLayout(1, 4, 8, 4));
        defaultRow.setBackground(Color.WHITE);
        defaultRow.add(formLabel("默认严重程度"));
        defaultRow.add(sevBox);
        defaultRow.add(formLabel("默认优先级"));
        defaultRow.add(priBox);
        form.add(defaultRow);
        form.add(statusLabel);

        JPanel body = new JPanel(new BorderLayout(8, 8));
        body.setBackground(Color.WHITE);
        body.setBorder(BorderFactory.createEmptyBorder(12, 14, 10, 14));
        body.add(form, BorderLayout.NORTH);

        JPanel header = new JPanel(new BorderLayout());
        header.setBackground(C_ACCENT);
        JLabel headerLabel = new JLabel(title);
        headerLabel.setFont(new Font("Microsoft YaHei", Font.BOLD, 16));
        headerLabel.setForeground(Color.WHITE);
        headerLabel.setBorder(BorderFactory.createEmptyBorder(10, 14, 10, 14));
        header.add(headerLabel, BorderLayout.CENTER);

        Window owner = SwingUtilities.getWindowAncestor(this);
        final JDialog dialog = new JDialog(owner, title, Dialog.ModalityType.APPLICATION_MODAL);
        dialog.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE);
        final JButton okBtn = primaryButton(actionText);
        JButton cancelBtn = secondaryButton("取消");
        JPanel footer = new JPanel(new FlowLayout(FlowLayout.RIGHT, 10, 8));
        footer.setBackground(Color.WHITE);
        footer.setBorder(BorderFactory.createMatteBorder(1, 0, 0, 0, new Color(0xBFD7FF)));
        footer.add(cancelBtn);
        footer.add(okBtn);

        JPanel root = new JPanel(new BorderLayout());
        root.setBackground(Color.WHITE);
        root.add(header, BorderLayout.NORTH);
        root.add(body, BorderLayout.CENTER);
        root.add(footer, BorderLayout.SOUTH);
        dialog.setContentPane(root);
        dialog.setSize(720, 360);
        dialog.setMinimumSize(new Dimension(620, 320));
        dialog.setLocationRelativeTo(this);

        cancelBtn.addActionListener(e -> dialog.dispose());
        okBtn.addActionListener(e -> {
            final String url = urlField.getText().trim();
            final String account = accountField.getText().trim();
            final String password = new String(passwordField.getPassword()).trim();
            final String productId = productField.getText().trim();
            final String moduleId = moduleField.getText().trim();
            if (url.length() == 0 || account.length() == 0 || password.length() == 0 || productId.length() == 0) {
                statusLabel.setForeground(new Color(0xC62828));
                statusLabel.setText("请填写禅道地址、账号、密码、产品ID");
                return;
            }
            okBtn.setEnabled(false);
            statusLabel.setForeground(C_MUTED);
            statusLabel.setText("正在连接 " + url + " …");
            ApplicationManager.getApplication().executeOnPooledThread(new Runnable() {
                @Override
                public void run() {
                    try {
                        final String token = ZenTaoClient.login(url, account, password);
                        ApplicationManager.getApplication().invokeLater(new Runnable() {
                            @Override
                            public void run() {
                                st.url = url;
                                st.account = account;
                                st.password = password;
                                st.productId = productId;
                                st.moduleId = moduleId;
                                st.defaultSeverity = String.valueOf(parseComboNumber(sevBox.getSelectedItem(), 3));
                                st.defaultPriority = String.valueOf(parseComboNumber(priBox.getSelectedItem(), 3));
                                settings.save();
                                dialog.dispose();
                                info("禅道连接成功，配置已保存（token 长度 " + token.length() + "）");
                            }
                        });
                    } catch (final IOException ex) {
                        ApplicationManager.getApplication().invokeLater(new Runnable() {
                            @Override
                            public void run() {
                                okBtn.setEnabled(true);
                                statusLabel.setForeground(new Color(0xC62828));
                                statusLabel.setText("连接失败：" + ex.getMessage() + "（请检查 IP/地址、账号密码、禅道是否启动）");
                            }
                        });
                    }
                }
            });
        });
        dialog.setVisible(true);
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

    private static boolean isMarked(TestCase c) {
        return c != null && !TestCase.STATUS_TODO.equals(c.status);
    }

    /** 行底色：通过绿、未通过红、跳过橙；未执行白底。 */
    private static Color rowBackground(TestCaseTableModel model, int row) {
        TestCase c = model.getCase(row);
        if (c == null) {
            return C_BG;
        }
        if (TestCase.STATUS_PASS.equals(c.status)) {
            return BG_PASS;
        }
        if (TestCase.STATUS_FAIL.equals(c.status)) {
            return BG_FAIL;
        }
        if (TestCase.STATUS_SKIP.equals(c.status)) {
            return BG_SKIP;
        }
        return C_BG;
    }

    private static Color rowForeground(TestCaseTableModel model, int row) {
        TestCase c = model.getCase(row);
        if (c == null) {
            return C_TEXT;
        }
        if (TestCase.STATUS_PASS.equals(c.status)) {
            return FG_PASS;
        }
        if (TestCase.STATUS_FAIL.equals(c.status)) {
            return FG_FAIL;
        }
        if (TestCase.STATUS_SKIP.equals(c.status)) {
            return FG_SKIP;
        }
        return C_TEXT;
    }

    /** 表头：浅灰底、深色字、底部细线。 */
    private static class HeaderRenderer extends DefaultTableCellRenderer {

        HeaderRenderer() {
            setOpaque(true);
            setHorizontalAlignment(SwingConstants.CENTER);
            setFont(new Font("Microsoft YaHei", Font.BOLD, 12));
            setBackground(C_HEADER_BG);
            setForeground(C_TEXT);
            setBorder(BorderFactory.createCompoundBorder(
                    BorderFactory.createMatteBorder(0, 0, 1, 0, C_BORDER),
                    BorderFactory.createEmptyBorder(4, 6, 4, 6)));
        }

        @Override
        public Component getTableCellRendererComponent(JTable t, Object value, boolean isSelected,
                                                       boolean hasFocus, int row, int column) {
            super.getTableCellRendererComponent(t, value, isSelected, hasFocus, row, column);
            setText(value == null ? "" : value.toString());
            return this;
        }
    }

    /**
     * 整行上色：已标记的行（通过绿 / 未通过红 / 跳过橙）无论是否选中都显示状态色，
     * 选中时再加蓝色描边；未执行行白底，选中浅蓝底。
     */
    private static class RowRenderer extends DefaultTableCellRenderer {

        private final TestCaseTableModel model;

        RowRenderer(TestCaseTableModel model) {
            this.model = model;
        }

        @Override
        public Component getTableCellRendererComponent(JTable t, Object value, boolean isSelected,
                                                       boolean hasFocus, int row, int column) {
            Component comp = super.getTableCellRendererComponent(t, value, isSelected, hasFocus, row, column);
            TestCase c = model.getCase(row);
            if (isMarked(c)) {
                comp.setBackground(rowBackground(model, row));
                comp.setForeground(rowForeground(model, row));
            } else if (isSelected) {
                comp.setBackground(C_SEL_BG);
                comp.setForeground(C_TEXT);
            } else {
                comp.setBackground(C_BG);
                comp.setForeground(C_TEXT);
            }
            if (comp instanceof JLabel) {
                JLabel label = (JLabel) comp;
                label.setToolTipText(column == 2 && c != null ? c.id + "　" + c.title : null);
                label.setBorder(isSelected
                        ? BorderFactory.createLineBorder(C_ACCENT, 1)
                        : BorderFactory.createEmptyBorder(1, 1, 1, 1));
            }
            return comp;
        }
    }

    /** 自绘复选框：未选中=白底灰框，选中=蓝底白色对勾（不依赖 IDE 主题图标）。 */
    private static void paintCheck(Graphics2D g2, int cx, int cy, boolean checked) {
        int s = 16;
        int x = cx - s / 2;
        int y = cy - s / 2;
        if (checked) {
            g2.setColor(BTN_BLUE);
            g2.fillRoundRect(x, y, s, s, 4, 4);
            g2.setColor(Color.WHITE);
            g2.setStroke(new BasicStroke(2f, BasicStroke.CAP_ROUND, BasicStroke.JOIN_ROUND));
            g2.drawLine(x + 4, y + 8, x + 7, y + 11);
            g2.drawLine(x + 7, y + 11, x + 12, y + 5);
        } else {
            g2.setColor(Color.WHITE);
            g2.fillRoundRect(x, y, s, s, 4, 4);
            g2.setColor(new Color(0x8C959F));
            g2.setStroke(new BasicStroke(1.5f));
            g2.drawRoundRect(x, y, s, s, 4, 4);
        }
    }

    /** 勾选列渲染：自绘复选框 + 与整行一致的底色。 */
    private static class CheckRenderer extends JComponent implements TableCellRenderer {

        private final TestCaseTableModel model;
        private boolean checked;
        private boolean selected;

        CheckRenderer(TestCaseTableModel model) {
            this.model = model;
            setOpaque(true);
        }

        @Override
        public Component getTableCellRendererComponent(JTable t, Object value, boolean isSelected,
                                                       boolean hasFocus, int row, int column) {
            checked = Boolean.TRUE.equals(value);
            selected = isSelected;
            TestCase c = model.getCase(row);
            if (isMarked(c)) {
                setBackground(rowBackground(model, row));
            } else {
                setBackground(isSelected ? C_SEL_BG : C_BG);
            }
            return this;
        }

        @Override
        protected void paintComponent(Graphics g) {
            g.setColor(getBackground());
            g.fillRect(0, 0, getWidth(), getHeight());
            Graphics2D g2 = (Graphics2D) g.create();
            g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            paintCheck(g2, getWidth() / 2, getHeight() / 2, checked);
            if (selected) {
                g2.setColor(C_ACCENT);
                g2.setStroke(new BasicStroke(1f));
                g2.drawRect(0, 0, getWidth() - 1, getHeight() - 1);
            }
            g2.dispose();
        }
    }

    /** 表头全选框：自绘浅灰底 + 复选框 + 底部细线。 */
    private static class HeaderCheck extends JComponent {

        private final boolean checked;

        HeaderCheck(boolean checked) {
            this.checked = checked;
            setOpaque(true);
            setToolTipText("全选 / 取消全选");
        }

        @Override
        protected void paintComponent(Graphics g) {
            g.setColor(C_HEADER_BG);
            g.fillRect(0, 0, getWidth(), getHeight());
            g.setColor(C_BORDER);
            g.fillRect(0, getHeight() - 1, getWidth(), 1);
            Graphics2D g2 = (Graphics2D) g.create();
            g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            paintCheck(g2, getWidth() / 2, (getHeight() - 1) / 2, checked);
            g2.dispose();
        }
    }

    /**
     * 每行末尾的操作按钮：通过（绿）/ 未通过（红）/ 跳过（橙）/ 重置（灰）。
     * 自绘实心圆角色块 + 白色文字（不依赖 IDE 主题）；当前状态对应的按钮颜色加深、加粗表示“亮起”。
     */
    private static class ActionRenderer extends JPanel implements TableCellRenderer {

        static final String[] LABELS = {"通过", "未通过", "跳过", "重置"};
        private static final Color[] BASE = {BTN_PASS, BTN_FAIL, BTN_SKIP, BTN_RESET};
        private static final Color[] ACTIVE = {BTN_PASS_ON, BTN_FAIL_ON, BTN_SKIP_ON, BTN_RESET};
        private static final String[] STATUSES = {
                TestCase.STATUS_PASS, TestCase.STATUS_FAIL, TestCase.STATUS_SKIP, ""
        };

        private final TestCaseTableModel model;
        private String status = TestCase.STATUS_TODO;

        ActionRenderer(TestCaseTableModel model) {
            this.model = model;
            setOpaque(true);
        }

        /** 第 index 个按钮在 width×height 单元格内的位置。 */
        static Rectangle rectAt(int index, int width, int height) {
            int margin = 3;
            int gap = 3;
            int w = (width - margin * 2 - gap * 3) / 4;
            int x = margin + index * (w + gap);
            return new Rectangle(x, 3, Math.max(w, 1), Math.max(height - 6, 1));
        }

        @Override
        public Component getTableCellRendererComponent(JTable t, Object value, boolean isSelected,
                                                       boolean hasFocus, int row, int column) {
            TestCase c = model.getCase(row);
            status = c == null ? TestCase.STATUS_TODO : c.status;
            if (isMarked(c)) {
                setBackground(rowBackground(model, row));
            } else {
                setBackground(isSelected ? C_SEL_BG : C_BG);
            }
            return this;
        }

        @Override
        protected void paintComponent(Graphics g) {
            super.paintComponent(g);
            Graphics2D g2 = (Graphics2D) g.create();
            g2.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
            g2.setRenderingHint(RenderingHints.KEY_TEXT_ANTIALIASING, RenderingHints.VALUE_TEXT_ANTIALIAS_ON);
            for (int i = 0; i < LABELS.length; i++) {
                boolean on = STATUSES[i].length() > 0 && STATUSES[i].equals(status);
                Rectangle r = rectAt(i, getWidth(), getHeight());
                g2.setColor(on ? ACTIVE[i] : BASE[i]);
                g2.fillRoundRect(r.x, r.y, r.width, r.height, 8, 8);
                g2.setColor(Color.WHITE);
                g2.setFont(new Font("Microsoft YaHei", on ? Font.BOLD : Font.PLAIN, 11));
                FontMetrics fm = g2.getFontMetrics();
                String text = LABELS[i];
                int tx = r.x + (r.width - fm.stringWidth(text)) / 2;
                int ty = r.y + (r.height - fm.getHeight()) / 2 + fm.getAscent();
                g2.drawString(text, tx, ty);
            }
            g2.dispose();
        }
    }

    public void dispose() {
        service.removeListener(refreshHook);
    }
}
