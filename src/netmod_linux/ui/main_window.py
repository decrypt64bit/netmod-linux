"""Main window for NetMod Linux."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

from PyQt6.QtCore import QObject, Qt, QThread, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction, QFont, QIcon, QTextCursor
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

from .. import parsers
from ..core import Controller
from ..models import Profile
from ..utils import app_version, measure_ping
from .icons import icon
from .style import QSS


class ActionWorker(QObject):
    finished = pyqtSignal(bool, str)

    def __init__(self, controller: Controller, action: str, profile: Optional[Profile], mode: str):
        super().__init__()
        self.controller = controller
        self.action = action
        self.profile = profile
        self.mode = mode

    @pyqtSlot()
    def run(self) -> None:
        try:
            if self.action == "connect":
                assert self.profile is not None
                ok = self.controller.connect(self.profile, self.mode)
            elif self.action == "disconnect":
                self.controller.disconnect()
                ok = True
            else:
                ok = False
            self.finished.emit(ok, self.controller.error)
        except Exception as exc:  # noqa: BLE001
            self.finished.emit(False, str(exc))


class PingWorker(QObject):
    result = pyqtSignal(str, object)
    done = pyqtSignal()

    def __init__(self, controller: Controller):
        super().__init__()
        self.controller = controller

    @pyqtSlot()
    def run(self) -> None:
        for profile in list(self.controller.profiles):
            ping = measure_ping(profile.server, profile.port, timeout=1.5)
            profile.ping = ping
            self.result.emit(profile.id, ping)
        self.done.emit()


class ImportDialog(QDialog):
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Import profile")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                "Paste one or more vmess://, vless://, trojan://, ss://, ssr://, "
                "ssh://, dnstt:// URIs, Xray JSON or a WireGuard config."
            )
        )
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText("Paste config here…")
        layout.addWidget(self.editor)
        row = QHBoxLayout()
        browse = QPushButton("Open file…")
        browse.clicked.connect(self.browse)
        row.addWidget(browse)
        row.addStretch(1)
        layout.addLayout(row)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import config file",
            str(Path.home()),
            "Config files (*.json *.conf *.txt *.nm);;All files (*)",
        )
        if path:
            try:
                self.editor.setPlainText(Path(path).read_text(encoding="utf-8"))
            except OSError as exc:
                QMessageBox.warning(self, "Import", str(exc))

    def profiles(self) -> list[Profile]:
        return parsers.parse_text(self.editor.toPlainText())


class SettingsDialog(QDialog):
    def __init__(self, controller: Controller, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.controller = controller
        self.setWindowTitle("Settings")
        self.setMinimumWidth(460)
        form = QFormLayout(self)
        settings = controller.settings
        self.fields: Dict[str, Any] = {}

        self.fields["socks_port"] = QSpinBox()
        self.fields["socks_port"].setRange(1024, 65535)
        self.fields["socks_port"].setValue(int(settings.get("socks_port", 1080)))
        form.addRow("Local SOCKS port", self.fields["socks_port"])

        self.fields["http_port"] = QSpinBox()
        self.fields["http_port"].setRange(1024, 65535)
        self.fields["http_port"].setValue(int(settings.get("http_port", 1081)))
        form.addRow("Local HTTP port", self.fields["http_port"])

        self.fields["dns"] = QLineEdit(str(settings.get("dns", "1.1.1.1")))
        form.addRow("Primary DNS", self.fields["dns"])
        self.fields["dns2"] = QLineEdit(str(settings.get("dns2", "8.8.8.8")))
        form.addRow("Secondary DNS", self.fields["dns2"])

        self.fields["mode"] = QComboBox()
        self.fields["mode"].addItems(["socks", "tun"])
        self.fields["mode"].setCurrentText(str(settings.get("mode", "socks")))
        form.addRow("Connection mode", self.fields["mode"])

        for key, label in (
            ("system_proxy", "Set desktop proxy when connected"),
            ("tethering", "Allow LAN clients (HTTP proxy)"),
            ("bypass_private", "Bypass private networks"),
            ("auto_reconnect", "Auto-reconnect on failure"),
        ):
            widget = QPushButton()
            widget.setCheckable(True)
            widget.setChecked(bool(settings.get(key, False)))
            widget.setText("Enabled" if widget.isChecked() else "Disabled")
            widget.toggled.connect(
                lambda checked, w=widget: w.setText("Enabled" if checked else "Disabled")
            )
            self.fields[key] = widget
            form.addRow(label, widget)

        self.fields["loglevel"] = QComboBox()
        self.fields["loglevel"].addItems(["debug", "info", "warning", "error"])
        self.fields["loglevel"].setCurrentText(str(settings.get("loglevel", "warning")))
        form.addRow("Engine log level", self.fields["loglevel"])

        self.fields["tun_name"] = QLineEdit(str(settings.get("tun_name", "netmod0")))
        form.addRow("TUN interface name", self.fields["tun_name"])
        self.fields["tun_addr"] = QLineEdit(str(settings.get("tun_addr", "10.55.0.2/30")))
        form.addRow("TUN address", self.fields["tun_addr"])

        self.fields["root_backend"] = QComboBox()
        self.fields["root_backend"].addItems(["auto", "pkexec", "sudo", "none"])
        self.fields["root_backend"].setCurrentText(str(settings.get("root_backend", "auto")))
        form.addRow("Privilege helper", self.fields["root_backend"])

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def accept(self) -> None:
        values: Dict[str, Any] = {}
        for key, widget in self.fields.items():
            if isinstance(widget, QSpinBox):
                values[key] = widget.value()
            elif isinstance(widget, QComboBox):
                values[key] = widget.currentText()
            elif isinstance(widget, QLineEdit):
                values[key] = widget.text().strip()
            elif isinstance(widget, QPushButton):
                values[key] = widget.isChecked()
        self.controller.settings.update(values)
        super().accept()


class MainWindow(QMainWindow):
    def __init__(self, controller: Controller):
        super().__init__()
        self.controller = controller
        self.setWindowTitle("NetMod Linux")
        self.setWindowIcon(icon("power", "#22c7d6", 32))
        self.resize(1030, 720)
        self.setStyleSheet(QSS)
        self._action_thread: Optional[QThread] = None
        self._ping_thread: Optional[QThread] = None
        self._shown_logs = 0

        self._build_ui()
        self._build_menu()
        self._build_tray()
        self.refresh_profiles()
        self._render_state()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(500)

    # ------------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---------------------------------------------------------- sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(270)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 18, 14, 18)
        side.setSpacing(10)

        logo = QLabel("◈  NetMod")
        logo.setObjectName("title")
        subtitle = QLabel("LINUX EDITION  ·  v" + app_version())
        subtitle.setObjectName("subtitle")
        side.addWidget(logo)
        side.addWidget(subtitle)
        side.addSpacing(10)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search profiles…")
        self.search.textChanged.connect(self.refresh_profiles)
        side.addWidget(self.search)

        self.profile_list = QListWidget()
        self.profile_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.profile_list.currentItemChanged.connect(self._on_profile_changed)
        self.profile_list.itemDoubleClicked.connect(lambda _: self.connect_action())
        side.addWidget(self.profile_list, stretch=1)

        buttons = QHBoxLayout()
        add = QPushButton(icon("add"), " Import")
        add.clicked.connect(self.import_action)
        remove = QPushButton(icon("remove"), " Remove")
        remove.clicked.connect(self.remove_action)
        ping = QPushButton(icon("refresh"), " Ping")
        ping.clicked.connect(self.ping_action)
        for button in (add, remove, ping):
            button.setToolTip(button.text().strip())
            buttons.addWidget(button)
        side.addLayout(buttons)
        root.addWidget(sidebar)

        # ---------------------------------------------------------- content
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        root.addWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(16)

        header = QHBoxLayout()
        self.profile_name = QLabel("No profile selected")
        self.profile_name.setObjectName("profileName")
        self.badge = QLabel("—")
        self.badge.setObjectName("badge")
        self.status = QLabel("Disconnected")
        self.status.setObjectName("statusDisconnected")
        header.addWidget(self.profile_name)
        header.addWidget(self.badge)
        header.addStretch(1)
        header.addWidget(self.status)
        layout.addLayout(header)

        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 18, 20, 18)
        card_layout.setSpacing(12)

        self.connect_button = QPushButton("CONNECT")
        self.connect_button.setObjectName("connectButton")
        self.connect_button.setMinimumHeight(58)
        self.connect_button.clicked.connect(self._primary_button)
        card_layout.addWidget(self.connect_button)

        modes = QHBoxLayout()
        modes.addWidget(QLabel("Mode"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["socks", "tun"])
        self.mode_combo.setCurrentText(str(self.controller.settings.get("mode", "socks")))
        self.mode_combo.setToolTip(
            "socks: local proxy only · tun: route all traffic (needs root)"
        )
        modes.addWidget(self.mode_combo)
        modes.addStretch(1)
        self.system_proxy_check = QPushButton("Desktop proxy")
        self.system_proxy_check.setCheckable(True)
        self.system_proxy_check.setChecked(
            bool(self.controller.settings.get("system_proxy", True))
        )
        self.system_proxy_check.toggled.connect(self._toggle_system_proxy)
        self._restyle_toggle(self.system_proxy_check)
        modes.addWidget(self.system_proxy_check)
        card_layout.addLayout(modes)

        endpoints = QGridLayout()
        endpoints.addWidget(self._key_label("SOCKS"), 0, 0)
        self.socks_value = self._value_label("-")
        endpoints.addWidget(self.socks_value, 0, 1)
        endpoints.addWidget(self._key_label("HTTP"), 1, 0)
        self.http_value = self._value_label("-")
        endpoints.addWidget(self.http_value, 1, 1)
        card_layout.addLayout(endpoints)
        layout.addWidget(card)

        section = QLabel("CONNECTION STATS")
        section.setObjectName("section")
        layout.addWidget(section)

        grid = QGridLayout()
        grid.setSpacing(12)
        self.stat_labels: Dict[str, QLabel] = {}
        for index, (key, title) in enumerate(
            [
                ("uptime", "Uptime"),
                ("ping", "Latency"),
                ("local_ip", "Local IP"),
                ("public_ip", "Public IP"),
                ("rx", "Downloaded"),
                ("tx", "Uploaded"),
            ]
        ):
            tile = QFrame()
            tile.setObjectName("card")
            tile_layout = QVBoxLayout(tile)
            tile_layout.setContentsMargins(14, 10, 14, 10)
            key_label = self._key_label(title)
            value = self._value_label("—")
            value.setObjectName("bigstat")
            tile_layout.addWidget(key_label)
            tile_layout.addWidget(value)
            self.stat_labels[key] = value
            grid.addWidget(tile, index // 3, index % 3)
        layout.addLayout(grid)

        section2 = QLabel("ENGINE LOG")
        section2.setObjectName("section")
        layout.addWidget(section2)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(160)
        self.log_view.setMaximumHeight(230)
        font = QFont("monospace")
        font.setPointSize(10)
        self.log_view.setFont(font)
        layout.addWidget(self.log_view)
        layout.addStretch(1)

    @staticmethod
    def _key_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("statkey")
        return label

    @staticmethod
    def _value_label(text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("bigstat")
        label.setWordWrap(True)
        return label

    @staticmethod
    def _restyle_toggle(button: QPushButton) -> None:
        button.setObjectName("connectButton" if button.isChecked() else "")
        button.setMinimumWidth(120)
        button.style().polish(button)

    def _build_menu(self) -> None:
        menu = self.menuBar()
        file_menu = menu.addMenu("&File")
        for text, slot in (
            ("Import profiles…", self.import_action),
            ("Import file…", self.import_file_action),
            ("Export profiles…", self.export_action),
        ):
            action = QAction(text, self)
            action.triggered.connect(slot)
            file_menu.addAction(action)
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        view_menu = menu.addMenu("&View")
        settings_action = QAction("Settings…", self)
        settings_action.triggered.connect(self.settings_action)
        view_menu.addAction(settings_action)
        ping_action = QAction("Check latency", self)
        ping_action.triggered.connect(self.ping_action)
        view_menu.addAction(ping_action)

        help_menu = menu.addMenu("&Help")
        about_action = QAction("About NetMod Linux", self)
        about_action.triggered.connect(self.about_action)
        help_menu.addAction(about_action)

    def _build_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(icon("power", "#22c7d6", 32), self)
        from PyQt6.QtWidgets import QMenu

        menu = QMenu()
        show = menu.addAction("Show window")
        show.triggered.connect(self.show)
        toggle = menu.addAction("Connect / Disconnect")
        toggle.triggered.connect(self._primary_button)
        quit_item = menu.addAction("Quit")
        quit_item.triggered.connect(QApplication.instance().quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: self.show()
            if reason == QSystemTrayIcon.ActivationReason.DoubleClick
            else None
        )
        self.tray.show()

    # --------------------------------------------------------------- actions
    def refresh_profiles(self) -> None:
        query = self.search.text().strip().lower()
        selected = self._selected_id()
        self.profile_list.clear()
        for profile in self.controller.profiles:
            if query and query not in profile.name.lower() and query not in profile.server.lower():
                continue
            item = QListWidgetItem(
                f"{profile.name}\n{profile.protocol}  ·  {profile.server}:{profile.port}"
            )
            item.setData(Qt.ItemDataRole.UserRole, profile.id)
            if profile.ping is not None:
                item.setToolTip(f"{profile.name}\nLatency: {profile.ping} ms")
            self.profile_list.addItem(item)
            if profile.id == selected:
                self.profile_list.setCurrentItem(item)
        if self.profile_list.count() and not self.profile_list.currentItem():
            self.profile_list.setCurrentRow(0)
        self._on_profile_changed()

    def _selected_id(self) -> str:
        item = self.profile_list.currentItem()
        return str(item.data(Qt.ItemDataRole.UserRole)) if item else ""

    def _selected_profile(self) -> Optional[Profile]:
        profile_id = self._selected_id()
        return next((p for p in self.controller.profiles if p.id == profile_id), None)

    def _on_profile_changed(self, *_: Any) -> None:
        profile = self._selected_profile()
        if profile:
            self.profile_name.setText(profile.name)
            self.badge.setText(profile.protocol)
            self.status.setToolTip(f"{profile.server}:{profile.port}")
        else:
            self.profile_name.setText("No profile selected")
            self.badge.setText("—")

    def _primary_button(self) -> None:
        if self.controller.state == "connected":
            self._start_action("disconnect", None)
        else:
            profile = self._selected_profile()
            if profile is None:
                QMessageBox.information(self, "NetMod", "Import or select a profile first.")
                return
            self._start_action("connect", profile)

    def connect_action(self) -> None:
        if self.controller.state != "connected":
            self._primary_button()

    def _start_action(self, action: str, profile: Optional[Profile]) -> None:
        if self._action_thread is not None:
            return
        self.connect_button.setEnabled(False)
        self.connect_button.setText("WORKING…")
        thread = QThread(self)
        worker = ActionWorker(
            self.controller, action, profile, self.mode_combo.currentText()
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_action_finished)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(lambda: setattr(self, "_action_thread", None))
        self._action_thread = thread
        thread.start()

    def _on_action_finished(self, ok: bool, error: str) -> None:
        self.connect_button.setEnabled(True)
        self._render_state()
        if not ok and error:
            QMessageBox.warning(self, "Connection failed", error)

    def import_action(self) -> None:
        dialog = ImportDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            profiles = dialog.profiles()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Import", str(exc))
            return
        if not profiles:
            QMessageBox.information(self, "Import", "No profiles found in that text.")
            return
        count = self.controller.add_profiles(profiles)
        self.refresh_profiles()
        self.controller.log(f"Imported {count} profile(s), {len(profiles) - count} duplicate(s)")
        QMessageBox.information(
            self, "Import", f"Added {count} profile(s) from {len(profiles)} found."
        )

    def import_file_action(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import config file",
            str(Path.home()),
            "Config files (*.json *.conf *.txt *.nm);;All files (*)",
        )
        if not path:
            return
        try:
            profiles = parsers.parse_file(path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Import", str(exc))
            return
        count = self.controller.add_profiles(profiles)
        self.refresh_profiles()
        QMessageBox.information(self, "Import", f"Added {count} profile(s).")

    def export_action(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export profiles", str(Path.home() / "netmod-profiles.json"), "JSON (*.json)"
        )
        if not path:
            return
        Path(path).write_text(
            json.dumps(
                {"profiles": [p.to_dict() for p in self.controller.profiles]},
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def remove_action(self) -> None:
        profile = self._selected_profile()
        if profile is None:
            return
        reply = QMessageBox.question(
            self,
            "Remove profile",
            f"Remove '{profile.name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.controller.remove_profile(profile.id)
            self.refresh_profiles()

    def ping_action(self) -> None:
        if self._ping_thread is not None:
            return
        thread = QThread(self)
        worker = PingWorker(self.controller)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result.connect(self._on_ping_result)
        worker.done.connect(thread.quit)
        worker.done.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(lambda: setattr(self, "_ping_thread", None))
        self._ping_thread = thread
        thread.start()

    def _on_ping_result(self, profile_id: str, ping: object) -> None:
        for index in range(self.profile_list.count()):
            item = self.profile_list.item(index)
            if item.data(Qt.ItemDataRole.UserRole) != profile_id:
                continue
            name = item.text().split("\n")[0]
            detail = f"{ping} ms" if ping is not None else "timeout"
            item.setText(f"{name}\n{detail}")
            break

    def settings_action(self) -> None:
        dialog = SettingsDialog(self.controller, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.mode_combo.setCurrentText(
                str(self.controller.settings.get("mode", "socks"))
            )
            self.system_proxy_check.setChecked(
                bool(self.controller.settings.get("system_proxy", True))
            )
            self._restyle_toggle(self.system_proxy_check)
            self.controller.log("Settings updated")

    def _toggle_system_proxy(self, checked: bool) -> None:
        self.controller.settings.set("system_proxy", checked)
        self._restyle_toggle(self.system_proxy_check)

    def about_action(self) -> None:
        QMessageBox.about(
            self,
            "About NetMod Linux",
            "<b>NetMod Linux</b> v" + app_version()
            + "<p>An independent, open-source Linux VPN client inspired by "
            "NetMod's feature set. It uses Xray-core, WireGuard, DNSTT and "
            "SSH directly; it is not affiliated with or endorsed by NetMod / NetSyna."
            "<p>TUN mode and WireGuard require root access via pkexec or sudo.",
        )

    # ------------------------------------------------------------------ tick
    def _render_state(self) -> None:
        state = self.controller.state
        button = self.connect_button
        if state == "connected":
            button.setText("DISCONNECT")
            button.setObjectName("disconnectButton")
            self.status.setText("Connected")
            self.status.setObjectName("statusConnected")
        elif state == "connecting":
            button.setText("CONNECTING…")
            self.status.setText("Connecting")
            self.status.setObjectName("statusDisconnected")
        elif state == "error":
            button.setText("RETRY")
            button.setObjectName("connectButton")
            self.status.setText("Error")
            self.status.setObjectName("statusError")
        else:
            button.setText("CONNECT")
            button.setObjectName("connectButton")
            self.status.setText("Disconnected")
            self.status.setObjectName("statusDisconnected")
        button.style().polish(button)
        self.status.style().polish(self.status)
        self.profile_name.setText(
            self.controller.profile.name if self.controller.profile else "No profile selected"
        )
        badge = self.controller.profile.protocol if self.controller.profile else "—"
        self.badge.setText(badge)

    def _tick(self) -> None:
        stats = self.controller.stats()
        if self.controller.state != getattr(self, "_last_state", ""):
            self._last_state = self.controller.state
            self._render_state()
        self.stat_labels["uptime"].setText(self._format_uptime(stats["uptime"]))
        self.stat_labels["ping"].setText(
            f"{stats['ping']} ms" if stats["ping"] is not None else "—"
        )
        self.stat_labels["local_ip"].setText(stats["local_ip"])
        self.stat_labels["public_ip"].setText(stats["public_ip"] or "—")
        self.stat_labels["rx"].setText(stats["rx"])
        self.stat_labels["tx"].setText(stats["tx"])
        self.socks_value.setText(stats["socks"])
        self.http_value.setText(stats["http"])

        lines = list(self.controller.logs)
        if len(lines) < self._shown_logs:
            self._shown_logs = 0
            self.log_view.clear()
        if len(lines) > self._shown_logs:
            for line in lines[self._shown_logs :]:
                self.log_view.append(line)
            self._shown_logs = len(lines)
            self.log_view.moveCursor(QTextCursor.MoveOperation.End)

    @staticmethod
    def _format_uptime(seconds: int) -> str:
        if not seconds:
            return "00:00:00"
        hours, remainder = divmod(seconds, 3600)
        minutes, secs = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def closeEvent(self, event: Any) -> None:
        if hasattr(self, "tray") and self.tray.isVisible():
            self.hide()
            event.ignore()
        else:
            self.controller.disconnect()
            event.accept()
