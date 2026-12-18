"""Independent grammar and diagnostic boundary checks for mnemonic input."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class MnemonicValidationTests(unittest.TestCase):
    def test_valid_typed_program_and_invalid_bit_address(self):
        valid = compile_source("SUB 1\nRD X0.7\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertTrue(valid.valid, valid.diagnostics)
        invalid = compile_source("SUB 1\nRD X0.8\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertIn("INVALID_BIT_ADDRESS", {item.code for item in invalid.diagnostics})

    def test_parameter_arities_terminators_and_stack_balance(self):
        missing_operand = compile_source("SUB 1\nRD X0.0\nSUB 24\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertIn("SUB_OPERANDS", {item.code for item in missing_operand.diagnostics})
        missing_end = compile_source("SUB 1\nRD X0.0\nWRT Y0.0")
        self.assertTrue({"MISSING_END2", "MISSING_END"}.issubset(
            {item.code for item in missing_end.diagnostics}))
        unbalanced = compile_source("SUB 1\nRD.STK X0.0\nSUB 2\nSUB 64")
        self.assertIn("STACK_UNBALANCED", {item.code for item in unbalanced.diagnostics})

    def test_duplicate_label_and_unknown_sub_are_distinct(self):
        duplicate = compile_source("SUB 1\nSUB 2\nSUB 69\nL1\nSUB 69\nL1\nSUB 64")
        self.assertIn("DUPLICATE_LABEL", {item.code for item in duplicate.diagnostics})
        unknown = compile_source("SUB 1\nSUB 9999\nSUB 2\nSUB 64")
        self.assertIn("UNKNOWN_SUB", {item.code for item in unknown.diagnostics})

    def test_cnc_load_requires_explicit_fixture(self):
        parsed = compile_source("SUB 1\nRD X0.0\nSUB 41\n0\nSUB 2\nSUB 64")
        self.assertTrue(parsed.valid, parsed.diagnostics)
        session = RuntimeSession()
        with self.assertRaisesRegex(ValueError, "fixture CNC"):
            session.load(parsed.program, MemoryStore(memory_profile().areas))


if __name__ == "__main__":
    unittest.main()
