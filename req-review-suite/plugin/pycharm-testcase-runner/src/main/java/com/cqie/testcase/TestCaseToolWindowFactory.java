package com.cqie.testcase;

import com.intellij.openapi.project.Project;
import com.intellij.openapi.wm.ToolWindow;
import com.intellij.openapi.wm.ToolWindowFactory;
import com.intellij.ui.content.Content;
import com.intellij.ui.content.ContentFactory;
import org.jetbrains.annotations.NotNull;

/**
 * 右侧工具窗口：测试用例执行。
 */
public class TestCaseToolWindowFactory implements ToolWindowFactory {

    @Override
    public void createToolWindowContent(@NotNull Project project, @NotNull ToolWindow toolWindow) {
        TestCasePanel panel = new TestCasePanel(project);
        ContentFactory factory = ContentFactory.SERVICE.getInstance();
        Content content = factory.createContent(panel, "测试用例", false);
        toolWindow.getContentManager().addContent(content);
    }
}
