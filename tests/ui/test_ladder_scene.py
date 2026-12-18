"""UI-facing checks for branch drawing, live state, and per-element force menu."""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
from types import SimpleNamespace
import unittest

from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication, QMenu, QPlainTextEdit

from fls.compiler.ladder_graph import Contact, Parallel, Series, build_rungs
from fls.compiler.validator import compile_source
from fls.domain.fanuc_document import SymbolInfo
from fls.ui.ladder_scene import LadderRungItem, LadderView


class LadderSceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        source = Path("examples/branching.mnemonic").read_text(encoding="utf-8")
        result = compile_source(source)
        if not result.valid:
            raise AssertionError(result.diagnostics)
        cls.program = result.program

    def setUp(self):
        self.view = LadderView()
        self.view.resize(1300, 720)
        self.view.set_program(self.program)
        self.view.show()
        self.app.processEvents()

    def tearDown(self):
        self.view.close()
        self.app.processEvents()

    def test_branch_expression_keeps_contacts_and_coil(self):
        rungs = build_rungs(self.program)
        self.assertEqual(len(rungs), 1)
        expression = rungs[0].expression
        self.assertIsInstance(expression, Parallel)
        self.assertIsInstance(expression.children[0], Series)
        self.assertEqual(
            [leaf.address for branch in expression.children
             for leaf in (branch.children if isinstance(branch, Series) else (branch,))],
            ["X0.0", "X0.1", "X0.2"],
        )
        self.assertEqual(rungs[0].coil_address, "Y0.0")
        labels = self.view.label_texts
        self.assertTrue({"X0.0", "X0.1", "X0.2", "Y0.0"}.issubset(labels))

    def test_powered_parallel_path_is_drawn_in_live_color(self):
        self.view.set_frame(SimpleNamespace(
            cycle=1,
            trace=((1, True, True), (2, True, True), (3, True, True), (5, True, True)),
            marks=((1, "executed"), (2, "executed"), (3, "executed"), (5, "executed")),
            values={"X0": (0b00000101, 0b00000101, 0b00000101),
                    "Y0": (1, 1, None)},
            forces=(),
        ))
        self.view.viewport().repaint()
        self.app.processEvents()
        self.assertGreaterEqual(sum(item.last_live_segment_count for item in self.view.rung_items), 10)

    def test_normally_closed_contact_shows_input_on_while_open(self):
        self.view.set_frame(SimpleNamespace(
            cycle=1,
            trace=((1, True, True), (2, False, False), (3, False, False), (5, False, False)),
            marks=((1, "executed"), (2, "executed"), (3, "executed"), (5, "executed")),
            values={"X0": (0b00000010, 0b00000010, 0b00000010), "Y0": (0, 0, None)},
            forces=(),
        ))
        self.assertEqual(self.view.contact_label("X0.1"), "I=1 · OPEN")

    def test_parallel_branch_text_labels_do_not_overlap(self):
        labels = [self.view.address_label_bounds[address] for address in ("X0.0", "X0.1", "X0.2")]
        self.assertEqual(len(labels), 3)
        for i, left in enumerate(labels):
            left_rect = left
            for right in labels[i + 1:]:
                self.assertFalse(left_rect.intersects(right), "Ladder address labels overlap")

    def test_right_click_force_action_targets_the_clicked_address(self):
        target_rect = next(rect for rect, address, _ in self.view.hit_boxes if address == "X0.1")
        point = self.view.mapFromScene(target_rect.center())
        emitted = []
        self.view.address_action.connect(lambda address, action: emitted.append((address, action)))

        class Event:
            def pos(self):
                return point
            def globalPos(self):
                return self_global
        self_global = self.view.viewport().mapToGlobal(point)
        self.view.contextMenuEvent(Event())
        menu = QApplication.activePopupWidget()
        self.assertIsInstance(menu, QMenu)
        next(action for action in menu.actions() if action.text() == "Force ON").trigger()
        self.assertEqual(emitted, [("X0.1", "force_on")])

    def test_find_coil_context_action_jumps_to_matching_output_coil(self):
        result = compile_source("SUB 1\nRD X0.0\nWRT Y0.0\nRD Y0.0\nWRT X0.0\nSUB 2\nSUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        self.view.resize(900, 340)
        self.view.set_program(result.program)
        self.app.processEvents()
        self.view.show_context_menu_for_address("X0.0", self.view.viewport().mapToGlobal(
            self.view.mapFromScene(self.view.hit_boxes[0][0].center())), self.view.rung_items[0])
        menu = QApplication.activePopupWidget()
        self.assertIsInstance(menu, QMenu)
        action = next(action for action in menu.actions() if action.text() == "Find Coil")
        self.assertTrue(action.isEnabled())
        target = self.view._coil_hit_boxes["X0.0"][0][0]
        action.trigger()
        self.app.processEvents()
        viewport_y = self.view.mapFromScene(target.center()).y()
        self.assertLess(abs(viewport_y - self.view.viewport().rect().center().y()), 24)

    def test_program_level_sub_markers_are_rendered_in_the_ladder(self):
        result = compile_source("SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64")
        self.view.set_program(result.program)
        self.assertEqual(len(self.view.section_labels), 3)
        self.assertIn("SUB 1", self.view.section_labels[0])
        self.assertIn("SUB 2", self.view.section_labels[1])
        self.assertIn("SUB 64", self.view.section_labels[2])

    def test_normally_closed_contact_uses_diagonal_contact_bar(self):
        result = compile_source("SUB 1\nRD.NOT X0.0\nWRT Y0.0\nSUB 2\nSUB 64")
        rung = build_rungs(result.program)[0]
        item = LadderRungItem(rung, 800, 200, 688, 220)
        image = QImage(900, 220, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(QColor("#0d151b"))
        painter = QPainter(image)
        item.paint(painter, None)
        painter.end()
        pixel = QColor(image.pixel(246, 111))
        self.assertGreater(pixel.green(), 80)
        self.assertGreater(pixel.blue(), 90)

    def test_timer_sub_is_rendered_inline_between_logic_and_w1_coil(self):
        result = compile_source(
            "SUB 1\nRD X0.0\nSUB 24\n1\n80\nWRT Y20.0\nSUB 2\nSUB 64")
        self.view.set_program(result.program)
        timer_rungs = [item for item in self.view.rung_items if item.function_opcode == "TMRB"]
        self.assertEqual(len(timer_rungs), 1)
        self.assertEqual(timer_rungs[0].function_operands, (1, 80))
        self.assertEqual(timer_rungs[0].rung.coil_address, "Y20.0")

    def test_symbol_display_modes_preserve_program_and_force_state(self):
        program = self.view.program
        info = SymbolInfo("START", "Start button", "Second comment")
        self.view.set_symbols({"X0.0": info})
        item = self.view.rung_items[0]
        self.assertEqual(item.symbols["X0.0"], info)
        for mode in range(4):
            self.view.set_label_mode(mode)
            self.assertEqual(item.label_mode, mode)
            self.assertIs(self.view.program, program)
            self.assertIn("X0.0", self.view.address_hit_boxes)

    def test_address_navigation_keeps_node_identity_and_force_attached(self):
        self.view.set_frame(SimpleNamespace(cycle=1, trace=((1, True, True),),
            marks=((1, "executed"),), values={"X0": (1, 1, 1), "Y0": (0, 0, None)},
            forces=(("X0.0", True),)))
        identities = tuple(id(item) for item in self.view.rung_items)
        for mode in range(4):
            self.view.set_label_mode(mode)
            self.assertTrue(self.view.scroll_to_address("X0.0"))
            self.view.scale(1.02, 1.02)
            self.assertEqual(tuple(id(item) for item in self.view.rung_items), identities)
            self.assertEqual(self.view.frame.forces, (("X0.0", True),))

    def test_address_navigation_targets_the_matching_occurrence_on_canvas(self):
        source = "SUB 1\n" + "\n".join(
            f"RD X0.0\nWRT Y0.{index}" for index in range(8)) + "\nSUB 2\nSUB 64"
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        self.view.resize(900, 340)
        self.view.set_program(result.program)
        self.app.processEvents()
        target_line = 16  # The contact in the eighth rung.
        target = next(rect for rect, address, line in self.view.hit_boxes
                      if address == "X0.0" and line == target_line)
        self.assertTrue(self.view.scroll_to_address("X0.0", target_line))
        self.app.processEvents()
        viewport_y = self.view.mapFromScene(target.center()).y()
        self.assertLess(abs(viewport_y - self.view.viewport().rect().center().y()), 24)

    def test_visible_canvas_center_resolves_to_a_rung_source_line(self):
        source = "SUB 1\n" + "\n".join(
            f"RD X0.{index % 8}\nWRT Y0.{index % 8}" for index in range(8)) + "\nSUB 2\nSUB 64"
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        self.view.resize(900, 340)
        self.view.set_program(result.program)
        self.app.processEvents()
        expected = self.view.rung_items[5].rung.line
        self.view.centerOn(self.view.rung_items[5].sceneBoundingRect().center())
        self.app.processEvents()
        self.assertEqual(self.view.visible_source_line_at_center(), expected)

    def test_inline_metadata_and_network_comment_are_kept_on_ladder_row(self):
        source = ('N00001: RD X0.0 ;(START) "Safety start"\n'
                  '                            ;[guard circuit]\n'
                  'WRT Y0.0\nSUB 1\nSUB 2\nSUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        self.view.set_program(result.program)
        self.view.set_label_mode(3)
        self.assertEqual(self.view.rungs[0].net_comment, "guard circuit")
        self.assertEqual(self.view.rungs[0].network_id, "N00001")
        info = self.view.symbols["X0.0"]
        self.assertEqual((info.inline_symbol, info.inline_comment), ("START", "Safety start"))
        self.assertEqual(info.inline_source_span, (1, 18))

    def test_metadata_conflict_keeps_document_and_inline_values(self):
        source = 'N00001: RD X0.0 ;(INLINE) "Inline comment"\nWRT Y0.0\nSUB 1\nSUB 2\nSUB 64'
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        self.view.set_symbols({"X0.0": SymbolInfo("DOCUMENT", "Document comment")})
        self.view.set_program(result.program)
        info = self.view.symbols["X0.0"]
        self.assertEqual((info.symbol, info.inline_symbol), ("DOCUMENT", "INLINE"))
        self.assertEqual(len(info.source_conflicts), 2)

    def test_qt_editor_preserves_final_newline_for_fanuc_document(self):
        source = " N00001: RD X0.0\n WRT Y0.0\n"
        editor = QPlainTextEdit(source)
        self.assertEqual(editor.toPlainText(), source)


if __name__ == "__main__":
    unittest.main()
