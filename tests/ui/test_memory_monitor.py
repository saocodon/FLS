import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
import unittest

from PySide6.QtWidgets import QApplication

from fls.engine.protocol import CommandKind, MemoryPageResult
from fls.ui.memory_monitor import create_memory_monitor


class MemoryMonitorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_page_read_write_force_and_live_table_actions(self):
        sent = []
        dialog = create_memory_monitor(None, lambda kind, payload: sent.append((kind, payload)))
        try:
            self.assertIn("QTableWidget", dialog.styleSheet())
            self.assertIn("color: #eaf1f3", dialog.styleSheet())
            self.assertIn("QTabBar::tab:selected", dialog.styleSheet())
            dialog.memory_read_button.click()
            self.assertEqual(sent[-1], (CommandKind.READ_MEMORY,
                {"area": "X", "start": 0, "count": 32}))
            dialog.show_page(MemoryPageResult("R", 4, ((255, 255, None), (128, 128, None))))
            self.assertEqual(dialog.memory_table.item(0, 0).text(), "R4")
            self.assertEqual(dialog.memory_table.item(0, 1).text(), "FF / FF")
            dialog.write_address.setText("R10")
            dialog.write_value.setText("-1")
            dialog.write_width.setCurrentText("2")
            dialog.write_signed.setChecked(True)
            dialog.write_button.click()
            self.assertEqual(sent[-1], (CommandKind.WRITE_MEMORY,
                {"address": "R10", "width": 2, "value": -1, "signed": True}))
            frame = SimpleNamespace(forces=(("Y0.0", True),), values={"Y0": (0, 1, None)},
                timer_states=(("TMRB/2", 8, 24, True),), counter_states=(("CTR/1", 3, True),))
            dialog.update_frame(frame)
            self.assertEqual(dialog.force_table.item(0, 0).text(), "Y0.0")
            self.assertEqual(dialog.force_table.item(0, 2).text(), "OFF")
            self.assertEqual(dialog.timer_table.item(0, 2).text(), "24 ms / raw")
            self.assertEqual(dialog.counter_table.item(0, 2).text(), "DONE")
            dialog.force_address.setText("Y0.0")
            dialog.force_off_button.click()
            self.assertEqual(sent[-1], (CommandKind.SET_FORCE,
                {"address": "Y0.0", "value": False}))
        finally:
            dialog.close()


if __name__ == "__main__":
    unittest.main()
