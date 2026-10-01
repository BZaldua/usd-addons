from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)


class SettingsWindow(QMainWindow):
    """Independent Settings window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.resize(500, 350)

        self.previous_state = {}

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # --- Window Splitter ---
        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        # 1. Left side
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)

        lbl_departments = QLabel("Departments")
        lbl_departments.setStyleSheet("font-weight: bold; font-size: 14px;")
        left_layout.addWidget(lbl_departments)

        # 2. Right Side
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # TODO: get list of departments
        self.dept_options = ["Modeling", "Lookdev", "Rigging", "Animation"]
        self.checkboxes = {}

        for dept in self.dept_options:
            cb = QCheckBox(dept)
            cb.stateChanged.connect(self._on_selection_changed)
            right_layout.addWidget(cb)
            self.checkboxes[dept] = cb

        # Add panels to splitter
        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)

        # Set splitter sizes
        splitter.setSizes([150, 350])

        buttons_layout = QHBoxLayout()
        buttons_layout.setAlignment(Qt.AlignmentFlag.AlignRight)

        btn_cancel = QPushButton("Cancel")
        btn_cancel.setStyleSheet("color: white; border-radius: 4px;")
        btn_cancel.setFixedWidth(90)
        btn_cancel.clicked.connect(self._on_cancel)

        btn_save = QPushButton("Save")
        btn_save.setStyleSheet(
            "background-color: #2a75d3; color: white; border-radius: 4px;"
        )
        btn_save.setFixedWidth(90)
        btn_save.clicked.connect(self._on_save)

        buttons_layout.addWidget(btn_cancel)
        buttons_layout.addWidget(btn_save)

        main_layout.addLayout(buttons_layout)

    def _on_selection_changed(self):
        """Detect checked departments in realtime."""
        selected = [dept for dept, cb in self.checkboxes.items() if cb.isChecked()]
        print(f"Settings updated -> Selected Departments: {selected}")

    def get_selected_departments(self):
        """Selected Departments public Getter."""
        return [dept for dept, cb in self.checkboxes.items() if cb.isChecked()]

    def showEvent(self, event):
        super().showEvent(event)
        self.previous_state = {
            dept: cb.isChecked() for dept, cb in self.checkboxes.items()
        }

    def _on_save(self):
        """Save changes and close window."""
        selected = [dept for dept, cb in self.checkboxes.items() if cb.isChecked()]
        print(f"Settings saved successfully: {selected}")
        self.close()

    def _on_cancel(self):
        """Dismiss changes and close window."""
        print("Settings updated dismissed, reverting to previous values...")
        for dept, was_checked in self.previous_state.items():
            self.checkboxes[dept].setChecked(was_checked)
        self.close()
