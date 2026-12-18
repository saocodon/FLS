"""Manual-derived Chapter 4.6 table SUB cases."""
import json
from pathlib import Path
import unittest

from fls.compiler.ladder_graph import build_rungs
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class TableInstructionTests(unittest.TestCase):
    def make(self, sub, params):
        source = ('N00001: SUB 1\nN00002: RD X0.0\n'
                  f'SUB {sub}\n' + ''.join(f'{p}\n' for p in params) +
                  'WRT Y0.0\nN00003: SUB 2\nN00004: SUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        self.assertTrue(any(r.function_opcode for r in build_rungs(result.program)))
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession()
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        return session, memory

    def test_independent_table_read_write_search_extrema_233_to_264_manual_fixture_matrix(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-table-read-write-search-extrema-233-264.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-TABLE-READ-WRITE-SEARCH-EXTREMA-233-264")
        self.assertEqual(len(fixture["cases"]), 64)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(233, 265)))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                session, memory = self.make(case["sub_id"], case["args"])
                memory.write_bytes(Address("D", 100), bytes.fromhex(case["table_seed_hex"]))
                if case["op"] == "read":
                    memory.write_bytes(Address("R", 200), bytes.fromhex(case["destination_before_hex"]))
                if case["op"] == "write-bytes":
                    memory.write_bytes(Address("R", 200), bytes.fromhex(case["source_seed_hex"]))
                session.run()
                if case["op"] == "read":
                    actual = memory.snapshot_bytes("R", 200, case["output_width"])
                    self.assertEqual(actual.hex(), case["expected_output_hex"])
                elif case["op"] in {"write-fixed", "write-bytes"}:
                    actual = memory.snapshot_bytes("D", 100, case["table_size"])
                    self.assertEqual(actual.hex(), case["expected_table_hex"])
                elif case["op"] == "search":
                    self.assertEqual(memory.read(Address("D", 200), 2, signed=True),
                                     case["expected_index"])
                else:
                    self.assertEqual(memory.read(Address("D", 200), case["width_bytes"], signed=True),
                                     case["expected_value"])
                    self.assertEqual(memory.read(Address("D", 204), 2, signed=True),
                                     case["expected_index"])
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), bool(case["expected_w1"]))

    def test_read_write_and_invalid_position(self):
        session, memory = self.make(233, (3, 'D100', 1, 'D200'))
        memory.write(Address('D', 100), 0x11)
        memory.write(Address('D', 101), 0xFE)
        session.run()
        self.assertEqual(memory.read(Address('D', 200)), 0xFE)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

        session2, memory2 = self.make(237, (3, 'D100', 2, -2))
        session2.run()
        self.assertEqual(memory2.read(Address('D', 102), signed=True), -2)
        self.assertEqual(memory2.read_bit(Address('Y', 0, 0)), 1)

        invalid, invalid_memory = self.make(233, (3, 'D100', -1, 'D200'))
        invalid.run()
        self.assertEqual(invalid_memory.read(Address('D', 200)), 0)
        self.assertEqual(invalid_memory.read_bit(Address('Y', 0, 0)), 0)

    def test_search_returns_first_signed_match_and_minus_one_on_miss(self):
        session, memory = self.make(242, (4, 'D100', 0, -2, 'D200'))
        for i, value in enumerate((5, -2, -2, 7)):
            memory.write(Address('D', 100 + i * 2), value, 2, signed=True)
        session.run()
        self.assertEqual(memory.read(Address('D', 200), 2, signed=True), 1)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

    def test_dmax_returns_signed_value_and_position(self):
        session, memory = self.make(259, (4, 'D100', 3, 'D200', 'D202'))
        for i, value in enumerate((-9, 127, 20, 100)):
            memory.write(Address('D', 100 + i), value, 1, signed=True)
        session.run()
        self.assertEqual(memory.read(Address('D', 200), 1, signed=True), 127)
        self.assertEqual(memory.read(Address('D', 202), 2, signed=True), 1)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

    def test_variable_length_read_rejects_table_overlap_atomically(self):
        session, memory = self.make(236, (2, 3, 'D100', 0, 'D102'))
        memory.write_bytes(Address('D', 100), b'abcdef')
        with self.assertRaises(ValueError): session.run()
        self.assertEqual(memory.snapshot_bytes('D', 100, 6), b'abcdef')

    def test_variable_length_read_transfers_the_selected_record(self):
        session, memory = self.make(236, (2, 3, 'D100', 1, 'R20'))
        memory.write_bytes(Address('D', 100), b'abcdef')
        session.run()
        self.assertEqual(memory.snapshot_bytes('R', 20, 3), b'def')
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

    def test_optional_w1_table_block_still_renders(self):
        source = 'N00001: SUB 1\nN00002: RD X0.0\nSUB 233\n2\nD100\n0\nD200\nN00003: SUB 2\nN00004: SUB 64'
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        self.assertTrue(any(r.function_opcode == 'TBLRB' and r.coil_opcode == 'FUNCTION'
                            for r in build_rungs(result.program)))

    def test_fixed_width_reads_and_writes_cover_byte_word_and_doubleword(self):
        for read_sub, write_sub, width in ((233, 237, 1), (234, 238, 2), (235, 239, 4)):
            with self.subTest(read_sub=read_sub):
                session, memory = self.make(read_sub, (2, 'D100', 1, 'D200'))
                memory.write(Address('D', 100 + width), 7, width, signed=True)
                session.run()
                self.assertEqual(memory.read(Address('D', 200), width, signed=True), 7)
            with self.subTest(write_sub=write_sub):
                session, memory = self.make(write_sub, (2, 'D100', 1, -3))
                session.run()
                self.assertEqual(memory.read(Address('D', 100 + width), width, signed=True), -3)

    def test_variable_length_write_copies_data_from_nonoverlapping_source(self):
        session, memory = self.make(240, (2, 3, 'D100', 1, 'R20'))
        memory.write_bytes(Address('R', 20), b'xyz')
        session.run()
        self.assertEqual(memory.snapshot_bytes('D', 103, 3), b'xyz')

    def test_worker_cancel_exception_is_not_a_simulation_fault(self):
        from fls.engine.session import OperationCancelled, SessionState
        session, memory = self.make(242, (512, 'D100', 0, 1, 'D200'))
        memory.write_bytes(Address('D', 100), bytes(1024))
        memory.write(Address('D', 200), 0x55AA, 2)
        session.operation_checkpoint = lambda: (_ for _ in ()).throw(OperationCancelled())
        session.run()
        self.assertEqual(session.state, SessionState.PAUSED)
        self.assertTrue(session.partial_cycle)
        self.assertIsNone(session.fault)
        self.assertEqual(memory.read(Address('D', 200), 2), 0x55AA)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)

    def test_all_eighteen_search_variants_compare_signed_data(self):
        expected = {"SEQ": 1, "SNE": 0, "SGT": 2, "SLT": 0, "SGE": 1, "SLE": 0}
        sub = 241
        for relation, wanted in expected.items():
            for width, width_offset in ((1, 0), (2, 1), (4, 2)):
                current = sub + list(expected).index(relation) * 3 + width_offset
                with self.subTest(sub=current):
                    session, memory = self.make(current, (3, 'D100', 0, 1, 'D200'))
                    for index, value in enumerate((-1, 1, 2)):
                        memory.write(Address('D', 100 + index * width), value, width, signed=True)
                    session.run()
                    self.assertEqual(memory.read(Address('D', 200), 2, signed=True), wanted)
                    self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

    def test_search_no_match_and_invalid_start_write_minus_one(self):
        for start, target in ((0, 99), (-1, 1)):
            session, memory = self.make(242, (2, 'D100', start, target, 'D200'))
            session.run()
            self.assertEqual(memory.read(Address('D', 200), 2, signed=True), -1)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)

    def test_all_six_minimum_and_maximum_variants(self):
        for sub, width, expected_value, expected_index in (
            (259, 1, 7, 1), (260, 2, 7, 1), (261, 4, 7, 1),
            (262, 1, -5, 0), (263, 2, -5, 0), (264, 4, -5, 0)):
            with self.subTest(sub=sub):
                session, memory = self.make(sub, (3, 'D100', 3, 'D200', 'D204'))
                for index, value in enumerate((-5, 7, 1)):
                    memory.write(Address('D', 100 + index * width), value, width, signed=True)
                session.run()
                self.assertEqual(memory.read(Address('D', 200), width, signed=True), expected_value)
                self.assertEqual(memory.read(Address('D', 204), 2, signed=True), expected_index)

    def test_table_range_overflow_faults_without_partial_output(self):
        session, memory = self.make(233, (2, 'D59999', 0, 'D10'))
        with self.assertRaises(ValueError): session.run()
        self.assertEqual(memory.read(Address('D', 10)), 0)

    def test_invalid_extrema_search_count_writes_zero_and_minus_one(self):
        session, memory = self.make(259, (3, 'D100', 0, 'D200', 'D202'))
        memory.write(Address('D', 100), 0x55)
        session.run()
        self.assertEqual(memory.read(Address('D', 200)), 0)
        self.assertEqual(memory.read(Address('D', 202), 2, signed=True), -1)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)


if __name__ == '__main__': unittest.main()
