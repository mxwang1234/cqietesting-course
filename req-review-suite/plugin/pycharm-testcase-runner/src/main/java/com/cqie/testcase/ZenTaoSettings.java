package com.cqie.testcase;

import com.intellij.openapi.components.PersistentStateComponent;
import com.intellij.openapi.components.State;
import com.intellij.openapi.components.Storage;
import org.jetbrains.annotations.NotNull;
import org.jetbrains.annotations.Nullable;

/**
 * 禅道连接配置（应用级持久化）。
 * 注意：密码以明文保存在 IDE 配置目录下的 cqie-testcase-zentao.xml，
 * 演示环境可用，生产环境建议改用 IDE 凭据库或环境变量。
 */
@State(name = "CqieTestCaseZenTao", storages = @Storage("cqie-testcase-zentao.xml"))
public class ZenTaoSettings implements PersistentStateComponent<ZenTaoSettings.State> {

    public static class State {
        public String url = "";
        public String account = "";
        public String password = "";
        public String productId = "";
        public String moduleId = "";
        public String defaultSeverity = "3";
        public String defaultPriority = "3";
    }

    private State state = new State();

    @NotNull
    @Override
    public State getState() {
        return state;
    }

    @Override
    public void loadState(@NotNull State s) {
        state = s == null ? new State() : s;
    }

    public boolean isConfigured() {
        return notBlank(state.url) && notBlank(state.account) && notBlank(state.password)
                && notBlank(state.productId);
    }

    public String missingHint() {
        StringBuilder sb = new StringBuilder();
        if (!notBlank(state.url)) {
            sb.append("禅道地址 ");
        }
        if (!notBlank(state.account)) {
            sb.append("账号 ");
        }
        if (!notBlank(state.password)) {
            sb.append("密码 ");
        }
        if (!notBlank(state.productId)) {
            sb.append("产品ID ");
        }
        return sb.length() == 0 ? "" : "未配置：" + sb.toString().trim();
    }

    private static boolean notBlank(String s) {
        return s != null && s.trim().length() > 0;
    }

    /** 保存当前配置到 IDE 配置文件（修改 State 字段后调用）。 */
    public void save() {
        com.intellij.openapi.application.ApplicationManager.getApplication().saveSettings();
    }

    @Nullable
    public static ZenTaoSettings getInstance() {
        return com.intellij.openapi.application.ApplicationManager.getApplication().getService(ZenTaoSettings.class);
    }
}
