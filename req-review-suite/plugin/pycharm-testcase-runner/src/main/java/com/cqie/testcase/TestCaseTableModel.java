package com.cqie.testcase;

import javax.swing.table.AbstractTableModel;
import java.util.ArrayList;
import java.util.List;

/**
 * 用例表格模型：勾选、编号、标题、优先级、类型、执行情况、执行人、实际结果、缺陷编号、操作。
 * 执行人列与实际结果列可编辑；操作列的按钮由面板的鼠标监听处理。
 */
public class TestCaseTableModel extends AbstractTableModel {

    private static final String[] COLUMNS = {
            "选择", "编号", "标题", "优先级", "类型", "执行情况", "执行人", "实际结果", "缺陷编号", "操作"
    };
    public static final int COL_CHECK = 0;
    public static final int COL_EXECUTOR = 6;
    public static final int COL_ACTUAL = 7;
    public static final int COL_ACTION = 9;

    private final List<TestCase> cases = new ArrayList<TestCase>();
    private final List<Boolean> checked = new ArrayList<Boolean>();
    public Runnable onEdited;

    public void setDocument(TestCaseDocument doc) {
        setDocument(doc, null);
    }

    /** 按业务模块筛选用例；moduleFilter 为 null 或空表示显示全部模块。 */
    public void setDocument(TestCaseDocument doc, String moduleFilter) {
        cases.clear();
        checked.clear();
        if (doc != null) {
            boolean filter = moduleFilter != null && moduleFilter.trim().length() > 0;
            for (TestCase c : doc.cases) {
                if (!filter || moduleFilter.equals(c.module)) {
                    cases.add(c);
                    checked.add(Boolean.FALSE);
                }
            }
        }
        fireTableDataChanged();
    }

    public TestCase getCase(int row) {
        if (row < 0 || row >= cases.size()) {
            return null;
        }
        return cases.get(row);
    }

    public boolean isChecked(int row) {
        return row >= 0 && row < checked.size() && Boolean.TRUE.equals(checked.get(row));
    }

    public int getCheckedCount() {
        int n = 0;
        for (Boolean b : checked) {
            if (Boolean.TRUE.equals(b)) {
                n++;
            }
        }
        return n;
    }

    /** 返回所有已勾选的行号。 */
    public List<Integer> getCheckedRows() {
        List<Integer> rows = new ArrayList<Integer>();
        for (int i = 0; i < checked.size(); i++) {
            if (Boolean.TRUE.equals(checked.get(i))) {
                rows.add(i);
            }
        }
        return rows;
    }

    public void setChecked(int row, boolean value) {
        if (row >= 0 && row < checked.size()) {
            checked.set(row, Boolean.valueOf(value));
            fireTableCellUpdated(row, COL_CHECK);
        }
    }

    public void setAllChecked(boolean value) {
        for (int i = 0; i < checked.size(); i++) {
            checked.set(i, value);
        }
        fireTableDataChanged();
    }

    @Override
    public int getRowCount() {
        return cases.size();
    }

    @Override
    public int getColumnCount() {
        return COLUMNS.length;
    }

    @Override
    public String getColumnName(int column) {
        return COLUMNS[column];
    }

    @Override
    public Class<?> getColumnClass(int columnIndex) {
        if (columnIndex == COL_CHECK) {
            return Boolean.class;
        }
        return String.class;
    }

    @Override
    public Object getValueAt(int rowIndex, int columnIndex) {
        TestCase c = cases.get(rowIndex);
        if (columnIndex == COL_CHECK) {
            return Boolean.valueOf(isChecked(rowIndex));
        }
        if (columnIndex == 1) {
            return c.id;
        }
        if (columnIndex == 2) {
            return c.title;
        }
        if (columnIndex == 3) {
            return c.priority;
        }
        if (columnIndex == 4) {
            return c.type;
        }
        if (columnIndex == 5) {
            return c.status;
        }
        if (columnIndex == COL_EXECUTOR) {
            return c.executor;
        }
        if (columnIndex == COL_ACTUAL) {
            return c.actual;
        }
        if (columnIndex == 8) {
            return c.bugId;
        }
        return "";
    }

    @Override
    public boolean isCellEditable(int rowIndex, int columnIndex) {
        // 勾选列由面板鼠标点击自行切换，避免使用 IDE 暗色主题的复选框编辑器
        return columnIndex == COL_ACTUAL || columnIndex == COL_EXECUTOR;
    }

    @Override
    public void setValueAt(Object value, int rowIndex, int columnIndex) {
        if (columnIndex == COL_CHECK) {
            if (rowIndex >= 0 && rowIndex < checked.size()) {
                checked.set(rowIndex, Boolean.valueOf(Boolean.TRUE.equals(value)));
                fireTableCellUpdated(rowIndex, columnIndex);
            }
            return;
        }
        if (columnIndex != COL_ACTUAL && columnIndex != COL_EXECUTOR) {
            return;
        }
        TestCase c = cases.get(rowIndex);
        if (columnIndex == COL_EXECUTOR) {
            c.executor = value == null ? "" : String.valueOf(value).trim();
            // 执行人变更后重新签名，保证凭证与内容一致
            if (!TestCase.STATUS_TODO.equals(c.status)) {
                if (c.deviceId.length() == 0) {
                    c.deviceId = ExecutionProof.deviceId();
                }
                c.signature = ExecutionProof.sign(c);
            }
        } else {
            c.actual = value == null ? "" : String.valueOf(value);
        }
        fireTableCellUpdated(rowIndex, columnIndex);
        if (onEdited != null) {
            onEdited.run();
        }
    }
}
