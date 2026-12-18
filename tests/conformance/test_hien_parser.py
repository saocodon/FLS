"""Corpus grammar and recovery checks for the supplied FANUC HIEN program."""
from collections import Counter
from pathlib import Path
import re
import unittest

from fls.compiler.parser import parse
from fls.compiler.validator import compile_source
from fls.domain.fanuc_document import FanucDocument
from fls.instructions.registry import (HIEN_FORM_SCHEMAS, HIEN_RUNTIME_DISPATCH,
    resolve_hien_runtime_opcode, validate_hien_form_schemas)


ROOT = Path(__file__).resolve().parents[2]
HIEN_SUBS = {1, 2, 5, 6, 8, 14, 15, 16, 23, 24, 25, 27, 31, 32,
             36, 37, 40, 41, 51, 58, 64, 65, 71, 72}


class HienParserConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = FanucDocument((ROOT / "HIEN.txt").read_bytes())
        cls.source = cls.document.editor_text
        cls.instructions, cls.parse_diagnostics = parse(cls.source)

    def test_all_26_corpus_forms_have_manual_linked_operand_control_and_w1_schemas(self):
        validate_hien_form_schemas()
        self.assertEqual(len(HIEN_FORM_SCHEMAS), 26)
        for item in HIEN_FORM_SCHEMAS:
            with self.subTest(form=item["mnemonic"]):
                self.assertTrue(item["parameters"] or item["arity"] == 0 or item["kind"] == "direct")
                self.assertIsInstance(item["control_pins_st3_to_st0"], list)
                self.assertIn("present", item["w1"])
                self.assertTrue(item["manual"]["pages"])
        by_id = {item.get("sub_id"): item for item in HIEN_FORM_SCHEMAS if item["kind"] == "sub"}
        self.assertEqual(by_id[27]["arity"], {"minimum": 5, "maximum": 260})
        self.assertEqual(by_id[41]["parameters"][0]["legacy_compatibility_range"], [1, 2000])
        direct = {item["mnemonic"]: item for item in HIEN_FORM_SCHEMAS if item["kind"] == "direct"}
        self.assertEqual(direct["TMR"]["arity"], 1)
        self.assertEqual(direct["DEC"]["arity"], 2)

    def test_non_cnc_hien_subs_route_through_the_shared_runtime_registry(self):
        expected = HIEN_SUBS
        self.assertEqual(set(HIEN_RUNTIME_DISPATCH), expected)
        by_id = {item["sub_id"]: item["mnemonic"] for item in HIEN_FORM_SCHEMAS
                 if item["kind"] == "sub"}
        for sub_id in sorted(expected):
            with self.subTest(sub_id=sub_id):
                self.assertEqual(resolve_hien_runtime_opcode(sub_id, by_id[sub_id]), by_id[sub_id])
        with self.assertRaisesRegex(RuntimeError, "no runtime handler"):
            resolve_hien_runtime_opcode(0, "NOP")
        with self.assertRaisesRegex(RuntimeError, "expected"):
            resolve_hien_runtime_opcode(24, "TMR")

    def test_hien_file_compiles_with_all_696_networks_and_26_forms(self):
        networks = re.findall(r"^\s*N\d{5}:", self.source, re.MULTILINE | re.IGNORECASE)
        self.assertEqual(len(networks), 696)
        self.assertEqual(set(HIEN_SUBS), {item.sub_id for item in self.instructions if item.sub_id in HIEN_SUBS})
        counts = Counter(item.opcode for item in self.instructions)
        self.assertEqual(counts["TMR"], 51)
        self.assertEqual(counts["DEC"], 55)
        self.assertFalse(self.parse_diagnostics)
        result = compile_source(self.source, profile_context=self.document.profile,
                                message_context=self.document.messages)
        self.assertTrue(result.valid, result.diagnostics)
        self.assertEqual(len(result.diagnostics), 0)
        self.assertFalse({"UNKNOWN_SUB", "UNSUPPORTED_SUB", "FEATURE_DEFERRED_CNC",
                          "STACK_UNDERFLOW", "STACK_OVERFLOW", "STACK_UNBALANCED"} &
                         {item.code for item in result.diagnostics})

    def test_direct_timer_and_decrement_continuation_spans_are_exact(self):
        timers = [item for item in self.instructions if item.opcode == "TMR"]
        decrements = [item for item in self.instructions if item.opcode == "DEC"]
        self.assertTrue(all(item.span.end_line is None for item in timers))
        self.assertTrue(all(item.span.end_line == item.span.line + 1 for item in decrements))
        self.assertTrue(all(len(item.source_lines) == 2 for item in decrements))

    def test_malformed_variable_block_recovers_at_next_basic_instruction(self):
        source = ("SUB 1\nRD X0.0\nSUB 27\n1\n2\nR0\nR10\n42\n"
                  "WRT Y0.0\nSUB 2\nSUB 64")
        instructions, diagnostics = parse(source)
        operand_error = next(item for item in diagnostics if item.code == "SUB_OPERANDS")
        self.assertEqual(operand_error.span.line, 3)
        self.assertEqual({item.code for item in diagnostics}, {"SUB_OPERANDS"})
        self.assertIn("WRT", [item.opcode for item in instructions])

    def test_direct_forms_retain_inline_comment_source_text(self):
        instructions, diagnostics = parse(
            "N00001: TMR 7 ; timer rung\nN00002: DEC R0 ; decrement\n-511 ; signed value\n")
        self.assertFalse(diagnostics)
        self.assertIn("; timer rung", instructions[0].source_lines[0])
        self.assertIn("; decrement", instructions[1].source_lines[0])
        self.assertIn("; signed value", instructions[1].source_lines[1])


if __name__ == "__main__":
    unittest.main()
