package com.cqie.testcase;

import com.intellij.openapi.options.Configurable;
import org.jetbrains.annotations.Nls;
import org.jetbrains.annotations.Nullable;

import javax.swing.BorderFactory;
import javax.swing.JComponent;
import javax.swing.JLabel;
import javax.swing.JPanel;
import javax.swing.JPasswordField;
import javax.swing.JTextField;
import java.awt.Dimension;
import java.awt.GridBagConstraints;
import java.awt.GridBagLayout;
import java.awt.Insets;

/**
 * 设置页：禅道地址、账号、密码、产品ID、模块ID 与默认严重程度/优先级。
 */
public class ZenTaoConfigurable implements Configurable {

    private JTextField urlField;
    private JTextField accountField;
    private JPasswordField passwordField;
    private JTextField productField;
    private JTextField moduleField;
    private JTextField severityField;
    private JTextField priorityField;
    private JPanel panel;

    @Nls
    @Override
    public String getDisplayName() {
        return "测试用例执行与禅道";
    }

    @Nullable
    @Override
    public String getHelpTopic() {
        return null;
    }

    @Override
    public JComponent createComponent() {
        panel = new JPanel(new GridBagLayout());
        panel.setBorder(BorderFactory.createEmptyBorder(10, 10, 10, 10));

        urlField = new JTextField(34);
        accountField = new JTextField(20);
        passwordField = new JPasswordField(20);
        productField = new JTextField(10);
        moduleField = new JTextField(10);
        severityField = new JTextField(6);
        priorityField = new JTextField(6);

        int row = 0;
        addRow(row++, "禅道地址", urlField, "例如 http://192.168.0.101/zentao（误填页面地址会自动截断）");
        addRow(row++, "登录账号", accountField, "用于获取 API token 的禅道账号");
        addRow(row++, "登录密码", passwordField, "明文保存在 IDE 配置目录，演示环境使用");
        addRow(row++, "产品ID", productField, "提交缺陷的产品，例如 1");
        addRow(row++, "模块ID", moduleField, "可留空，留空则用产品的默认模块");
        addRow(row++, "默认严重程度", severityField, "1 致命 / 2 严重 / 3 一般 / 4 建议");
        addRow(row++, "默认优先级", priorityField, "1 最高 / 2 高 / 3 中 / 4 低");

        JLabel tip = new JLabel("<html>提交缺陷时使用 v1 接口：先取 token，再 POST 到 "
                + "/api.php/v1/products/{产品ID}/bugs；弹窗中可查看/修改标题与缺陷内容，并可上传截图或视频附件。<br/>"
                + "面板启动时会自动测试连接一次，也可随时点击「测试连接」。</html>");
        GridBagConstraints gc = new GridBagConstraints();
        gc.gridx = 0;
        gc.gridy = row;
        gc.gridwidth = 2;
        gc.anchor = GridBagConstraints.WEST;
        gc.insets = new Insets(12, 0, 0, 0);
        panel.add(tip, gc);
        return panel;
    }

    private void addRow(int row, String label, JComponent field, String hint) {
        GridBagConstraints gc = new GridBagConstraints();
        gc.gridx = 0;
        gc.gridy = row;
        gc.anchor = GridBagConstraints.WEST;
        gc.insets = new Insets(4, 0, 4, 10);
        panel.add(new JLabel(label + "："), gc);

        gc.gridx = 1;
        gc.insets = new Insets(4, 0, 4, 10);
        field.setPreferredSize(new Dimension(Math.max(120, field.getPreferredSize().width), 28));
        panel.add(field, gc);

        gc.gridx = 2;
        gc.insets = new Insets(4, 0, 4, 0);
        JLabel hintLabel = new JLabel(hint);
        hintLabel.setEnabled(false);
        panel.add(hintLabel, gc);
    }

    @Override
    public boolean isModified() {
        ZenTaoSettings.State st = settings().getState();
        return !urlField.getText().trim().equals(st.url)
                || !accountField.getText().trim().equals(st.account)
                || !new String(passwordField.getPassword()).equals(st.password)
                || !productField.getText().trim().equals(st.productId)
                || !moduleField.getText().trim().equals(st.moduleId)
                || !severityField.getText().trim().equals(st.defaultSeverity)
                || !priorityField.getText().trim().equals(st.defaultPriority);
    }

    @Override
    public void apply() {
        ZenTaoSettings.State st = settings().getState();
        st.url = urlField.getText().trim();
        st.account = accountField.getText().trim();
        st.password = new String(passwordField.getPassword());
        st.productId = productField.getText().trim();
        st.moduleId = moduleField.getText().trim();
        st.defaultSeverity = severityField.getText().trim();
        st.defaultPriority = priorityField.getText().trim();
    }

    @Override
    public void reset() {
        ZenTaoSettings.State st = settings().getState();
        urlField.setText(st.url);
        accountField.setText(st.account);
        passwordField.setText(st.password);
        productField.setText(st.productId);
        moduleField.setText(st.moduleId);
        severityField.setText(st.defaultSeverity);
        priorityField.setText(st.defaultPriority);
    }

    @Override
    public void disposeUIResources() {
        panel = null;
    }

    private ZenTaoSettings settings() {
        return ZenTaoSettings.getInstance();
    }
}
