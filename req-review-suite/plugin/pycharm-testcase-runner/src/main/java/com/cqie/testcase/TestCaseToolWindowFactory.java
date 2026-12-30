package com.cqie.testcase;

import com.intellij.openapi.project.Project;
import com.intellij.openapi.wm.ToolWindow;
import com.intellij.openapi.wm.ToolWindowFactory;
import com.intellij.ui.content.Content;
import com.intellij.ui.content.ContentFactory;
import org.jetbrains.annotations.NotNull;

import java.lang.reflect.Method;

/**
 * 右侧工具窗口：测试用例执行。
 */
public class TestCaseToolWindowFactory implements ToolWindowFactory {

    @Override
    public void createToolWindowContent(@NotNull Project project, @NotNull ToolWindow toolWindow) {
        TestCasePanel panel = new TestCasePanel(project);
        Content content = contentFactory().createContent(panel, "测试用例", false);
        toolWindow.getContentManager().addContent(content);
    }

    /**
     * 兼容新旧 IDE：新平台（如 2026.3 / 263.*）移除了 ContentFactory.SERVICE，只能用 ContentFactory.getInstance()；
     * 旧平台（2021.2 / 212）没有 getInstance()，只有 ContentFactory.SERVICE.getInstance()。
     * 这里用反射优先调用 getInstance()，旧平台再回退到 SERVICE，一份 jar 同时兼容两代平台。
     */
    private static ContentFactory contentFactory() {
        try {
            Method m = ContentFactory.class.getMethod("getInstance");
            Object f = m.invoke(null);
            if (f instanceof ContentFactory) {
                return (ContentFactory) f;
            }
        } catch (Throwable ignored) {
            // 旧版本没有 getInstance()，走下面的兼容分支
        }
        return ContentFactory.SERVICE.getInstance();
    }
}
