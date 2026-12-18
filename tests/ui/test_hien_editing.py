import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import unittest

from fls.compiler.ladder_graph import Contact, Parallel, Rung
from fls.domain.diagnostics import SourceSpan
from fls.domain.program import CompiledProgram, Instruction
from fls.ui.ladder_scene import rung_edit_targets


class HienEditingTargetTests(unittest.TestCase):
    def test_rendered_rung_exposes_source_targets_for_contacts_branch_coil_block_and_comment(self):
        instructions = (
            Instruction("RD", (), SourceSpan(2)),
            Instruction("OR", (), SourceSpan(3)),
            Instruction("TMR", (), SourceSpan(4)),
            Instruction("WRT", (), SourceSpan(5)),
        )
        program = CompiledProgram("N1: ; [Safety]\n", instructions)
        rung = Rung(1,
            Parallel((Contact(0, "RD", "X0.0", 2), Contact(1, "OR", "X0.1", 3))),
            3, "WRT", "Y0.0", 5, 2, "TMR", (), (), "Safety", "N1")
        targets = rung_edit_targets(rung, program)
        self.assertIn(("Contact X0.0 · line 2", 2), targets)
        self.assertIn(("Contact X0.1 · line 3", 3), targets)
        self.assertIn(("Branch logic · line 3", 3), targets)
        self.assertIn(("Coil Y0.0 · line 5", 5), targets)
        self.assertIn(("TMR block / operand · line 4", 4), targets)
        self.assertIn(("Network comment · line 1", 1), targets)


if __name__ == "__main__":
    unittest.main()
