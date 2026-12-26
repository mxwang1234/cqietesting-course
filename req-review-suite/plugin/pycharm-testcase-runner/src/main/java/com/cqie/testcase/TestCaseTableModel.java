package com.cqie.testcase;

import javax.swing.table.AbstractTableModel;
import java.util.ArrayList;
import java.util.List;

/**
 * 用例表格模型：编号、标题、优先级、类型、执行情况、实际结果、缺陷编号。
 * 只有「实际结果」列可编辑，编辑后立即回写文件。
 */
public class TestCaseTableModel extends AbstractTableModel {

    private static final String[] COLUMNS = {
            "编号", "标题", "优先级", "类型", "执行情况", "实际结果", "缺陷编号"
    };
    public static final int COL_ACTUAL = 5;

    private final List<TestCase> cases = new ArrayList<TestCase>();
    public Runnable onEdited;

    public void setDocument(TestCaseDocument doc) {
        cases.clear();
        if (doc != null) {
            cases.addAll(doc.cases);
        }
        fireTableDataChanged();
    }

    public TestCase getCase(int row) {
        if (row < 0 || row >= cases.size()) {
            return null;
        }
        return cases.get(row);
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
    public Object getValueAt(int rowIndex, int columnIndex) {
        TestCase c = cases.get(rowIndex);
        if (columnIndex == 0) {
            return c.id;
        }
        if (columnIndex == 1) {
            return c.title;
        }
        if (columnIndex == 2) {
            return c.priority;
        }
        if (columnIndex == 3) {
            return c.type;
        }
        if (columnIndex == 4) {
            return c.status;
        }
        if (columnIndex == 5) {
            return c.actual;
        }
        return c.bugId;
    }

    @Override
    public boolean isCellEditable(int rowIndex, int columnIndex) {
        return columnIndex == COL_ACTUAL;
    }

    @Override
    public void setValueAt(Object value, int rowIndex, int columnIndex) {
        if (columnIndex != COL_ACTUAL) {
            return;
        }
        TestCase c = cases.get(rowIndex);
        c.actual = value == null ? "" : String.valueOf(value);
        fireTableCellUpdated(rowIndex, columnIndex);
        if (onEdited != null) {
            onEdited.run();
        }
    }
}
