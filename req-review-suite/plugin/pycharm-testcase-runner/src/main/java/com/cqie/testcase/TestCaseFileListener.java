package com.cqie.testcase;

import com.intellij.notification.NotificationGroupManager;
import com.intellij.notification.NotificationType;
import com.intellij.openapi.application.ApplicationManager;
import com.intellij.openapi.fileEditor.FileEditorManager;
import com.intellij.openapi.fileEditor.FileEditorManagerEvent;
import com.intellij.openapi.fileEditor.FileEditorManagerListener;
import com.intellij.openapi.project.Project;
import com.intellij.openapi.vfs.VirtualFile;
import com.intellij.openapi.wm.ToolWindow;
import com.intellij.openapi.wm.ToolWindowManager;
import org.jetbrains.annotations.NotNull;

import java.io.File;
import java.io.IOException;

/**
 * 打开或切换到 .testcases.json / .testcases.md 时自动加载用例，
 * 并自动弹出右侧「TestCaseRunner」工具窗口；加载失败会弹通知。
 */
public class TestCaseFileListener implements FileEditorManagerListener {

    @Override
    public void fileOpened(@NotNull FileEditorManager source, @NotNull VirtualFile file) {
        loadAndShow(source.getProject(), file);
    }

    @Override
    public void selectionChanged(@NotNull FileEditorManagerEvent event) {
        VirtualFile file = event.getNewFile();
        if (file != null) {
            loadAndShow(event.getManager().getProject(), file);
        }
    }

    @Override
    public void fileClosed(@NotNull FileEditorManager source, @NotNull VirtualFile file) {
    }

    private static boolean isTestCaseFile(VirtualFile file) {
        String name = file.getName().toLowerCase();
        return name.endsWith(".testcases.json") || name.endsWith(".testcases.md");
    }

    private static void loadAndShow(final Project project, VirtualFile file) {
        if (!isTestCaseFile(file)) {
            return;
        }
        TestCaseService service = TestCaseService.getInstance(project);
        try {
            service.load(new File(file.getPath()));
        } catch (IOException e) {
            NotificationGroupManager.getInstance().getNotificationGroup("CQIE TestCase")
                    .createNotification("测试用例执行器", "加载用例文件失败：" + e.getMessage(), NotificationType.ERROR)
                    .notify(project);
            return;
        }
        final ToolWindow window = ToolWindowManager.getInstance(project).getToolWindow("TestCaseRunner");
        if (window != null) {
            ApplicationManager.getApplication().invokeLater(new Runnable() {
                @Override
                public void run() {
                    window.show();
                }
            });
        }
    }
}
