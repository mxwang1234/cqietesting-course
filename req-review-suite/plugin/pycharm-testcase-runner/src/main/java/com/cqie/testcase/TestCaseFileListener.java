package com.cqie.testcase;

import com.intellij.openapi.fileEditor.FileEditorManager;
import com.intellij.openapi.fileEditor.FileEditorManagerEvent;
import com.intellij.openapi.fileEditor.FileEditorManagerListener;
import com.intellij.openapi.vfs.VirtualFile;
import org.jetbrains.annotations.NotNull;

import java.io.File;
import java.io.IOException;

/**
 * 打开 .testcases.json / .testcases.md 时自动加载到工具窗口。
 */
public class TestCaseFileListener implements FileEditorManagerListener {

    @Override
    public void fileOpened(@NotNull FileEditorManager source, @NotNull VirtualFile file) {
        String name = file.getName().toLowerCase();
        if (!name.endsWith(".testcases.json") && !name.endsWith(".testcases.md")) {
            return;
        }
        TestCaseService service = TestCaseService.getInstance(source.getProject());
        try {
            service.load(new File(file.getPath()));
        } catch (IOException e) {
            // 打开文件失败不应打断编辑，加载失败由用户手动刷新时看到提示
        }
    }

    @Override
    public void fileClosed(@NotNull FileEditorManager source, @NotNull VirtualFile file) {
    }

    @Override
    public void selectionChanged(@NotNull FileEditorManagerEvent event) {
    }
}
