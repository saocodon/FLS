from pathlib import Path
import unittest

from fls.compiler.parser import parse
from fls.compiler.lexer import lex
from fls.domain.fanuc_document import FanucDocument


class FanucDocumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = Path("HIEN.txt").read_bytes()
        cls.document = FanucDocument(cls.raw)

    def test_real_file_sections_and_lossless_round_trip(self):
        self.assertEqual([s.name for s in self.document.sections], ["0", "1", "2-C2", "3", "4", "5"])
        self.assertEqual(self.document.to_bytes(self.document.editor_text), self.raw)
        self.assertTrue(self.raw.endswith(b"\x1a"))
        self.assertEqual(len(self.document.symbols), 2199)
        self.assertEqual(self.document.symbols["X0.1"].symbol, "MG2CCW.M")
        self.assertEqual(self.document.symbols["X0.1"].comment1, "MAG2 CCW SWITCH")
        self.assertEqual(sum(bool(s.comment1 or s.comment2) for s in self.document.symbols.values()), 559)
        self.assertEqual(self.document.profile.controller_type, "0i-F PMC(MEM-B)")
        self.assertEqual(self.document.profile.counter_data_type, "BCD")
        self.assertEqual(self.document.profile.encoding_confidence, "utf-8-validated")
        with self.assertRaises(TypeError):
            self.document.profile.parameters["4"] = "changed"
        self.assertEqual(self.document.messages["A0.0"].code, 1000)
        self.assertEqual(self.document.messages["A0.0"].text, "EMERGENCY STOP")
        with self.assertRaises(TypeError):
            self.document.messages["A0.0"] = self.document.messages["A0.0"]

    def test_change_preserves_every_other_byte(self):
        source = self.document.editor_text
        edited = source.replace("RD         X17.7", "RD.NOT     X17.7", 1)
        result = self.document.to_bytes(edited)
        self.assertEqual(result, self.raw.replace(b"RD         X17.7", b"RD.NOT     X17.7", 1))
        self.assertEqual(FanucDocument(result).editor_text, edited)

    def test_unknown_sections_and_non_utf8_bytes_are_preserved(self):
        raw = b"%@A\r\n%@Z\r\n\xff\r\n%\r\n%@3\r\n N00001: RD X0.0\r\n%\r\n%@E\r\n\x1a"
        document = FanucDocument(raw)
        self.assertEqual(document.profile.encoding_confidence, "unknown-legacy-codepage")
        changed = document.to_bytes(document.editor_text.replace("X0.0", "X0.1"))
        self.assertEqual(changed, raw.replace(b"X0.0", b"X0.1"))

    def test_mixed_newlines_and_unchanged_blank_lines_are_preserved(self):
        raw = b"%@A\n%@3\r\n N00001: RD X0.0\n\r\n WRT Y0.0\r\n%\n%@E\n\x1a"
        document = FanucDocument(raw)
        self.assertEqual(document.to_bytes(document.editor_text), raw)
        changed = document.to_bytes(document.editor_text.replace("Y0.0", "Y0.1"))
        self.assertEqual(changed, raw.replace(b"Y0.0", b"Y0.1"))

    def test_numbered_network_edit_preserves_other_network_and_model_bytes(self):
        raw = (b"%@A\r\n%@0\r\n4 0i-F PMC(MEM-B)\r\n%\r\n%@3\r\n"
               b"N00001: RD X0.0\r\n WRT Y0.0\r\n"
               b"N00002: RD X0.1\r\n WRT Y0.1\r\n%\r\n%@E\r\n\x1a")
        document = FanucDocument(raw)
        edited = document.editor_text.replace("WRT Y0.1", "WRT Y0.2")
        result = document.to_bytes(edited)
        self.assertEqual(result, raw.replace(b"WRT Y0.1", b"WRT Y0.2"))
        self.assertEqual(result[:raw.index(b"%@3")], raw[:raw.index(b"%@3")])
        self.assertEqual(result[result.index(b"N00001"):result.index(b"N00002")],
                         raw[raw.index(b"N00001"):raw.index(b"N00002")])
        with self.assertRaisesRegex(ValueError, "Network IDs and order"):
            document.to_bytes(edited.replace("N00002", "N00003"))

    def test_numbered_not_stack_alias(self):
        instructions, diagnostics = parse(" N00004: RD.STK.NOT X8.6 ;(CNT1)\n")
        self.assertFalse(diagnostics)
        self.assertEqual(instructions[0].opcode, "RD.NOT.STK")
        self.assertEqual(str(instructions[0].operands[0]), "X8.6")

    def test_escape_sequences_in_symbol_comments(self):
        raw = (b"%@A\n%@2-C2\nX0000.1 NAME\n$1 'IT$'S $$OK'\n%\n"
               b"%@3\n N00001: RD X0.1\n%\n%@E\n")
        self.assertEqual(FanucDocument(raw).symbols["X0.1"].comment1, "IT'S $OK")

    def test_profile_message_marker_like_text_does_not_split_sections(self):
        raw = (b"%@A\n%@0\n2 BCD\n4 0i-F PMC(MEM-B)\n%\n"
               b"%@3\n N00001: RD X0.0\n%\n"
               b"%@4\nA0.0 1000 text contains %@3 and %\n%\n%@E\n")
        document = FanucDocument(raw)
        self.assertEqual(document.messages["A0.0"].text, "text contains %@3 and %")
        self.assertEqual(document.profile.controller_type, "0i-F PMC(MEM-B)")
        self.assertEqual(document.to_bytes(), raw)

    def test_inline_annotations_keep_literal_source_and_exact_comment_span(self):
        source = 'N00001: RD X0.0 ;(RUN) "Operator ""ready""" ;[safe state]'
        token = lex(source)[0]
        instructions, diagnostics = parse(source)
        self.assertFalse(diagnostics)
        self.assertEqual((token.symbol, token.relay_comment, token.net_comment),
                         ("RUN", 'Operator "ready"', "safe state"))
        self.assertEqual(token.comment_column, source.index(";") + 2)
        self.assertEqual(instructions[0].source_lines, (source,))


if __name__ == "__main__":
    unittest.main()
