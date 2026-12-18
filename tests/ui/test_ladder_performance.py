"""Structural performance checks for viewport-based Ladder rendering."""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import gc
import tracemalloc
import unittest
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication
from fls.compiler.validator import compile_source
from fls.ui.ladder_scene import LadderView


class LadderPerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_program(self, count=300):
        lines = []
        for index in range(count):
            lines.extend((f"RD X0.{index % 8}", f"WRT Y{index // 8}.{index % 8}"))
        lines.extend(("SUB 1", "SUB 2", "SUB 64"))
        result = compile_source("\n".join(lines))
        self.assertTrue(result.valid, result.diagnostics)
        return result.program

    def make_frame(self, count, on, forces=()):
        values = {"X0": (255 if on else 0, 255 if on else 0, None)}
        for byte in range((count + 7) // 8):
            values[f"Y{byte}"] = (255 if on else 0, 255 if on else 0, None)
        return SimpleNamespace(cycle=2 if on else 1,
            trace=tuple((2 * i, on, on) for i in range(count)),
            marks=tuple((i, "executed") for i in range(count * 2)),
            values=values, forces=forces)

    def setUp(self):
        self.view = LadderView()
        self.view.resize(1366, 768)
        self.program = self.make_program()
        self.view.set_program(self.program)
        self.view.show()
        self.app.processEvents()

    def tearDown(self):
        self.view.close()
        self.app.processEvents()

    def test_scene_graph_is_bounded_by_rungs_and_static_rails(self):
        self.view.set_frame(self.make_frame(300, True))
        self.assertLessEqual(len(self.view.scene().items()), 306)  # rungs + rails + three visible SUB markers

    def test_transfer_blocks_without_a_coil_are_visible(self):
        result = compile_source('SUB 1\nRD X0.0\nSUB 8\n0001\n1111\nR0\nR10\n'
                                'RD X0.1\nSUB 228\nR1\nR2\nSUB 2\nSUB 64')
        self.assertTrue(result.valid, result.diagnostics)
        self.view.set_program(result.program)
        self.view.viewport().repaint()
        self.app.processEvents()
        self.assertEqual([r.function_opcode for r in self.view.rungs], ['MOVE', 'XCHGB'])
        self.assertTrue(any(item.paint_count for item in self.view.rung_items))

    def test_counter_renders_four_distinct_control_contacts(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nRD.STK X0.1\nRD.STK X0.2\n'
                  'RD.STK X0.3\nSUB 5\n1\nWRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        self.view.set_program(result.program)
        self.view.viewport().repaint()
        self.app.processEvents()
        item = self.view.rung_items[0]
        self.assertEqual([contact.address for contact in item.contacts], ['X0.0', 'X0.1', 'X0.2', 'X0.3'])
        self.assertEqual(len({geometry.y for geometry in item.contact_geometry}), 4)

    def test_call_and_subprogram_section_are_visible(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nSUB 65\nP1\nN00003: SUB 2\n'
                  'N00004: SUB 71\nP1\nN00005: RD X0.1\nWRT Y0.0\nN00006: SUB 72\nN00007: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        self.view.set_program(result.program)
        self.view.viewport().repaint()
        self.app.processEvents()
        self.assertEqual(self.view.rungs[0].function_opcode, 'CALL')
        self.assertTrue(any('SP P1' in label for label in self.view.section_labels))
        self.assertTrue(any('SPE' in label for label in self.view.section_labels))

    def test_frame_updates_keep_geometry_identity_and_view_position(self):
        identities = {id(item) for item in self.view.scene().items()}
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum() // 2)
        scroll = self.view.verticalScrollBar().value()
        zoom = self.view.transform().m11()
        self.view.set_frame(self.make_frame(300, True))
        self.view.set_frame(self.make_frame(300, False))
        self.app.processEvents()
        self.assertEqual({id(item) for item in self.view.scene().items()}, identities)
        self.assertEqual(self.view.verticalScrollBar().value(), scroll)
        self.assertEqual(self.view.transform().m11(), zoom)
        self.assertEqual(self.view.frame_index_builds, 2)

    def test_paint_work_tracks_visible_rungs_as_program_grows(self):
        self.view.set_program(self.make_program(1000))
        self.view.set_frame(self.make_frame(1000, True))
        offscreen = self.view.rung_items[-1]
        self.view.set_frame(self.make_frame(1000, False))
        self.assertEqual(self.view.contact_label("X0.7"), "I=0 · OPEN")
        self.view.viewport().repaint()
        self.app.processEvents()
        initially_painted = sum(item.paint_count > 0 for item in self.view.rung_items)
        self.assertGreater(initially_painted, 0)
        self.assertLess(initially_painted, 1000 // 10)
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
        self.app.processEvents()
        self.assertGreater(offscreen.paint_count, 0)

    def test_offscreen_input_and_force_state_paint_when_rung_returns_to_view(self):
        self.view.set_program(self.make_program(1000))
        last_rung = self.view.rung_items[-1]
        self.assertEqual(last_rung.rung.coil_address, "Y124.7")
        offscreen_force_off = self.make_frame(1000, True, forces=(("Y124.7", False),))
        self.view.set_frame(offscreen_force_off)
        self.assertEqual(last_rung._data["values"]["X0"][1], 255)
        self.assertIn("Y124.7", last_rung._data["forces"])
        self.assertFalse(last_rung._data["forces"]["Y124.7"])
        self.assertEqual(last_rung.paint_count, 0)
        self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
        self.view.viewport().repaint()
        self.app.processEvents()
        self.assertGreater(last_rung.paint_count, 0)
        self.assertIn("Y124.7", last_rung._data["forces"])
        self.assertFalse(last_rung._data["forces"]["Y124.7"])

    def test_python_scene_memory_and_item_count_stabilize_after_ten_scroll_roundtrips(self):
        program = self.make_program(1000)
        tracemalloc.start()
        try:
            self.view.set_program(program)
            self.view.viewport().repaint()
            self.app.processEvents()
            scene_items = len(self.view.scene().items())
            self.assertLessEqual(scene_items, 1005)
            baseline = None
            peak = 0
            for _ in range(10):
                self.view.verticalScrollBar().setValue(self.view.verticalScrollBar().maximum())
                self.view.viewport().repaint()
                self.app.processEvents()
                self.view.verticalScrollBar().setValue(0)
                self.view.viewport().repaint()
                self.app.processEvents()
                gc.collect()
                current, _high = tracemalloc.get_traced_memory()
                peak = max(peak, current)
                if baseline is None:
                    baseline = current
                self.assertEqual(len(self.view.scene().items()), scene_items)
        finally:
            tracemalloc.stop()
        self.assertLessEqual(peak, baseline * 1.10)

    def test_1366_layout_resizes_and_uses_textual_signal_states(self):
        self.view.resize(1366, 768)
        self.app.processEvents()
        self.assertGreaterEqual(self.view.viewport().width(), 1000)
        self.assertGreaterEqual(self.view.viewport().height(), 500)
        self.view.set_frame(self.make_frame(300, True))
        self.assertEqual(self.view.contact_label("X0.0"), "I=1 · CLOSED")
        self.view.set_frame(self.make_frame(300, False))
        self.assertEqual(self.view.contact_label("X0.0"), "I=0 · OPEN")
        self.view.resize(1000, 650)
        self.app.processEvents()
        self.assertGreaterEqual(self.view.viewport().width(), 700)
        self.assertGreaterEqual(self.view.viewport().height(), 400)


if __name__ == "__main__":
    unittest.main()
