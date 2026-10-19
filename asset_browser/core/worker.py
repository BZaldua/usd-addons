import requests
from PySide6.QtCore import QObject, Signal, Slot


class Worker(QObject):
    data_recieved = Signal(dict)
    error_happened = Signal(str)
    finished = Signal()

    @Slot()
    def run(self):
        url = "http://localhost:8000/api/v1/assets"
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()

            data = response.json()
            self.data_recieved.emit(data)
        except requests.exceptions.RequestException as e:
            self.error_happened.emit("An error has occurred during the request")
            print(e)
        except ValueError:
            self.error_happened.emit("An error has occurred processing the response")
            print("JSON response is not valid")
        finally:
            self.finished.emit()
