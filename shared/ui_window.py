import traceback

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QMainWindow,
    QPushButton,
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
        self.resize(300, 150)

        self._setup_ui()
        self.filepath = filepath

    def _setup_ui(self):
        layout = QVBoxLayout()

        # Button
        self.btn_check = QPushButton("Run sanity check")
        self.btn_check.clicked.connect(self._run_sanity_check)
        layout.addWidget(self.btn_check)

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

            errors = pipeline_result.get("errors", {})
            if len(errors) == 0:
                item_success = QTreeWidgetItem([f"🎉 No errors found!"])
                item_success.setForeground(0, QColor("#388E3C"))
                self.response_tree.addTopLevelItem(item_success)
            else:
                # Critical errors
                if errors.get("critical"):
                    padre_criticos = QTreeWidgetItem(
                        [f"❌ Critical ({len(errors['critical'])})"]
                    )
                    padre_criticos.setForeground(0, QColor("#D32F2F"))
                    self.response_tree.addTopLevelItem(padre_criticos)
                    for error in errors["critical"]:
                        error_msg = f"{error.get('stage', 'Unknown')} - {error.get('message', '')}"
                        item = QTreeWidgetItem([error_msg])
                        padre_criticos.addChild(item)

                # Warnings
                if errors.get("warnings"):
                    padre_avisos = QTreeWidgetItem(
                        [f"⚠️ Warnings ({len(errors['warnings'])})"]
                    )
                    padre_avisos.setForeground(0, QColor("#F57C00"))
                    self.response_tree.addTopLevelItem(padre_avisos)
                    for aviso in errors["warnings"]:
                        warning_msg = f"{aviso.get('stage', 'Unknown')} - {aviso.get('message', '')}"
                        item = QTreeWidgetItem([warning_msg])
                        padre_avisos.addChild(item)

                self.response_tree.expandAll()
                print("[Sanity Check] UI tree updated.")

        except Exception as e:
            detailed_error = traceback.format_exc()
            print(f"[Sanity Check GLOBAL ERROR]:\n{detailed_error}")
            raise SanityCheckException(msg=str(e), detailed_trace=detailed_error)
