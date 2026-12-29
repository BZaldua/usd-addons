"""Dark studio QSS theme inspired by modern animation/VFX DCC tools."""

STUDIO_QSS = """
QMainWindow, QDialog {
    background-color: #1c1f24;
    color: #e6e8ec;
    font-family: 'Segoe UI', 'Inter', Arial, sans-serif;
    font-size: 12px;
}

QWidget {
    color: #e6e8ec;
}

QToolBar {
    background-color: #23272e;
    border-bottom: 1px solid #303640;
    spacing: 6px;
    padding: 4px 8px;
}

QStatusBar {
    background-color: #181a1f;
    color: #a0a8b7;
    border-top: 1px solid #303640;
}

QFrame#panel, QGroupBox {
    background-color: #23272e;
    border: 1px solid #303640;
    border-radius: 6px;
}

QGroupBox {
    margin-top: 10px;
    padding-top: 14px;
    font-weight: 600;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 4px;
    color: #9ec1ff;
}

QLabel#title {
    font-size: 18px;
    font-weight: 700;
    color: #f4f6fa;
}

QLabel#subtitle {
    font-size: 11px;
    color: #98a2b3;
}

QLabel#kpiValue {
    font-size: 20px;
    font-weight: 700;
    color: #f4f6fa;
}

QLabel#kpiLabel {
    font-size: 10px;
    color: #98a2b3;
    text-transform: uppercase;
}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox {
    background-color: #16191d;
    color: #e6e8ec;
    border: 1px solid #363d48;
    border-radius: 4px;
    padding: 5px 8px;
    min-height: 20px;
    selection-background-color: #2a75d3;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus {
    border: 1px solid #3b82f6;
}

QPushButton {
    background-color: #2e343e;
    color: #e6e8ec;
    border: 1px solid #3f4754;
    border-radius: 4px;
    padding: 6px 12px;
    min-height: 20px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #38404c;
    border-color: #546073;
}

QPushButton:pressed {
    background-color: #252a32;
}

QPushButton:disabled {
    background-color: #20242a;
    color: #667080;
    border-color: #2a2f38;
}

QPushButton#primary {
    background-color: #2a75d3;
    border: 1px solid #2a75d3;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#primary:hover {
    background-color: #3b86e4;
}

QPushButton#success {
    background-color: #2e7d32;
    border: 1px solid #2e7d32;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#success:hover {
    background-color: #388e3c;
}

QPushButton#danger {
    background-color: #b71c1c;
    border: 1px solid #b71c1c;
    color: #ffffff;
    font-weight: 600;
}

QPushButton#danger:hover {
    background-color: #c62828;
}

QTabWidget::pane {
    border: 1px solid #303640;
    background-color: #1f2329;
    border-radius: 4px;
    top: -1px;
}

QTabBar::tab {
    background-color: #23272e;
    color: #98a2b3;
    border: 1px solid #303640;
    border-bottom: none;
    padding: 7px 14px;
    margin-right: 2px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}

QTabBar::tab:selected {
    background-color: #1f2329;
    color: #ffffff;
    border-top: 2px solid #3b82f6;
    font-weight: 600;
}

QTabBar::tab:hover:!selected {
    color: #e6e8ec;
    background-color: #2a2f38;
}

QTableWidget, QTreeWidget, QListWidget {
    background-color: #16191d;
    alternate-background-color: #1b1f25;
    border: 1px solid #303640;
    border-radius: 4px;
    gridline-color: #272c35;
}

QTableWidget::item:selected, QTreeWidget::item:selected, QListWidget::item:selected {
    background-color: #244a7a;
    color: #ffffff;
}

QHeaderView::section {
    background-color: #252a32;
    color: #b8c0cc;
    padding: 6px 8px;
    border: none;
    border-right: 1px solid #303640;
    border-bottom: 1px solid #303640;
    font-weight: 600;
}

QProgressBar {
    background-color: #16191d;
    border: 1px solid #363d48;
    border-radius: 4px;
    text-align: center;
    height: 14px;
    color: #e6e8ec;
    font-size: 10px;
}

QProgressBar::chunk {
    background-color: #3b82f6;
    border-radius: 3px;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QSplitter::handle {
    background-color: #303640;
}

QSplitter::handle:horizontal {
    width: 3px;
}

QSplitter::handle:vertical {
    height: 3px;
}
"""
