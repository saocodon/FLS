import unittest
from fls.compiler.validator import compile_source
from fls.compiler.parser import parse
from fls.domain.addresses import Address
from fls.compiler.lexer import lex


class MnemonicTests(unittest.TestCase):
    def test_bom_comments_whitespace_alias_and_address_normalization(self):
        result = compile_source("\ufeff; test\r\n SUB 1\r\n r   X001 . 1 ; contact\r\n w Y000.0\r\n SUB 2\r\n SUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        self.assertEqual(str(result.program.instructions[1].operands[0]), "X1.1")
        self.assertEqual(result.program.instructions[2].opcode, "WRT")

    def test_invalid_bit_and_deferred_sub_block(self):
        bad_bit = compile_source("RD X0.8")
        deferred = compile_source("SUB 1\nRD X0.0\nSUB 41\n1\nSUB 2\nSUB 64")
        self.assertFalse(bad_bit.valid)
        self.assertEqual(bad_bit.diagnostics[0].code, "INVALID_BIT_ADDRESS")
        self.assertTrue(deferred.valid, deferred.diagnostics)

    def test_basic_program_compiles_and_maps_source(self):
        result = compile_source("SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        self.assertEqual(len(result.graph.nodes), 5)
        self.assertEqual(result.graph.nodes[1].span.line, 2)

    def test_manual_edge_aliases_normalize_to_canonical_names(self):
        for alias, expected in (("RPT", "RDPT"), ("APT", "ANDPT"), ("OPT", "ORPT"),
                                ("RNT", "RDNT"), ("ANT", "ANDNT"), ("ONT", "ORNT")):
            instructions, diagnostics = parse(f'{alias} X0.0')
            self.assertFalse(diagnostics, alias)
            self.assertEqual(instructions[0].opcode, expected)

    def test_direct_timer_and_dec_continuation_spans(self):
        instructions, diagnostics = parse("N00001: TMR 7 ;timer\nN00002: DEC R0 ;decrement\n                    -511\nWRT Y0.0\n")
        self.assertFalse(diagnostics)
        self.assertEqual((instructions[0].opcode, instructions[0].operands), ("TMR", (7,)))
        self.assertEqual((instructions[1].opcode, instructions[1].operands), ("DEC", (Address.parse("R0"), -511)))
        self.assertEqual(instructions[1].span.line, 2)
        self.assertEqual(instructions[1].span.end_line, 3)
        self.assertEqual(instructions[2].span.line, 4)

    def test_malformed_direct_blocks_do_not_swallow_next_instruction(self):
        instructions, diagnostics = parse("DEC R0\nWRT Y0.0\nTMR bad\nRD X0.0\n")
        self.assertEqual([item.opcode for item in instructions], ["WRT", "RD"])
        self.assertEqual([item.code for item in diagnostics], ["DEC_OPERANDS", "TMR_OPERAND"])

    def test_unknown_sub_recovery_keeps_following_network_and_utf8_comments(self):
        source = "; Mô tả tiếng Việt\nSUB 1\nRD X0.0\nSUB 9999\nopaque parameter\nN00008: WRT Y0.0 ; ghi đầu ra\nSUB 2\nSUB 64"
        instructions, diagnostics = parse(source)
        self.assertIn("UNKNOWN_SUB", {item.code for item in diagnostics})
        writes = [item for item in instructions if item.opcode == "WRT"]
        self.assertEqual(len(writes), 1)
        self.assertEqual(writes[0].span.line, 6)
        self.assertIn("ghi đầu ra", writes[0].source_lines[0])

    def test_fanuc_inline_symbol_relay_and_net_comments_keep_source_columns(self):
        line = lex(' N00001: RD X17.7 ;(OTRL.S) "OVERTRAVEL SWITCH" ;[Safety input]')[0]
        self.assertEqual(line.code, "RD X17.7")
        self.assertEqual(line.column, 10)
        self.assertEqual(line.symbol, "OTRL.S")
        self.assertEqual(line.relay_comment, "OVERTRAVEL SWITCH")
        self.assertEqual(line.net_comment, "Safety input")
        self.assertEqual(line.comment_column, 20)

    def test_inline_comment_escape_and_conflict_diagnostics(self):
        line = lex('RD X0.0 ;(READY) "OPERATOR ""READY"""')[0]
        self.assertEqual(line.relay_comment, 'OPERATOR "READY"')
        conflict = compile_source('SUB 1\nRD X0.0 ;(ONE) (TWO)\nWRT Y0.0\nSUB 2\nSUB 64')
        self.assertIn("INLINE_COMMENT_CONFLICT", {item.code for item in conflict.diagnostics})


if __name__ == "__main__": unittest.main()
