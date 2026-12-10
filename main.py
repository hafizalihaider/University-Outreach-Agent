
import sys

from PySide6.QtWidgets import QApplication

from database import Database
from gui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("University Outreach Agent")

    database = Database()

    window = MainWindow(database)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
