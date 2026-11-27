"""Dark Material-inspired stylesheet."""
from __future__ import annotations

QSS = """
QWidget {
    background: #11161d;
    color: #dce6f0;
    font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif;
    font-size: 13px;
}
QMainWindow, QDialog { background: #0d1218; }
QFrame#sidebar {
    background: #151c25;
    border-right: 1px solid #26313d;
}
QFrame#card {
    background: #18212b;
    border: 1px solid #26313d;
    border-radius: 10px;
}
QLabel#title { font-size: 22px; font-weight: 700; color: #f2f7fb; }
QLabel#subtitle { font-size: 11px; color: #7f93a7; letter-spacing: 2px; }
QLabel#section { font-size: 12px; font-weight: 600; color: #8ea3b8; }
QLabel#bigstat { font-size: 20px; font-weight: 600; color: #eaf4fb; }
QLabel#statkey { font-size: 11px; color: #7f93a7; }
QLabel#profileName { font-size: 20px; font-weight: 700; color: #f2f7fb; }
QLabel#badge {
    background: #1e3a44; color: #56d7e6; border-radius: 6px;
    padding: 3px 9px; font-size: 11px; font-weight: 700;
}
QLabel#statusConnected { color: #4ade80; font-weight: 600; }
QLabel#statusDisconnected { color: #94a3b8; font-weight: 600; }
QLabel#statusError { color: #f87171; font-weight: 600; }
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox {
    background: #101720;
    border: 1px solid #2b3846;
    border-radius: 7px;
    padding: 7px 9px;
    color: #dce6f0;
    selection-background-color: #256a78;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #22b8cf;
}
QComboBox::drop-down { border: 0; }
QListWidget {
    background: #101720;
    border: 1px solid #26313d;
    border-radius: 8px;
    padding: 4px;
    outline: 0;
}
QListWidget::item {
    background: #151e28;
    border-radius: 7px;
    padding: 9px;
    margin: 2px 0;
}
QListWidget::item:selected { background: #1d4550; border: 1px solid #2aa9bd; }
QListWidget::item:hover { background: #1b2733; }
QPushButton {
    background: #202c38;
    border: 1px solid #33434f;
    border-radius: 7px;
    padding: 8px 13px;
    color: #dce6f0;
}
QPushButton:hover { background: #283846; border-color: #3f5968; }
QPushButton:pressed { background: #18232e; }
QPushButton:disabled { color: #64748b; background: #18212b; }
QPushButton#connectButton {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #0891a8, stop:1 #06b6c4);
    border: 1px solid #22c7d6;
    color: #ffffff;
    font-size: 17px;
    font-weight: 700;
    border-radius: 10px;
    padding: 16px;
}
QPushButton#connectButton:hover {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #0aa5be, stop:1 #22d3d9);
}
QPushButton#connectButton:disabled { background: #243540; color: #7f93a7; }
QPushButton#disconnectButton {
    background: #7f1d2b; border-color: #b83246; color: #fff;
    font-size: 17px; font-weight: 700; border-radius: 10px; padding: 16px;
}
QPushButton#disconnectButton:hover { background: #922235; }
QCheckBox, QRadioButton { spacing: 8px; padding: 3px; }
QMenuBar { background: #0d1218; color: #9fb0c0; }
QMenuBar::item:selected { background: #1c2833; }
QMenu { background: #151c25; border: 1px solid #2b3846; }
QMenu::item:selected { background: #1d4550; }
QStatusBar { color: #7f93a7; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 0; }
QScrollBar::handle:vertical { background: #33434f; border-radius: 4px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QToolTip { background: #1c2733; color: #dce6f0; border: 1px solid #33434f; padding: 5px; }
"""
