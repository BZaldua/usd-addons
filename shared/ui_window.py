import traceback

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QMainWindow,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .errors import SanityCheckException
from .usd_checker import USDSanityChecker


class SanityCheckWindow(QMainWindow):
    def __init__(self, filepath):
        super().__init__()
        self.setWindowTitle("Sanity Checker")
        self.resize(300, 500)

        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        self._setup_ui()
        self.filepath = filepath

    def _setup_ui(self):
        layout = QVBoxLayout()

        # Button
        self.btn_check = QPushButton("Run sanity check")
        self.btn_check.clicked.connect(self._run_sanity_check)
        layout.addWidget(self.btn_check)

        # Metadata table
        self.metadata_table = QTableWidget()
        self.metadata_table.setColumnCount(2)
        self.metadata_table.setHorizontalHeaderLabels(["Metadata", "Value"])
        layout.addWidget(self.metadata_table)

        # Response tree
        self.response_tree = QTreeWidget()
        self.response_tree.setColumnCount(1)
        self.response_tree.setHeaderLabel("Sanity Check results")
        layout.addWidget(self.response_tree)

        central_widget = QWidget()
        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)

    def _run_sanity_check(self):
        try:
            print("\n[Sanity Check] Start process...")

            print("[Sanity Check] Running validator...")
            checker = USDSanityChecker(self.filepath)
            pipeline_result = checker.run_pipeline()

            print(f"[Sanity Check] Result: {pipeline_result}")
            self._load_metadata(pipeline_result)

            errors = pipeline_result.get("errors", {})
            if pipeline_result["passed"] and not errors:
                item_success = QTreeWidgetItem([f"🎉 No errors found!"])
                item_success.setForeground(0, QColor("#388E3C"))
                self.response_tree.addTopLevelItem(item_success)

            # Critical errors
            if not pipeline_result["passed"] and errors.get("critical"):
                critical_item = QTreeWidgetItem(
                    [f"❌ Critical ({len(errors['critical'])})"]
                )
                critical_item.setForeground(0, QColor("#D32F2F"))
                self.response_tree.addTopLevelItem(critical_item)
                for error in errors["critical"]:
                    error_msg = (
                        f"{error.get('stage', 'Unknown')} - {error.get('message', '')}"
                    )
                    item = QTreeWidgetItem([error_msg])
                    critical_item.addChild(item)

            # Warnings
            if errors.get("warnings"):
                warning_item = QTreeWidgetItem(
                    [f"⚠️ Warnings ({len(errors['warnings'])})"]
                )
                warning_item.setForeground(0, QColor("#F57C00"))
                self.response_tree.addTopLevelItem(warning_item)
                for warning in errors["warnings"]:
                    warning_msg = f"{warning.get('stage', 'Unknown')} - {warning.get('message', '')}"
                    item = QTreeWidgetItem([warning_msg])
                    warning_item.addChild(item)

            self.response_tree.expandAll()
            print("[Sanity Check] UI tree updated.")

        except Exception as e:
            detailed_error = traceback.format_exc()
            print(f"[Sanity Check GLOBAL ERROR]:\n{detailed_error}")
            raise SanityCheckException(msg=str(e), detailed_trace=detailed_error)

    def _load_metadata(self, data):
        print("[Sanity Check] Updating metadata table...")
        metadata = data.get("metadata", {})
        self.metadata_table.setRowCount(0)

        print(f"[Sanity Check] Process metadata: {data["metadata"]}")
        for k, v in metadata.items():
            row = self.metadata_table.rowCount()
            self.metadata_table.insertRow(row)

            row_key = QTableWidgetItem(str(k.replace("_", " ").title()))
            self.metadata_table.setItem(row, 0, row_key)

            row_value = QTableWidgetItem(str(v))
            self.metadata_table.setItem(row, 1, row_value)
        print("[Sanity Check] Metadata data updated...")
