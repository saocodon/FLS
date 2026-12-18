from collections import Counter
from pathlib import Path
import unittest

from fls.compiler.parser import parse
from fls.compiler.validator import compile_source
from fls.domain.fanuc_document import FanucDocument


class HienParserRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = FanucDocument(Path("HIEN.txt").read_bytes())
        cls.instructions, cls.diagnostics = parse(cls.document.editor_text)

    def test_direct_tmr_and_dec_forms_are_all_consumed(self):
        counts = Counter(item.opcode for item in self.instructions)
        self.assertEqual(counts["TMR"], 51)
        self.assertEqual(counts["DEC"], 55)
        dec = [item for item in self.instructions if item.opcode == "DEC"]
        self.assertTrue(all(item.span.end_line == item.span.line + 1 for item in dec))
        self.assertTrue(all(len(item.source_lines) == 2 for item in dec))

    def test_unimplemented_sub_reports_errors_without_hiding_following_ladder(self):
        codes = Counter(item.code for item in self.diagnostics)
        self.assertLessEqual(codes["UNSUPPORTED_SUB"], 72)
        self.assertNotIn("FEATURE_DEFERRED_CNC", codes)
        self.assertNotIn("UNKNOWN_OPCODE", codes)
        self.assertGreater(len(self.instructions), 4000)

    def test_numbered_networks_do_not_accumulate_st_depth(self):
        source = 'N00001: SUB 1\n'
        for n in range(2, 16):
            source += f'N{n:05d}: RD X0.0\nRD.STK X0.1\nWRT Y0.0\n'
        source += 'N00016: SUB 2\nN00017: SUB 64\n'
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        from fls.domain.memory import MemoryStore
        from fls.domain.profile import memory_profile
        from fls.engine.session import RuntimeSession
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.run(2)
        bad = 'N00001: SUB 1\nN00002: RD X0.0\n' + 'RD.STK X0.1\n' * 9 + 'WRT Y0.0\nN00003: SUB 2\nN00004: SUB 64\n'
        self.assertIn('STACK_OVERFLOW', {item.code for item in compile_source(bad).diagnostics})


if __name__ == "__main__":
    unittest.main()
