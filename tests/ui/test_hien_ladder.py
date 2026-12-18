"""HIEN full-file Ladder viewport contains all numbered network markers."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path
import re
import unittest
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication

from fls.compiler.validator import compile_source
from fls.domain.fanuc_document import FanucDocument
from fls.ui.ladder_scene import LadderView
from fls.compiler.ladder_graph import Contact, Parallel, Series


ROOT = Path(__file__).resolve().parents[2]


class HienLadderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.document = FanucDocument((ROOT / "HIEN.txt").read_bytes())
        cls.compiled = compile_source(cls.document.editor_text, profile_context=cls.document.profile,
                                     message_context=cls.document.messages)

    def test_view_has_all_696_numbered_network_sections_and_metadata(self):
        self.assertTrue(self.compiled.valid, self.compiled.diagnostics)
        network_ids = set(re.findall(r"^\s*(N\d+):", self.document.editor_text, re.MULTILINE))
        self.assertEqual(len(network_ids), 696)
        view = LadderView()
        view.resize(1366, 768)
        view.set_symbols(self.document.symbols)
        view.set_program(self.compiled.program)
        view.show()
        self.app.processEvents()
        try:
            network_labels = [label for label in view.section_labels if re.match(r"N\d+", label)]
            self.assertEqual(len(network_labels), 696)
            self.assertEqual(view.network_count, 696)
            self.assertTrue(view.network_status_at_viewport().startswith("NET N"))
            self.assertTrue(view.network_status_at_viewport().endswith("/696"))
            self.assertTrue(any("N00010" in label and "1ST MAG CCW and OUT" in label
                                for label in network_labels))
            self.assertEqual(len(view.rungs), 714)
            self.assertGreater(len(view.hit_boxes), 1000)
            self.assertTrue(view.symbols["X0.1"].symbol)
            mapped = {rung.coil_index for rung in view.rungs}
            mapped.update(rung.function_index for rung in view.rungs if rung.function_index is not None)
            mapped.update(contact.index for rung in view.rungs
                          for expression in ((rung.expression,) + rung.control_inputs)
                          for contact in self.contacts(expression))
            active_sub_indexes = {index for index, instruction in enumerate(self.compiled.program.instructions)
                                  if instruction.sub_id in {3, 4, 5, 6, 8, 14, 15, 16, 23, 24, 25, 27, 31, 32,
                                                           36, 37, 40, 41, 51, 58, 64, 65, 71, 72}}
            self.assertTrue(active_sub_indexes.issubset(mapped | {
                index for index, instruction in enumerate(self.compiled.program.instructions)
                if instruction.opcode in {"END1", "END2", "END", "SP", "SPE"}}))
            structural = {1, 2, 48, 64, 70, 71, 72}
            all_hien_blocks = {index for index, instruction in enumerate(self.compiled.program.instructions)
                               if instruction.sub_id is not None and instruction.sub_id not in structural}
            self.assertTrue(all_hien_blocks.issubset(mapped),
                            sorted((index, self.compiled.program.instructions[index].sub_id)
                                   for index in all_hien_blocks - mapped))
            node_ids = tuple(rung.node_id for rung in view.rungs)
            self.assertEqual(len(node_ids), len(set(node_ids)))
            self.assertTrue(all(rung.input_pins for rung in view.rungs if rung.expression is not None))
            view.set_frame(SimpleNamespace(cycle=1, trace=(), marks=(), values={}, forces=()))
            self.assertEqual(tuple(rung.node_id for rung in view.rungs), node_ids)
            for mode in range(4):
                view.set_label_mode(mode)
                self.assertIs(view.program, self.compiled.program)
                for item in view.rung_items:
                    bounds = list(item.label_bounds.values())
                    for left in range(len(bounds)):
                        self.assertFalse(any(bounds[left].intersects(right) for right in bounds[left + 1:]))
        finally:
            view.close()
            self.app.processEvents()

    @staticmethod
    def contacts(expression):
        if isinstance(expression, Contact):
            return (expression,)
        if isinstance(expression, (Parallel, Series)):
            return tuple(contact for child in expression.children
                         for contact in HienLadderTests.contacts(child))
        return ()


if __name__ == "__main__":
    unittest.main()
