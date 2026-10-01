import time

from PySide6.QtCore import QObject, Signal


class Worker(QObject):
    finished = Signal()

    def run(self):
        """
        Simulate 10 seconds heavy task.
        TODO: change to REST request using 'requests' or 'httpx'.
        """
        time.sleep(1.5)
        self.finished.emit()
