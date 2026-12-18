"""Compact pageable memory, I/O, and force inspector dialog."""


def create_memory_monitor(parent, send):
    from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout,
        QLabel, QLineEdit, QPushButton, QSpinBox, QTabWidget, QTableWidget,
        QTableWidgetItem, QVBoxLayout, QWidget)

    from fls.engine.protocol import CommandKind, MemoryPageResult
    from fls.ui.force_model import ForceTableModel
    from fls.ui.io_model import IoTableModel
    from fls.ui.memory_model import MemoryTableModel
    from fls.ui.timer_counter_model import TimerCounterModel

    class MemoryMonitorDialog(QDialog):
        def __init__(self):
            super().__init__(parent)
            self.setWindowTitle("Memory · I/O · Force")
            self.resize(880, 540)
            self.setStyleSheet("""
                QDialog, QWidget { background: #17232c; color: #eaf1f3; }
                QLabel { color: #eaf1f3; }
                QLineEdit, QSpinBox, QComboBox {
                    background: #0d151b; color: #edf4f5; border: 1px solid #465d68;
                    border-radius: 4px; padding: 5px;
                }
                QComboBox QAbstractItemView {
                    background: #17232c; color: #eaf1f3; selection-background-color: #116b4c;
                }
                QPushButton {
                    background: #293d49; color: #eaf1f3; border: 1px solid #465d68;
                    border-radius: 5px; padding: 6px 10px;
                }
                QPushButton:hover { background: #354e5b; }
                QTabWidget::pane { border: 1px solid #465d68; }
                QTabBar::tab { background: #22343e; color: #c7d6db; padding: 8px 14px; }
                QTabBar::tab:selected { background: #116b4c; color: #ffffff; }
                QTableWidget { background: #0d151b; alternate-background-color: #17232c;
                    color: #eaf1f3; gridline-color: #344a56; selection-background-color: #116b4c; }
                QHeaderView::section { background: #22343e; color: #eaf1f3;
                    border: 1px solid #344a56; padding: 5px; }
            """)
            self.memory_model = None
            self.io_model = None
            self.force_model = ForceTableModel()
            self.timer_counter_model = TimerCounterModel()
            self.tabs = QTabWidget()
            root = QVBoxLayout(self)
            root.addWidget(self.tabs)
            self.memory_table = self._page_tab("X Y F M G N R E A T C K D Z", is_io=False)
            self.io_table = self._page_tab("X Y F M", is_io=True)
            self.tabs.addTab(self.memory_widget, "Memory")
            self.tabs.addTab(self.io_widget, "I/O")
            self.force_widget = QWidget()
            force_layout = QVBoxLayout(self.force_widget)
            controls = QHBoxLayout()
            self.force_address = QLineEdit("Y0.0")
            on = QPushButton("Force ON")
            off = QPushButton("Force OFF")
            release = QPushButton("Release")
            refresh = QPushButton("Refresh")
            self.force_on_button, self.force_off_button, self.force_release_button = on, off, release
            on.clicked.connect(lambda: self._force(True))
            off.clicked.connect(lambda: self._force(False))
            release.clicked.connect(self._release)
            refresh.clicked.connect(lambda: self.update_frame(self._last_frame)
                                    if self._last_frame is not None else None)
            controls.addWidget(self.force_address)
            for button in (on, off, release, refresh):
                controls.addWidget(button)
            force_layout.addLayout(controls)
            self.force_table = QTableWidget(0, 4)
            self.force_table.setHorizontalHeaderLabels(["Address", "Force", "Raw", "Effective"])
            force_layout.addWidget(self.force_table)
            force_page = QHBoxLayout()
            force_previous, force_next = QPushButton("Previous"), QPushButton("Next")
            self.force_page_label = QLabel("Page 1")
            force_previous.clicked.connect(lambda: self._step_force(-1))
            force_next.clicked.connect(lambda: self._step_force(1))
            force_page.addWidget(force_previous); force_page.addWidget(self.force_page_label)
            force_page.addWidget(force_next)
            force_layout.addLayout(force_page)
            self.tabs.addTab(self.force_widget, "Forces")
            self.timer_counter_widget = QWidget()
            tc_layout = QVBoxLayout(self.timer_counter_widget)
            tc_layout.addWidget(QLabel("Seed/current bytes are available in Memory areas T and C."))
            tc_layout.addWidget(QLabel("Timer runtime"))
            self.timer_table = QTableWidget(0, 4)
            self.timer_table.setHorizontalHeaderLabels(["Timer", "Start", "Elapsed / current", "Output"])
            tc_layout.addWidget(self.timer_table)
            tc_layout.addWidget(QLabel("Counter runtime"))
            self.counter_table = QTableWidget(0, 3)
            self.counter_table.setHorizontalHeaderLabels(["Counter", "Current", "Completion"])
            tc_layout.addWidget(self.counter_table)
            self.tabs.addTab(self.timer_counter_widget, "Timers / counters")
            self._last_frame = None

        def _page_tab(self, areas_text, *, is_io):
            widget = QWidget()
            layout = QVBoxLayout(widget)
            controls = QHBoxLayout()
            area = QComboBox()
            area.addItems(areas_text.split())
            start = QSpinBox()
            start.setRange(0, 59999)
            count = QComboBox()
            for value in (32, 64, 128, 256):
                count.addItem(str(value), value)
            count.setCurrentIndex(0)
            read = QPushButton("Read page")
            previous, next_button = QPushButton("◀"), QPushButton("▶")
            status = QLabel("Page not read")
            table = QTableWidget(0, 5 if is_io else 4)
            table.setHorizontalHeaderLabels(["Address", "Raw", "Effective", "Sampled", "Bits"]
                                            if is_io else
                                            ["Address", "Hex", "Unsigned", "Signed"])
            controls.addWidget(QLabel("Area")); controls.addWidget(area)
            controls.addWidget(QLabel("Start")); controls.addWidget(start)
            controls.addWidget(QLabel("Bytes")); controls.addWidget(count)
            controls.addWidget(previous); controls.addWidget(next_button); controls.addWidget(read)
            layout.addLayout(controls)
            layout.addWidget(status)
            layout.addWidget(table, 1)
            if is_io:
                self.io_widget, self.io_area, self.io_start, self.io_count = widget, area, start, count
                self.io_status, self.io_read_button, self.io_previous, self.io_next = status, read, previous, next_button
                self.io_page_number = 0
            else:
                self.memory_widget, self.memory_area, self.memory_start = widget, area, start
                self.memory_count, self.memory_status, self.memory_table = count, status, table
                self.memory_read_button, self.memory_previous, self.memory_next = read, previous, next_button
                self.memory_page_number = 0
            read.clicked.connect(lambda: self._read_page(is_io))
            previous.clicked.connect(lambda: self._step_page(is_io, -1))
            next_button.clicked.connect(lambda: self._step_page(is_io, 1))
            if not is_io:
                form = QFormLayout()
                self.write_address = QLineEdit("R0")
                self.write_value = QLineEdit("0")
                self.write_width = QComboBox()
                self.write_width.addItems(["1", "2", "4"])
                self.write_signed = QCheckBox("Signed")
                write = QPushButton("Write once")
                write.clicked.connect(self._write_once)
                self.write_button = write
                form.addRow("Address", self.write_address)
                form.addRow("Width", self.write_width)
                form.addRow("Value", self.write_value)
                form.addRow("", self.write_signed)
                form.addRow("", write)
                layout.addLayout(form)
            return table

        def _step_page(self, is_io, direction):
            start = self.io_start if is_io else self.memory_start
            count = self.io_count if is_io else self.memory_count
            page_name = "io_page_number" if is_io else "memory_page_number"
            page = max(0, start.value() // count.currentData() + direction)
            setattr(self, page_name, page)
            start.setValue(page * count.currentData())
            self._read_page(is_io)

        def _step_force(self, direction):
            self.force_model.set_page(self.force_model.page + direction)
            self.force_page_label.setText(f"Page {self.force_model.page + 1} / {self.force_model.page_count}")
            self._render_forces()

        def _read_page(self, is_io):
            area = self.io_area if is_io else self.memory_area
            start = self.io_start if is_io else self.memory_start
            count = self.io_count if is_io else self.memory_count
            send(CommandKind.READ_MEMORY, {"area": area.currentText(), "start": start.value(),
                                           "count": count.currentData()})

        def _write_once(self):
            try:
                value = int(self.write_value.text().strip(), 0)
            except ValueError:
                self.memory_status.setText("Value must be a decimal or 0x hexadecimal integer")
                return
            send(CommandKind.WRITE_MEMORY, {"address": self.write_address.text().strip(),
                "width": int(self.write_width.currentText()), "value": value,
                "signed": self.write_signed.isChecked()})

        def _force(self, value):
            send(CommandKind.SET_FORCE, {"address": self.force_address.text().strip(), "value": value})

        def _release(self):
            send(CommandKind.RELEASE_FORCE, {"address": self.force_address.text().strip()})

        def show_page(self, result):
            if not isinstance(result, MemoryPageResult):
                return
            values = result.values
            is_io = result.area in {"X", "Y", "F", "M"}
            table = self.io_table if is_io else self.memory_table
            table.setRowCount(len(values))
            if is_io:
                self.io_model = IoTableModel(result.area, result.start,
                    result.start + len(values) - 1, page_size=len(values))
                self.io_model.update({f"{result.area}{result.start + offset}": value
                                      for offset, value in enumerate(values)})
                rows = self.io_model.rows()
                for row_no, row in enumerate(rows):
                    cells = (row.address, self._byte(row.raw), self._byte(row.effective),
                             self._byte(row.sampled), row.bits)
                    for col, cell in enumerate(cells):
                        table.setItem(row_no, col, QTableWidgetItem(cell))
                self.io_status.setText(f"{result.area}{result.start}–{result.start + len(values) - 1}")
            else:
                self.memory_model = MemoryTableModel(result.area, result.start,
                    result.start + len(values) - 1, page_size=len(values))
                self.memory_model.set_page_bytes(result.start, bytes(value[0] for value in values))
                rows = self.memory_model.rows()
                for row_no, row in enumerate(rows):
                    raw, effective, sampled = values[row_no]
                    cells = (row.address, f"{row.raw_hex} / {effective:02X}",
                             str(row.unsigned), str(row.signed))
                    for col, cell in enumerate(cells):
                        table.setItem(row_no, col, QTableWidgetItem(cell))
                self.memory_status.setText(f"{result.area}{result.start}–{result.start + len(values) - 1}")

        @staticmethod
        def _byte(value):
            return "—" if value is None else f"{value:02X}"

        def update_frame(self, frame):
            self._last_frame = frame
            self.force_model.update(frame.forces, frame.values)
            self.force_page_label.setText(f"Page {self.force_model.page + 1} / {self.force_model.page_count}")
            self._render_forces()
            self.timer_counter_model.update(frame.timer_states, frame.counter_states)
            self._render_runtime_table(self.timer_table, self.timer_counter_model.timers,
                lambda row: (row.name, row.start_or_register, row.elapsed_or_current, row.output))
            self._render_runtime_table(self.counter_table, self.timer_counter_model.counters,
                lambda row: (row.name, row.current, row.complete))

        @staticmethod
        def _render_runtime_table(table, rows, project):
            table.setRowCount(len(rows))
            for row_no, row in enumerate(rows):
                for col, value in enumerate(project(row)):
                    table.setItem(row_no, col, QTableWidgetItem(value))

        def _render_forces(self):
            rows = self.force_model.rows()
            self.force_table.setRowCount(len(rows))
            for row_no, row in enumerate(rows):
                values = (row.address, "ON" if row.value else "OFF",
                          "—" if row.raw is None else ("ON" if row.raw else "OFF"),
                          "—" if row.effective is None else ("ON" if row.effective else "OFF"))
                for col, value in enumerate(values):
                    self.force_table.setItem(row_no, col, QTableWidgetItem(value))

    return MemoryMonitorDialog()
