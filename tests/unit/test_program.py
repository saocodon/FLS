import unittest

from fls.domain.diagnostics import SourceSpan
from fls.domain.program import (CompiledProgram, ControlFlowTarget,
                                FunctionalBlockContinuation, NetworkSource,
                                SourceDocument)


class ProgramModelTests(unittest.TestCase):
    def test_network_and_sub_continuation_keep_source_identity_and_span(self):
        block = FunctionalBlockContinuation(24, SourceSpan(3, 1, 5, 20),
                                           ("SUB 24", "1", "100"), "net-0001")
        network = NetworkSource("net-0001", 1, SourceSpan(1, 1, 5, 20),
                                (";[network]", "RD X0.0", "SUB 24", "1", "100"),
                                "network", (block,), b";[network]\r\nRD X0.0\r\n")
        self.assertEqual(network.blocks[0].span.end_line, 5)
        self.assertEqual(network.source_lines[2], "SUB 24")
        self.assertEqual(network.original_bytes, b";[network]\r\nRD X0.0\r\n")

    def test_compiled_program_freezes_message_context_and_keeps_defaults(self):
        source = "RD X0.0"
        messages = {"A0.0": "alarm"}
        program = CompiledProgram(source, (), message_context=messages)
        messages["A0.1"] = "later"
        self.assertEqual(dict(program.message_context), {"A0.0": "alarm"})
        with self.assertRaises(TypeError):
            program.message_context["A0.2"] = "mutation"

    def test_network_requires_identity_and_source(self):
        with self.assertRaises(ValueError):
            NetworkSource("", 1, SourceSpan(1), ("RD X0.0",))
        with self.assertRaises(ValueError):
            NetworkSource("net-1", None, SourceSpan(1), ())

    def test_dirty_revision_and_control_flow_are_immutable_and_validated(self):
        source = SourceDocument("RD X0.0", edit_revision=3, saved_revision=2)
        self.assertTrue(source.dirty)
        edge = ControlFlowTarget(3, 7, "call", "P1")
        program = CompiledProgram("SUB 64", (), control_flow=(edge,), source_revision=3)
        self.assertEqual(program.control_flow[0].scope_id, "P1")
        with self.assertRaises(ValueError):
            ControlFlowTarget(-1, 0, "jump", "main")
        with self.assertRaises(ValueError):
            SourceDocument("", edit_revision=-1)


if __name__ == "__main__":
    unittest.main()
