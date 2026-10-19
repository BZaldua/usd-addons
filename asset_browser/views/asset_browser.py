import math

from components import (
    AssetGridWidget,
    LoadingWidget,
    PaginationWidget,
    SearchBarWidget,
    ToastWidget,
)
from core import Worker
from PySide6.QtCore import Qt, QThread
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from .settings import SettingsWindow

ELEMENTS_PER_PAGE = 10
COLUMN_MAX = 5


class AssetBrowserWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Asset Browser")
        self.setFixedSize(911, 580)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        self.settings_window = None
        self.current_page = 1

        self.assets = []
        self.filtered_assets = self.assets.copy()

        self._init_ui()
        self._top_menu()

        # Start async task
        self._start_heavy_task()

    def _init_ui(self):
        widget_central = QWidget()
        self.setCentralWidget(widget_central)
        main_layout = QVBoxLayout(widget_central)

        # 1. Search bar
        self.search_bar = SearchBarWidget()
        self.search_bar.text_changed.connect(self._filter_assets)
        main_layout.addWidget(self.search_bar)

        # 2. Create view stack
        self.view_stack = QStackedWidget()
        main_layout.addWidget(self.view_stack)

        # View 0: Loader
        self.loading_widget = LoadingWidget()
        self.view_stack.addWidget(self.loading_widget)

        # View 1: Asset Grid
        self.asset_grid = AssetGridWidget(column_max=COLUMN_MAX)
        self.view_stack.addWidget(self.asset_grid)

        # 3. Pagination
        self.pagination = PaginationWidget()
        self.pagination.page_changed.connect(self._change_page)
        main_layout.addWidget(self.pagination)

        self.setStyleSheet("""
            QMainWindow { background-color: #222222; }
            QLabel { color: white; }
            QLineEdit { padding: 6px; background-color: #333333; color: white; border: 1px solid #555555; border-radius: 4px; }
            QPushButton { padding: 6px 12px; background-color: #444444; color: white; border: none; border-radius: 4px; }
            QPushButton:disabled { background-color: #222222; color: #666666; }
        """)

    def _start_heavy_task(self):
        self.view_stack.setCurrentIndex(0)
        self.pagination.setEnabled(False)
        self.search_bar.setEnabled(False)

        self.thread = QThread()
        self.worker = Worker()

        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)

        self.worker.data_recieved.connect(self._load_data)
        self.worker.error_happened.connect(self._show_error)

        self.worker.finished.connect(self._on_load_finished)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)

        self.thread.start()

    def _load_data(self, data: dict):
        self.assets = data["assets"]
        self.filtered_assets = self.assets.copy()

    def _show_error(self, message: str):
        toast = ToastWidget(message, "err", self)
        toast.show()

    def _on_load_finished(self):
        """Perform view update and enable second Stack view"""
        self._update_view()
        self.search_bar.setEnabled(True)
        self.view_stack.setCurrentIndex(1)

    def _filter_assets(self, search_txt):
        text = search_txt.lower()
        self.filtered_assets = [
            asset
            for asset in self.assets
            if text in asset["name"].lower() or text in asset["tag"].lower()
        ]
        self.current_page = 1
        self._update_view()

    def _change_page(self, new_page):
        self.current_page = new_page
        self._update_view()

    def _update_view(self):
        total_items = len(self.filtered_assets)
        total_pages = math.ceil(total_items / ELEMENTS_PER_PAGE) or 1

        start = (self.current_page - 1) * ELEMENTS_PER_PAGE
        end = start + ELEMENTS_PER_PAGE
        page_items = self.filtered_assets[start:end]

        self.asset_grid.render(page_items)
        self.pagination.update_status(self.current_page, total_pages)

    def _top_menu(self):
        top_menu = self.menuBar()
        menu_files = top_menu.addMenu("Files")
        menu_preferences = top_menu.addMenu("Preferences")

        action_config = QAction("Settings", self)
        action_config.setShortcut("Ctrl+Alt+S")
        action_config.triggered.connect(self._open_settings)

        action_refresh = QAction("Refresh", self)
        action_refresh.setShortcut("F5")
        action_refresh.triggered.connect(self._start_heavy_task)

        action_exit = QAction("Exit", self)
        action_exit.setShortcut("Ctrl+Q")
        action_exit.triggered.connect(self.close)

        menu_files.addAction(action_refresh)
        menu_files.addAction(action_exit)
        menu_preferences.addAction(action_config)

    def _open_settings(self):
        if self.settings_window is None:
            self.settings_window = SettingsWindow(self)
        self.settings_window.show()
        self.settings_window.activateWindow()
        self.settings_window.raise_()
