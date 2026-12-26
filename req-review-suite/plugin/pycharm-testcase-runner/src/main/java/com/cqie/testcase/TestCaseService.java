package com.cqie.testcase;

import com.intellij.openapi.project.Project;

import java.io.File;
import java.io.IOException;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

/**
 * 项目级用例服务：持有当前加载的用例文档，负责保存与通知界面刷新。
 */
public class TestCaseService {

    private final Project project;
    private final List<Runnable> listeners = new CopyOnWriteArrayList<Runnable>();
    private TestCaseDocument document;

    public TestCaseService(Project project) {
        this.project = project;
    }

    public static TestCaseService getInstance(Project project) {
        return project.getService(TestCaseService.class);
    }

    public Project getProject() {
        return project;
    }

    public TestCaseDocument getDocument() {
        return document;
    }

    public void load(File file) throws IOException {
        document = TestCaseDocument.load(file);
        fireChanged();
    }

    public void save() throws IOException {
        if (document != null) {
            document.save();
        }
    }

    public void addListener(Runnable r) {
        if (r != null && !listeners.contains(r)) {
            listeners.add(r);
        }
    }

    public void removeListener(Runnable r) {
        listeners.remove(r);
    }

    public void fireChanged() {
        for (Runnable r : listeners) {
            r.run();
        }
    }
}
