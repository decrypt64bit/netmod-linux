"""Qt compatibility layer.

The AppImage is built on Ubuntu 22.04, which ships PyQt5. Local development
with PyQt6 also works. All enum differences are normalised here so the rest of
the UI can be written once.
"""
from __future__ import annotations

try:  # PyQt6 (typical on newer distros / pip environments)
    from PyQt6.QtCore import QByteArray, QObject, Qt, QThread, QTimer, pyqtSignal, pyqtSlot
    from PyQt6.QtGui import QAction, QFont, QIcon, QPainter, QPixmap, QTextCursor
    from PyQt6.QtSvg import QSvgRenderer
    from PyQt6.QtWidgets import (
        QAbstractItemView,
        QApplication,
        QComboBox,
        QDialog,
        QDialogButtonBox,
        QFileDialog,
        QFormLayout,
        QFrame,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QMenu,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QScrollArea,
        QSpinBox,
        QSystemTrayIcon,
        QTextEdit,
        QVBoxLayout,
        QWidget,
    )

    ITEM_USER_ROLE = Qt.ItemDataRole.UserRole
    DIALOG_ACCEPTED = QDialog.DialogCode.Accepted
    BUTTON_YES = QMessageBox.StandardButton.Yes
    BUTTON_NO = QMessageBox.StandardButton.No
    BOX_OK = QDialogButtonBox.StandardButton.Ok
    BOX_CANCEL = QDialogButtonBox.StandardButton.Cancel
    SELECT_SINGLE = QAbstractItemView.SelectionMode.SingleSelection
    TRAY_DOUBLE_CLICK = QSystemTrayIcon.ActivationReason.DoubleClick
    CURSOR_END = QTextCursor.MoveOperation.End
    TRANSPARENT = Qt.GlobalColor.transparent
    QT_BINDING = "PyQt6"

except ImportError:  # PyQt5 (Ubuntu 22.04 and many distro repositories)
    from PyQt5.QtCore import QByteArray, QObject, Qt, QThread, QTimer, pyqtSignal, pyqtSlot
    from PyQt5.QtGui import QFont, QIcon, QPainter, QPixmap, QTextCursor
    from PyQt5.QtSvg import QSvgRenderer
    from PyQt5.QtWidgets import (
        QAction,
        QAbstractItemView,
        QApplication,
        QComboBox,
        QDialog,
        QDialogButtonBox,
        QFileDialog,
        QFormLayout,
        QFrame,
        QGridLayout,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QMenu,
        QMessageBox,
        QPlainTextEdit,
        QPushButton,
        QScrollArea,
        QSpinBox,
        QSystemTrayIcon,
        QTextEdit,
        QVBoxLayout,
        QWidget,
    )

    ITEM_USER_ROLE = Qt.UserRole
    DIALOG_ACCEPTED = QDialog.Accepted
    BUTTON_YES = QMessageBox.Yes
    BUTTON_NO = QMessageBox.No
    BOX_OK = QDialogButtonBox.Ok
    BOX_CANCEL = QDialogButtonBox.Cancel
    SELECT_SINGLE = QAbstractItemView.SingleSelection
    TRAY_DOUBLE_CLICK = QSystemTrayIcon.DoubleClick
    CURSOR_END = QTextCursor.End
    TRANSPARENT = Qt.transparent
    QT_BINDING = "PyQt5"
