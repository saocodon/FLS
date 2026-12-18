"""Minimal mnemonic editor and live Ladder simulator window."""
from __future__ import annotations

import multiprocessing as mp
from queue import Empty
from pathlib import Path
import re
import sys
import time

from fls.ui.cnc_fixture_model import DEFAULT_CNC_FIXTURE_JSON, fixture_from_json


def can_simulate_loaded_source(source: str, loaded_source: str | None, loaded: bool) -> bool:
    """Only allow Simulate when the editor still matches the loaded runtime image."""
    return loaded and loaded_source is not None and source == loaded_source


def should_release_momentary_input(token, application_state, active_state) -> bool:
    """A held UI input must not survive when the application loses activation."""
    return token is not None and application_state != active_state


def required_cnc_fixture_options(source: str) -> frozenset[str]:
    """Return fixture capabilities referenced by the source's CNC SUBs."""
    sub_ids = {int(value) for value in re.findall(
        r"(?im)^\s*SUB\s+(41|42|50|51|52|53|63)\b", source)}
    requirements = {41: "display", 42: "external-input", 50: "position",
                    51: "window", 52: "window", 53: "axis-control", 63: "position"}
    return frozenset(requirements[sub_id] for sub_id in sub_ids)


def explain_missing_cnc_options(options) -> str:
    """Give users a concrete action and plain-language meaning for CNC options."""
    descriptions = {
        "display": "display (SUB 41 DISPB hiển thị thông báo CNC)",
        "window": "window (SUB 51/52 đọc/ghi dữ liệu CNC)",
        "external-input": "external-input (SUB 42 đọc đầu vào CNC)",
        "position": "position (SUB 50/63 dùng dữ liệu vị trí)",
        "axis-control": "axis-control (SUB 53 điều khiển trục giả lập)",
    }
    detail = ", ".join(descriptions.get(option, option) for option in sorted(options))
    return (f"Mạch này cần CNC giả lập: {detail}. Đây là dữ liệu mô phỏng ngoại tuyến, "
            "không kết nối máy CNC thật. Hãy áp dụng fixture trong ‘CNC giả lập…’; "
            "sau đó mạch sẽ được nạp lại.")


def bundled_asset_path(*parts: str) -> Path:
    """Resolve read-only assets both from source and a PyInstaller bundle."""
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return bundle_root.joinpath(*parts)


def observed_scan_period_ms(frame) -> int:
    """Infer the configured virtual scan period from cumulative observation time."""
    return frame.virtual_time_ms // frame.cycle if frame.cycle else 8


def main() -> int:
    try:
        from PySide6.QtCore import Qt, QTimer
        from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QFont, QTextCursor
        from PySide6.QtCore import QUrl
        from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFileDialog,
            QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QTextBrowser, QInputDialog,
            QPushButton, QSplitter, QVBoxLayout, QWidget)
    except ImportError:
        print("Cần cài PySide6 theo requirements.lock trước khi chạy.", file=sys.stderr)
        return 2

    from fls.engine.protocol import Command, CommandKind, enqueue_command, observation_is_current
    from fls.engine.worker import worker_main
    from fls.engine.session import SeedPatch
    from fls.compiler.validator import compile_source
    from fls.domain.addresses import Address
    from fls.domain.fanuc_document import FanucDocument
    from fls.domain.program import NetworkEditHistory
    from fls.instructions.registry import (BASIC_INSTRUCTIONS, FUNCTIONAL_INSTRUCTIONS,
        HIEN_DIRECT_SCHEMAS, INSTRUCTION_METADATA, get_help, get_sub_help)
    from fls.ui.ladder_scene import LadderView, register_ladder_font
    from fls.ui.mnemonic_highlighter import MnemonicHighlighter, manual_pdf_page
    from fls.ui.source_scroll import highlight_current_line, scroll_editor_to_line

    def describe_help_value(value):
        if isinstance(value, dict):
            return "; ".join(f"{key}: {item}" for key, item in value.items())
        if isinstance(value, (list, tuple)):
            return "; ".join(map(str, value))
        return str(value or "")

    class MainWindow(QMainWindow):
        def __init__(self, demo_mode=False, large_demo=False):
            super().__init__()
            self.demo_mode = demo_mode
            self.large_demo = large_demo
            self.demo_waiting_for_input = False
            self.setWindowTitle("FANUC PMC Ladder Simulator — Demo" if demo_mode else "FANUC PMC Ladder Simulator")
            self.resize(1440, 900)
            self.setMinimumSize(1000, 650)
            self.ctx = mp.get_context("spawn")
            self.commands, self.acks, self.frames = self.ctx.Queue(64), self.ctx.Queue(128), self.ctx.Queue(2)
            self.process = self.ctx.Process(target=worker_main,
                args=(self.commands, self.acks, self.frames), daemon=True)
            self.process.start()
            self.command_id = 0
            self.revision = 0
            self.pending = {}
            self.simulating = False
            self.loaded = False
            self.loaded_source = None
            self.source_path = None
            self.fanuc_document = None
            self.fanuc_original_path = None
            self.saved_source = None
            self._shutdown_started = None
            self._allow_close = False
            self.latest_frame = None
            self.displayed_frame = None
            self.last_view_update = 0.0
            self.memory_monitor = None
            self.run_pending = False
            self.cnc_fixtures = None
            self.cnc_revision = 0
            self.seed_patches = ()
            self.input_press_token = None
            self._last_canvas_source_line = None

            sample = bundled_asset_path("examples", "large-logic-300.mnemonic").read_text(encoding="utf-8") if large_demo else (
                      "SUB 1\nRD X0.0\nAND.NOT X0.1\nRD.STK X0.2\nOR.STK\n"
                      "WRT Y0.0\nSUB 2\nSUB 64") if demo_mode else (
                      "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64")
            self.source = QPlainTextEdit(sample)
            self.source.setObjectName("mnemonic")
            self.saved_source = sample
            self.network_edits = NetworkEditHistory(sample)
            self.copied_network = None
            self.source.setFont(QFont("Consolas", 15))
            self.mnemonic_highlighter = MnemonicHighlighter(self.source.document())
            self.source.cursorPositionChanged.connect(lambda: highlight_current_line(self.source))
            highlight_current_line(self.source)
            self.source.setPlaceholderText("Nhập mnemonic FANUC PMC…")
            self.source.textChanged.connect(self._source_changed)
            self.source_badge = QLabel("MNEMONIC · bản nháp")
            self.source_badge.setObjectName("subheading")
            self.ladder = LadderView()
            self.ladder.address_action.connect(self._ladder_action)
            self.ladder.source_line.connect(self._show_line)
            self.ladder.viewport_source_line.connect(self._sync_source_to_ladder)

            self.source_button = QPushButton("Ẩn mnemonic")
            self.source_button.clicked.connect(self._toggle_source)
            open_button = QPushButton("Mở…"); open_button.clicked.connect(self.open_source)
            save_button = QPushButton("Lưu"); save_button.clicked.connect(self.save_source)
            load_button = QPushButton("Nạp mạch"); load_button.setObjectName("primary")
            load_button.clicked.connect(self._load)
            self.sim_button = QPushButton("▶  Simulate")
            self.sim_button.setObjectName("primary")
            self.sim_button.clicked.connect(self._toggle_simulate)
            stop_button = QPushButton("Stop"); stop_button.clicked.connect(self._stop)
            help_button = QPushButton("Trợ giúp"); help_button.clicked.connect(self._show_help)
            memory_button = QPushButton("Bộ nhớ / I/O…"); memory_button.clicked.connect(self._open_memory_monitor)
            self.pacing = QComboBox()
            self.pacing.addItem("Chậm", "slow")
            self.pacing.addItem("Thực", "real")
            self.pacing.addItem("Nhanh", "fast")
            self.pacing.setCurrentIndex(1)

            toolbar = QHBoxLayout()
            toolbar.setSpacing(7)
            for button in (open_button, save_button, load_button, self.source_button):
                toolbar.addWidget(button)
            toolbar.addStretch(1)
            for button in (self.sim_button, stop_button, memory_button, help_button):
                toolbar.addWidget(button)

            source_panel = QWidget()
            source_layout = QVBoxLayout(source_panel)
            source_layout.setContentsMargins(6, 0, 8, 0)
            source_layout.addWidget(self.source_badge)
            source_layout.addWidget(self.source)
            self.source_panel = source_panel

            diagram = QWidget()
            diagram_layout = QVBoxLayout(diagram)
            diagram_layout.setContentsMargins(8, 0, 0, 0)
            top = QHBoxLayout()
            heading = QLabel("LADDER")
            heading.setObjectName("heading")
            top.addWidget(heading)
            self.network_status = QLabel(self.ladder.network_status_at_viewport())
            self.network_status.setObjectName("status")
            self.ladder.network_status_changed.connect(self.network_status.setText)
            top.addWidget(self.network_status)
            top.addStretch(1)
            labels = QComboBox()
            labels.addItems(["Địa chỉ", "Symbol", "Địa chỉ + Symbol", "Địa chỉ + Symbol + Comment"])
            labels.setCurrentIndex(2)
            labels.currentIndexChanged.connect(self.ladder.set_label_mode)
            top.addWidget(labels)
            self.search_input = QLineEdit()
            self.search_input.setPlaceholderText("Địa chỉ / symbol / comment / message")
            self.search_input.setMaximumWidth(300)
            self.search_input.returnPressed.connect(self._search_metadata)
            search_button = QPushButton("Tìm")
            search_button.clicked.connect(self._search_metadata)
            top.addWidget(self.search_input)
            top.addWidget(search_button)
            top.addWidget(QLabel("Chuột phải: Force · Ctrl + cuộn: zoom"))
            diagram_layout.addLayout(top)
            diagram_layout.addWidget(self.ladder, 1)

            self.split = QSplitter(Qt.Orientation.Horizontal)
            self.split.addWidget(source_panel)
            self.split.addWidget(diagram)
            self.split.setSizes([365, 1035])
            self.split.setStretchFactor(1, 1)

            self.input_address = QLineEdit("X0.0")
            self.input_address.setMaximumWidth(130)
            input_on = QPushButton("Input ON")
            input_on.clicked.connect(lambda: self._set_input(True))
            input_off = QPushButton("Input OFF")
            input_off.clicked.connect(lambda: self._set_input(False))
            input_hold = QPushButton()
            input_hold.setText("Hold input")
            input_hold.pressed.connect(self._press_input)
            input_hold.released.connect(self._release_input)
            self.input_hold_button = input_hold
            release = QPushButton("Release all forces")
            release.clicked.connect(lambda: self.send(CommandKind.RELEASE_ALL_FORCES))
            self.status = QLabel("Mở hoặc nhập mnemonic, rồi chọn Nạp mạch.")
            self.status.setObjectName("status")
            self.cnc_status = QLabel("")
            self.cnc_status.setWordWrap(True)
            self.cnc_status.hide()
            self.diagnostics = QPlainTextEdit()
            self.diagnostics.setReadOnly(True)
            self.diagnostics.setMaximumHeight(132)
            self.diagnostics.setFont(QFont("Consolas", 11))
            self.diagnostics.hide()
            io = QHBoxLayout()
            io.addWidget(QLabel("INPUT")); io.addWidget(self.input_address)
            io.addWidget(input_on); io.addWidget(input_off); io.addWidget(input_hold)
            io.addStretch(1); io.addWidget(release)

            central = QWidget()
            layout = QVBoxLayout(central)
            layout.setContentsMargins(12, 10, 12, 8)
            layout.setSpacing(8)
            layout.addLayout(toolbar)
            layout.addWidget(self.split, 1)
            layout.addLayout(io)
            layout.addWidget(self.cnc_status)
            layout.addWidget(self.diagnostics)
            layout.addWidget(self.status)
            self.setCentralWidget(central)
            network_menu = self.menuBar().addMenu("Mạng")
            for label, callback in (("Hoàn tác mạng", self._undo_network_edit),
                                    ("Làm lại mạng", self._redo_network_edit),
                                    ("Sao chép mạng", self._copy_network),
                                    ("Dán mạng", self._paste_network)):
                action = QAction(label, self)
                action.triggered.connect(callback)
                network_menu.addAction(action)
            cnc_menu = self.menuBar().addMenu("CNC giả lập")
            cnc_action = QAction("Cấu hình fixture CNC…", self)
            cnc_action.triggered.connect(self._configure_cnc)
            cnc_menu.addAction(cnc_action)
            advanced_menu = self.menuBar().addMenu("Nâng cao")
            for label, callback in (("Chạy 1 scan…", self._step), ("Reset mô phỏng", self._reset),
                                    ("Nạp giá trị bộ nhớ…", self._configure_memory_seed),
                                    ("Lập lịch xung input…", self._schedule_pulse)):
                action = QAction(label, self)
                action.triggered.connect(callback)
                advanced_menu.addAction(action)
            pacing_menu = advanced_menu.addMenu("Tốc độ scan")
            pacing_group = QActionGroup(self)
            pacing_group.setExclusive(True)
            for label, value in (("Chậm", "slow"), ("Thực", "real"), ("Nhanh", "fast")):
                action = QAction(label, self, checkable=True)
                action.setChecked(value == "real")
                action.triggered.connect(lambda checked=False, v=value: self._set_pacing(v))
                pacing_group.addAction(action)
                pacing_menu.addAction(action)
            self.setStyleSheet("""
                QMainWindow, QWidget { background: #17232c; color: #eaf1f3; }
                QMenuBar { background: #17232c; color: #eaf1f3; }
                QMenuBar::item:selected, QMenu::item:selected { background: #116b4c; }
                QMenu { background: #17232c; color: #eaf1f3; border: 1px solid #465d68; }
                QPushButton { background: #293d49; border: 1px solid #465d68; border-radius: 6px;
                    padding: 9px 13px; font: 13px 'Segoe UI'; }
                QPushButton:hover { background: #354e5b; }
                QPushButton#primary { background: #116b4c; border-color: #31a876; font-weight: 600; }
                QPushButton#primary:hover { background: #18845c; }
                QPlainTextEdit, QLineEdit { background: #0d151b; color: #edf4f5; border: 1px solid #3a505d;
                    border-radius: 5px; padding: 8px; }
                QLabel#heading { font: bold 22px Consolas; }
                QLabel#subheading { color: #a7bbc3; font: bold 13px Consolas; }
                QLabel#status { color: #bed0d5; font: 13px Consolas; padding: 3px; }
                QPlainTextEdit#mnemonic { selection-background-color: #295264; }
                QSplitter::handle { background: #344a56; width: 3px; }
            """)
            self.poller = QTimer(self)
            self.poller.timeout.connect(self.poll)
            self.poller.start(5)
            self.edit_commit_timer = QTimer(self)
            self.edit_commit_timer.setSingleShot(True)
            self.edit_commit_timer.setInterval(500)
            self.edit_commit_timer.timeout.connect(self._commit_network_draft)

        def _press_input(self):
            address = self.input_address.text().strip()
            token = f"ui-input-{id(self)}"
            self.input_press_token = token
            self.send(CommandKind.PRESS_INPUT, {"address": address, "token": token})

        def _release_input(self):
            token, self.input_press_token = self.input_press_token, None
            if token is not None:
                self.send(CommandKind.RELEASE_INPUT, {"token": token})


        def _source_changed(self):
            self.edit_commit_timer.start()
            if self.loaded:
                dirty = self.source.toPlainText() != self.loaded_source
                self.source_badge.setText("MNEMONIC · bản nháp đã sửa" if dirty else "MNEMONIC · bản đã nạp")

        def _commit_network_draft(self):
            text = self.source.toPlainText()
            try:
                committed = self.network_edits.commit_source(text, lambda draft: compile_source(draft).valid)
            except (ValueError, KeyError):
                committed = False
            if committed:
                self.status.setText("A validated edit to one numbered network is ready to load.")

        def _selected_network_id(self):
            source = self.source.toPlainText()
            prefix = source[:self.source.textCursor().position()]
            matches = tuple(re.finditer(r"(?im)^\s*(N\d+)\s*:", prefix))
            return matches[-1].group(1).upper() if matches else None

        def _copy_network(self):
            network_id = self._selected_network_id()
            if not network_id:
                self.status.setText("Place the cursor inside a numbered network before copying.")
                return
            try:
                self.copied_network = NetworkEditHistory(self.source.toPlainText()).copy_network(network_id)
                self.status.setText(f"Copied network {network_id}; paste to assign a new identity.")
            except (KeyError, ValueError) as exc:
                self.status.setText(str(exc))

        def _paste_network(self):
            anchor = self._selected_network_id()
            if not anchor or not self.copied_network:
                self.status.setText("Copy a numbered network and place the cursor in the paste anchor first.")
                return
            new_id, accepted = QInputDialog.getText(self, "Paste network", "New network ID (for example N00123):")
            if not accepted:
                return
            history = NetworkEditHistory(self.source.toPlainText())
            try:
                candidate = history.paste_copy(anchor, new_id.strip(), self.copied_network,
                    lambda draft: compile_source(draft).valid)
            except (KeyError, ValueError) as exc:
                QMessageBox.warning(self, "Network paste rejected", str(exc))
                return
            self.network_edits = history
            self.source.setPlainText(candidate)
            self.status.setText(f"Pasted network as {new_id.strip().upper()}; load the validated draft to refresh Ladder.")

        def _undo_network_edit(self):
            if self.network_edits.can_undo:
                self.edit_commit_timer.stop()
                self.source.setPlainText(self.network_edits.undo())

        def _redo_network_edit(self):
            if self.network_edits.can_redo:
                self.edit_commit_timer.stop()
                self.source.setPlainText(self.network_edits.redo())

        def _toggle_source(self):
            visible = not self.source_panel.isVisible()
            self.source_panel.setVisible(visible)
            self.source_button.setText("Ẩn mnemonic" if visible else "Hiện mnemonic")
            if visible:
                self._last_canvas_source_line = None
                QTimer.singleShot(0, lambda: self._sync_source_to_ladder(
                    self.ladder.visible_source_line_at_center()))

        def _sync_source_to_ladder(self, line):
            if line is None or not self.source_panel.isVisible() or line == self._last_canvas_source_line:
                return
            if scroll_editor_to_line(self.source, line):
                self._last_canvas_source_line = line

        def _show_line(self, line):
            if not self.source_panel.isVisible():
                self._toggle_source()
            cursor = self.source.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            cursor.movePosition(QTextCursor.MoveOperation.Down, n=max(0, line - 1))
            self.source.setTextCursor(cursor)
            self.source.setFocus()

        def _search_metadata(self):
            from fls.ui.search import search_source
            hit = search_source(self.source.toPlainText(), self.search_input.text(),
                symbols=self.fanuc_document.symbols if self.fanuc_document else {},
                messages=self.fanuc_document.messages if self.fanuc_document else {})
            if hit is None:
                self.status.setText("Không tìm thấy địa chỉ, symbol, comment hoặc message phù hợp.")
                return
            self._show_line(hit.line)
            if hit.address:
                source_line = hit.line if hit.category != "message" else None
                QTimer.singleShot(0, lambda address=hit.address, line=source_line:
                                  self.ladder.scroll_to_address(address, line))
            self.status.setText(f"Kết quả {hit.category} · {hit.address or 'source'} · dòng {hit.line}")

        def _load(self):
            required_options = required_cnc_fixture_options(self.source.toPlainText())
            configured_options = set(self.cnc_fixtures.options) if self.cnc_fixtures else set()
            missing_options = required_options - configured_options
            if missing_options:
                self.status.setText(explain_missing_cnc_options(missing_options))
                self._configure_cnc(continue_load=True)
                return
            payload = {"source": self.source.toPlainText()}
            payload["seed_patches"] = self.seed_patches
            payload["pacing"] = self.pacing.currentData()
            if self.fanuc_document:
                payload.update(profile=self.fanuc_document.profile, messages=self.fanuc_document.messages)
            if self.cnc_fixtures is not None:
                payload["cnc_fixtures"] = self.cnc_fixtures
            self.send(CommandKind.LOAD, payload)

        def _set_pacing(self, value):
            index = self.pacing.findData(value)
            if index >= 0:
                self.pacing.setCurrentIndex(index)

        def _configure_memory_seed(self):
            dialog = QDialog(self)
            dialog.setWindowTitle("Giá trị bộ nhớ ban đầu")
            dialog.resize(520, 360)
            layout = QVBoxLayout(dialog)
            layout.addWidget(QLabel("Mỗi dòng: ĐỊA_CHỈ/KÍCH_THƯỚC=GIÁ_TRỊ · kích thước 1, 2 hoặc 4 byte; số âm dùng bù hai."))
            editor = QPlainTextEdit()
            editor.setPlaceholderText("R700/2=28\nR708/2=-1\nD0/4=1200")
            editor.setPlainText("\n".join(
                f"{patch.area}{patch.start}/{len(patch.data)}=" +
                str(int.from_bytes(patch.data, "little"))
                for patch in self.seed_patches))
            layout.addWidget(editor, 1)
            apply_button = QPushButton("Lưu giá trị cho lần nạp tiếp theo")
            apply_button.clicked.connect(dialog.accept)
            layout.addWidget(apply_button)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            patches = []
            try:
                for line_number, line in enumerate(editor.toPlainText().splitlines(), 1):
                    line = line.strip()
                    if not line:
                        continue
                    match = re.fullmatch(r"([A-Za-z]\d+)/(1|2|4)=(-?\d+)", line)
                    if not match:
                        raise ValueError(f"Dòng {line_number}: dùng dạng R700/2=28")
                    address = Address.parse(match.group(1))
                    value, width = int(match.group(3)), int(match.group(2))
                    data = value.to_bytes(width, "little", signed=value < 0)
                    patches.append(SeedPatch(address.area, address.byte, data))
                ordered = sorted(patches, key=lambda patch: (patch.area, patch.start))
                if any(left.area == right.area and left.start + len(left.data) > right.start
                       for left, right in zip(ordered, ordered[1:])):
                    raise ValueError("Các seed bộ nhớ không được chồng lấn")
            except (ValueError, OverflowError) as exc:
                QMessageBox.warning(self, "Giá trị bộ nhớ không hợp lệ", str(exc))
                return
            self.seed_patches = tuple(patches)
            self.status.setText(f"Đã cấu hình {len(patches)} seed bộ nhớ; nạp lại mạch để áp dụng.")

        def _open_memory_monitor(self):
            from fls.ui.memory_monitor import create_memory_monitor
            if self.memory_monitor is None:
                self.memory_monitor = create_memory_monitor(self, self.send)
            if self.latest_frame is not None:
                self.memory_monitor.update_frame(self.latest_frame)
            self.memory_monitor.show()
            self.memory_monitor.raise_()

        def _configure_cnc(self, continue_load=False):
            dialog = QDialog(self)
            dialog.setWindowTitle("Dữ liệu CNC giả lập")
            layout = QVBoxLayout(dialog)
            layout.addWidget(QLabel(
                "Fixture là phản hồi CNC giả lập ngoại tuyến, không kết nối máy thật. "
                "HIEN.txt cần option display (thông báo DISPB) và window (dữ liệu WINDR). "
                "WINDR/0 cần phản hồi định danh hệ thống 14 byte; mặc định là SIMULATED-0i-F. "
                "Hãy chỉnh response/tọa độ theo tình huống muốn thử; giá trị mẫu chỉ để mô phỏng."))
            editor = QPlainTextEdit()
            editor.setMinimumSize(620, 340)
            editor.setPlainText(DEFAULT_CNC_FIXTURE_JSON)
            layout.addWidget(editor)
            button = QPushButton("Áp dụng fixture")
            button.clicked.connect(dialog.accept)
            layout.addWidget(button)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            try:
                self.cnc_revision += 1
                self.cnc_fixtures = fixture_from_json(editor.toPlainText(), self.cnc_revision)
            except (ValueError, TypeError, KeyError) as exc:
                QMessageBox.warning(self, "Dữ liệu CNC không hợp lệ", str(exc))
                return
            if continue_load:
                self._load()
            elif self.loaded:
                self.send(CommandKind.SET_CNC_FIXTURE, {"fixture": self.cnc_fixtures})
                self.status.setText("Đang gửi fixture CNC mới cho phiên mô phỏng.")
            else:
                self.status.setText("Đã cấu hình CNC giả lập; fixture sẽ được gửi khi nạp mạch.")

        def send(self, kind, payload=None):
            self.command_id += 1
            command = Command(self.command_id, kind, payload or {}, self.revision)
            try:
                enqueued = enqueue_command(self.commands, command)
            except Exception as exc:
                self.status.setText(f"Không gửi được lệnh: {exc}")
                return False
            if not enqueued:
                self.status.setText("Hàng đợi lệnh đang đầy; đợi xác nhận hiện tại rồi thử lại.")
                return False
            self.pending[self.command_id] = kind
            return True

        def _step(self):
            if self.simulating:
                self.status.setText("Pause trước khi chạy một scan riêng.")
                return
            if self.run_pending:
                return
            if not self.loaded:
                self.status.setText("Nạp mạch trước khi chạy.")
                return
            self.run_pending = True
            self.send(CommandKind.RUN, {"cycles": 1})

        def _toggle_simulate(self):
            if self.simulating:
                self.simulating = False
                self.sim_button.setText("▶  Simulate")
                self.status.setText("Đang tạm dừng ở ranh giới scan…")
                self.send(CommandKind.PAUSE)
                return
            if not can_simulate_loaded_source(self.source.toPlainText(), self.loaded_source, self.loaded):
                self.status.setText("Nạp lại bản nháp hiện tại trước khi Simulate.")
                return
            self.simulating = True
            self.sim_button.setText("Ⅱ  Pause")
            self.send(CommandKind.RUN, {"continuous": True})

        def _stop(self):
            self.simulating = False
            self.sim_button.setText("▶  Simulate")
            self.send(CommandKind.STOP)

        def _reset(self):
            self.simulating = False
            self.sim_button.setText("▶  Simulate")
            self.send(CommandKind.RESET)

        def _address_action(self, address, kind, value=None):
            payload = {"address": address}
            if value is not None:
                payload["value"] = value
            self.send(kind, payload)

        def _ladder_action(self, address, action):
            mapping = {
                "force_on": (CommandKind.SET_FORCE, True), "force_off": (CommandKind.SET_FORCE, False),
                "release": (CommandKind.RELEASE_FORCE, None), "input_on": (CommandKind.SET_INPUT, True),
                "input_off": (CommandKind.SET_INPUT, False),
            }
            kind, value = mapping[action]
            self._address_action(address, kind, value)

        def _set_input(self, value):
            self._address_action(self.input_address.text(), CommandKind.SET_INPUT, value)

        def _schedule_pulse(self):
            dialog = QDialog(self)
            dialog.setWindowTitle("Lập lịch xung")
            address = QLineEdit(self.input_address.text())
            start = QLineEdit("0")
            duration = QLineEdit("1")
            form = QVBoxLayout(dialog)
            for label, field in (("Địa chỉ input", address), ("Chu kỳ bắt đầu", start), ("Độ dài (chu kỳ)", duration)):
                form.addWidget(QLabel(label)); form.addWidget(field)
            apply_button = QPushButton("Lập lịch")
            apply_button.clicked.connect(dialog.accept)
            form.addWidget(apply_button)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            try:
                payload = {"address": address.text(), "start_cycle": int(start.text()),
                           "duration_cycles": int(duration.text())}
            except ValueError:
                QMessageBox.warning(self, "Xung không hợp lệ", "Chu kỳ và độ dài phải là số nguyên.")
                return
            self.send(CommandKind.SCHEDULE_PULSE, payload)

        def _show_help(self):
            dialog = QDialog(self)
            dialog.setWindowTitle("Instruction catalog · manual references")
            dialog.resize(900, 680)
            layout = QVBoxLayout(dialog)
            picker = QComboBox()
            for name in sorted(BASIC_INSTRUCTIONS):
                picker.addItem(name, ("basic", name))
            for sub_id, entry in sorted(FUNCTIONAL_INSTRUCTIONS.items()):
                picker.addItem(f"{entry['name']} (SUB {sub_id})", ("sub", sub_id))
            for name in sorted(HIEN_DIRECT_SCHEMAS):
                picker.addItem(f"{name} (direct)", ("direct", name))
            content = QTextBrowser()
            content.setOpenExternalLinks(False)
            content.setFont(QFont("Segoe UI", 11))
            manual = QPushButton("Mở trang trong tài liệu PDF")
            selected = {"page": None}
            def update(index):
                kind, key = picker.itemData(index)
                if kind == "basic":
                    info = get_help(key)
                    page = info["manual_page"]
                    content.setMarkdown(f"# {info['name']}\n\n"
                        f"**Cú pháp:** `{info['syntax']}`\n\n"
                        f"**Tham số:** {', '.join(info['parameters']) or 'không có'}\n\n"
                        f"{info['effect']}\n\n**Kết quả:** {info['expected']}\n\n"
                        f"**Nguồn:** {info['manual_section']}, trang in {page} (PDF {manual_pdf_page(page)}).")
                    selected["page"] = info["manual_page"]
                elif kind == "direct":
                    schema = HIEN_DIRECT_SCHEMAS[key]
                    parameters = ", ".join(f"{item['name']}:{item['type']}" for item in schema["parameters"])
                    controls = ", ".join(schema["control_pins_st3_to_st0"]) or "none"
                    pages = schema["manual"]["pages"]
                    page_refs = ", ".join(f"{page} (PDF {manual_pdf_page(page)})" for page in pages)
                    content.setMarkdown(f"# `{schema['mnemonic']}` — direct\n\n"
                        f"**Operands:** {parameters or 'none'}  \n**Condition:** {schema.get('condition', '')}  \n"
                        f"**Control pins (ST3 to ST0):** {controls}\n\n"
                        f"## Effects and flags\n\n{describe_help_value(schema.get('effects'))}\n\n"
                        f"**W1/flags:** {schema['w1'].get('meaning', '')}  \n"
                        f"**Availability:** {describe_help_value(schema.get('availability'))}  \n"
                        f"**Inactive:** {schema.get('inactive_policy', '')}  \n**Reset:** {schema.get('reset_policy', '')}\n\n"
                        f"**Nguồn:** {schema['manual']['section']}, trang in {page_refs}\n\n"
                        f"## Ví dụ\n\n```text\n{schema.get('example', '')}\n```\n\n{schema.get('expected', '')}")
                    selected["page"] = pages[0]
                else:
                    info = get_sub_help(key)
                    metadata = INSTRUCTION_METADATA[key]
                    schema = info.get("schema")
                    params = (", ".join(parameter["type"] for parameter in schema["parameters"])
                              if schema and schema.get("parameters") else
                              ", ".join(metadata.typed_operands) or "schema operands incomplete")
                    controls = (", ".join(schema.get("control_pins_st3_to_st0", ()))
                                if schema and "control_pins_st3_to_st0" in schema else
                                ", ".join(f"{item.get('operation')}:{item.get('pin')}"
                                          for item in metadata.ordered_st))
                    effects = ", ".join(metadata.effects) or "effects incomplete"
                    w1 = (schema["w1"].get("meaning", "not applicable") if schema else
                          ", ".join(metadata.w1_flags) or "manual review pending")
                    pages = schema.get("manual", {}).get("pages", (info["manual_page"],)) if schema else (info["manual_page"],)
                    section = schema.get("manual", {}).get("section", info["manual_section"]) if schema else info["manual_section"]
                    source = f"{section}, trang in " + ", ".join(
                        f"{page} (PDF {manual_pdf_page(page)})" for page in pages)
                    schema_note = f"\nSchema: {schema['arity']} operands, manual-derived" if schema else ""
                    condition = schema.get("condition", "") if schema else ""
                    availability = describe_help_value(schema.get("availability")) if schema else ""
                    inactive = schema.get("inactive_policy", "") if schema else ""
                    reset = schema.get("reset_policy", "") if schema else ""
                    if schema and isinstance(schema.get("effects"), dict):
                        effects = describe_help_value(schema["effects"])
                    example = ""
                    if schema and schema.get("example"):
                        expected = schema.get("expected", "")
                        example = f"\n\n## Ví dụ\n\n```text\n{schema['example']}\n```\n\n{expected}"
                    content.setMarkdown(f"# {info['name']} · SUB {key}\n\n{info['meaning']}\n\n"
                        f"**Operands:** {params}  \n**Condition:** {condition}  \n"
                        f"**Ordered ST:** {controls or 'chưa hoàn chỉnh'}\n\n"
                        f"## Tác động và trạng thái\n\n{effects}\n\n"
                        f"**W1/flags:** {w1}  \n**Availability:** {availability}  \n"
                        f"**Inactive:** {inactive}  \n**Reset:** {reset}\n\n"
                        f"**Support:** {info['support_status']}{schema_note}\n\n"
                        f"{'> Full function-code behavior coverage is still under validation; consult the CNC function catalog.\n\n' if info['support_status'] == 'partially-implemented' else ''}"
                        f"**Nguồn:** {source}{example}")
                    selected["page"] = info["manual_page"]
            def open_manual():
                page = selected["page"]
                if page is None:
                    return
                pdf = bundled_asset_path("docs", "b-64513en-01-fanuc-pmc-programming_compress.pdf")
                url = QUrl.fromLocalFile(str(pdf))
                url.setFragment(f"page={manual_pdf_page(page)}")
                QDesktopServices.openUrl(url)
            manual.clicked.connect(open_manual)
            picker.currentIndexChanged.connect(update); update(0)
            layout.addWidget(picker); layout.addWidget(content); layout.addWidget(manual)
            dialog.exec()

        def poll(self):
            if should_release_momentary_input(self.input_press_token,
                    QApplication.applicationState(), Qt.ApplicationState.ApplicationActive):
                self._release_input()
            try:
                while True:
                    ack = self.acks.get_nowait()
                    kind = self.pending.pop(ack.command_id, None)
                    if kind is CommandKind.RUN:
                        self.run_pending = False
                    self.revision = ack.session_revision
                    result = ack.result
                    from fls.engine.protocol import MemoryPageResult
                    if isinstance(result, MemoryPageResult) and self.memory_monitor is not None:
                        self.memory_monitor.show_page(result)
                    if result is not None and hasattr(result, "diagnostics"):
                        diagnostics = result.diagnostics
                        if diagnostics:
                            from fls.ui.diagnostics_model import format_diagnostics
                            summary, detail = format_diagnostics(diagnostics, self.source.toPlainText())
                            self.status.setText(summary)
                            self.diagnostics.setPlainText(detail)
                            self.diagnostics.show()
                        elif kind is CommandKind.LOAD:
                            self.diagnostics.hide()
                            self.status.setText("Đã nạp sơ đồ. Chọn Simulate để chạy liên tục; dùng Nâng cao → Chạy 1 scan để chạy từng scan.")
                        if kind is CommandKind.LOAD and ack.accepted and result.valid:
                            self.loaded = True
                            self.loaded_source = self.source.toPlainText()
                            self.source_badge.setText("MNEMONIC · bản đã nạp")
                            self.ladder.set_program(result.program)
                            if self.source_panel.isVisible():
                                self._toggle_source()
                    if not ack.accepted:
                        self.simulating = False
                        self.sim_button.setText("▶  Simulate")
                        self.status.setText(ack.message or self.status.text())
                    if kind is CommandKind.LOAD and ack.accepted and result is not None and result.valid and self.demo_mode:
                        self.demo_waiting_for_input = True
                        self._address_action("X0.0", CommandKind.SET_INPUT, True)
                    elif kind is CommandKind.SET_INPUT and ack.accepted and self.demo_mode and self.demo_waiting_for_input:
                        self.demo_waiting_for_input = False
                        QTimer.singleShot(120, self._toggle_simulate)
                        QTimer.singleShot(1600, lambda: self._address_action("X0.0", CommandKind.SET_INPUT, False))
                        demo_branch_input = "X0.1" if self.large_demo else "X0.2"
                        QTimer.singleShot(1850, lambda: self._address_action(demo_branch_input, CommandKind.SET_INPUT, True))
                        if self.large_demo:
                            QTimer.singleShot(2350, lambda: self._address_action("X0.1", CommandKind.SET_INPUT, False))
                        QTimer.singleShot(3200, lambda: self._address_action("Y0.0", CommandKind.SET_FORCE, True))
                        QTimer.singleShot(5200, lambda: self._address_action("Y0.0", CommandKind.RELEASE_FORCE))
                    elif kind is CommandKind.SET_FORCE and ack.accepted and self.demo_mode:
                        QTimer.singleShot(250, lambda: self.ladder.show_context_menu_for_address("Y0.0"))
            except (Empty, OSError, ValueError):
                pass
            try:
                frame = self.frames.get_nowait()
                while True:
                    try:
                        frame = self.frames.get_nowait()
                    except Empty:
                        break
                if observation_is_current(frame, self.revision):
                    self.latest_frame = frame
            except (Empty, OSError, ValueError):
                pass
            frame = self.latest_frame
            if frame is not None and not observation_is_current(frame, self.revision):
                frame = None
            now = time.monotonic()
            if frame is not None and frame is not self.displayed_frame and (
                    not self.simulating or now - self.last_view_update >= 0.05):
                if frame.fault:
                    self.simulating = False
                    self.sim_button.setText("▶  Simulate")
                self.displayed_frame = frame
                self.last_view_update = now
                self.ladder.set_frame(frame)
                if self.memory_monitor is not None and self.memory_monitor.isVisible():
                    self.memory_monitor.update_frame(frame)
                if frame.displayed_messages or frame.cnc_fixture_revision is not None:
                    sections = []
                    if frame.displayed_messages:
                        sections.append(" | ".join(
                            f"{address}: {message}" if message else address
                            for address, message in frame.displayed_messages))
                    if frame.cnc_fixture_revision is not None:
                        source = ", ".join(frame.cnc_fixture_provenance) or "nguồn chưa khai báo"
                        options = ", ".join(frame.cnc_fixture_options) or "chưa bật option"
                        sections.append(f"fixture r{frame.cnc_fixture_revision} · {options} · {source}")
                    if frame.cnc_states:
                        from fls.ui.cnc_fixture_model import format_cnc_states
                        sections.extend(format_cnc_states(frame.cnc_states).splitlines())
                    if frame.cnc_results:
                        from fls.ui.cnc_fixture_model import format_cnc_results
                        sections.extend(format_cnc_results(frame.cnc_results).splitlines())
                    self.cnc_status.setText("CNC giả lập · " + " · ".join(sections))
                    self.cnc_status.show()
                else:
                    self.cnc_status.hide()
                visible_state = "RUNNING" if self.simulating else frame.state.upper()
                milliseconds_per_scan = observed_scan_period_ms(frame)
                self.status.setText(f"{visible_state}   ·   {milliseconds_per_scan} ms/scan"
                                    + ("   ·   Force: " + ", ".join(f"{a}={'ON' if v else 'OFF'}" for a, v in frame.forces)
                                       if frame.forces else "")
                                    + (f"   ·   {frame.fault}" if frame.fault else ""))

        def open_source(self):
            if not self._confirm_discard():
                return
            path, _ = QFileDialog.getOpenFileName(self, "Mở mnemonic", "",
                "Mnemonic (*.mnemonic *.txt);;Tất cả (*.*)")
            if not path:
                return
            try:
                raw = Path(path).read_bytes()
                document = FanucDocument(raw) if raw.startswith(b"%@A") else None
                source = document.editor_text if document else raw.decode("utf-8-sig")
                if self.loaded:
                    self._stop()
                self.fanuc_document = document
                self.fanuc_original_path = Path(path).resolve() if document else None
                self.ladder.set_symbols(document.symbols if document else {})
                self.source.setPlainText(source)
                self.saved_source = self.source.toPlainText()
                self.network_edits = NetworkEditHistory(self.saved_source)
                self.source_path = path
                self.loaded = False
                self.loaded_source = None
                self.ladder.set_program(None)
                if document:
                    self.status.setText("Đã mở tệp FANUC; đang hiển thị section Ladder. Chọn Nạp mạch để kiểm tra.")
                if not self.source_panel.isVisible():
                    self._toggle_source()
            except (OSError, UnicodeError, ValueError) as exc:
                QMessageBox.critical(self, "Không mở được tệp", str(exc))

        def save_source(self):
            path = None if self.fanuc_document else self.source_path
            if not path:
                path, _ = QFileDialog.getSaveFileName(self, "Lưu mnemonic thành tệp mới" if self.fanuc_document else "Lưu mnemonic", "",
                    "Mnemonic (*.mnemonic);;Text (*.txt)")
            if not path:
                return
            try:
                text = self.source.toPlainText()
                if self.fanuc_document:
                    if (Path(path).resolve() == self.fanuc_original_path or
                            self.source_path and Path(path).resolve() == Path(self.source_path).resolve()):
                        raise ValueError("Hãy chọn tệp mới để giữ nguyên tệp FANUC gốc.")
                    if text != self.fanuc_document.editor_text:
                        result = compile_source(text, profile_context=self.fanuc_document.profile,
                                                message_context=self.fanuc_document.messages,
                                                cnc_fixtures=self.cnc_fixtures)
                        if not result.valid:
                            first = next((d for d in result.diagnostics if d.severity.value == "error"), result.diagnostics[0])
                            raise ValueError("Invalid Ladder export: " + first.message)
                    changes = self.fanuc_document.network_diff(text)
                    details = []
                    for change in changes:
                        details.append(f"{change['network_id']} ? {change['before_bytes']} ? {change['after_bytes']} bytes")
                        details.extend(change["diff"])
                    detail_text = "\n".join(details) if details else "No numbered network content changed."
                    detail_text += "\n\nExternal import status: not verified in FANUC LADDER-III."
                    review = QMessageBox(self)
                    review.setWindowTitle("Review FANUC export")
                    review.setIcon(QMessageBox.Icon.Information)
                    review.setText(f"Export {len(changes)} changed network(s) to a new file?")
                    review.setInformativeText("Non-ladder FANUC sections are copied from the original file.")
                    review.setDetailedText(detail_text)
                    review.setStandardButtons(QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Cancel)
                    if review.exec() != QMessageBox.StandardButton.Save:
                        return
                    output = self.fanuc_document.to_bytes(text)
                    Path(path).write_bytes(output)
                    self.fanuc_document = FanucDocument(output, encoding=self.fanuc_document.encoding)
                    self.status.setText("Đã lưu tệp mới. Chưa xác nhận import trong FANUC LADDER-III.")
                else:
                    Path(path).write_text(text, encoding="utf-8", newline="\n")
                self.source_path = path
                self.saved_source = text
                self.network_edits = NetworkEditHistory(text)
            except (OSError, UnicodeError, ValueError) as exc:
                QMessageBox.critical(self, "Không lưu được tệp", str(exc))

        def _confirm_discard(self):
            if self.saved_source is None or self.source.toPlainText() == self.saved_source:
                return True
            answer = QMessageBox.question(self, "Thay đổi chưa lưu", "Bỏ thay đổi mnemonic chưa lưu?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            return answer == QMessageBox.StandardButton.Yes

        def closeEvent(self, event):
            if self._allow_close:
                event.accept()
                return
            if self._shutdown_started is None and not self._confirm_discard():
                event.ignore()
                return
            event.ignore()
            if self._shutdown_started is None:
                self._release_input()
                self._shutdown_started = time.monotonic()
                self.command_id += 1
                try:
                    self.commands.put_nowait(Command(self.command_id, CommandKind.SHUTDOWN, {}, self.revision))
                except Exception:
                    pass
            QTimer.singleShot(40, self.finish_shutdown)

        def finish_shutdown(self):
            if self.process.is_alive() and time.monotonic() - self._shutdown_started < 1.0:
                QTimer.singleShot(40, self.finish_shutdown)
                return
            if self.process.is_alive():
                self.process.terminate()
            self.process.join(timeout=1)
            if self.process.is_alive():
                self.process.kill()
                self.process.join(timeout=1)
            # Queue feeder threads can keep the GUI process alive at interpreter
            # shutdown, especially after an interrupted worker. No commands are
            # sent after this point, so detach and close all parent-owned queues.
            for channel in (self.commands, self.acks, self.frames):
                try:
                    channel.cancel_join_thread()
                    channel.close()
                except (AttributeError, OSError, ValueError):
                    pass
            self._allow_close = True
            self.close()

    mp.freeze_support()
    large_demo = "--large-demo" in sys.argv
    demo_mode = "--demo" in sys.argv or large_demo
    smoke_test = "--smoke-test" in sys.argv
    qt_argv = [argument for argument in sys.argv if argument not in {"--demo", "--large-demo", "--smoke-test"}]
    app = QApplication(qt_argv)
    register_ladder_font()
    window = MainWindow(demo_mode, large_demo)
    window.show()
    if demo_mode:
        QTimer.singleShot(350, window._load)
    if smoke_test:
        # Exercise real Qt window + spawned worker startup/shutdown in CI and quickstart.
        QTimer.singleShot(1200, window.close)
    return app.exec()
