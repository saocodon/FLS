"""Manual B-64513EN/01 sections 4.5.1-4.5.4, pp. 269-272."""
import json
from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.compiler.ladder_graph import build_rungs
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class TransferTests(unittest.TestCase):
    def run_transfer(self, sub, parameters, active=True):
        source = f"SUB 1\nRD X0.0\nSUB {sub}\n{parameters}\nSUB 2\nSUB 64"
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile("B").areas)
        for index, value in enumerate((0x12, 0x34, 0x56, 0x78)):
            memory.write(Address('R', index), value)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name="B")
        session.set_input(Address('X', 0, 0), active)
        session.run()
        return memory

    def test_fixed_width_copy_and_inactive(self):
        for sub, width in ((43, 1), (44, 2), (47, 4)):
            with self.subTest(sub=sub):
                mem = self.run_transfer(sub, 'R0\nR10')
                self.assertEqual(mem.snapshot_bytes('R', 10, 4), bytes((0x12, 0x34, 0x56, 0x78))[:width] + bytes(4-width))
                mem = self.run_transfer(sub, 'R0\nR10', False)
                self.assertEqual(mem.snapshot_bytes('R', 10, 4), bytes(4))

    def test_independent_mov_transfer_43_44_45_47_manual_fixture_matrix(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-fixed-arbitrary-transfer-43-44-45-47.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-FIXED-ARBITRARY-TRANSFER-43-44-45-47")
        self.assertEqual(len(fixture["cases"]), 8)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {43, 44, 45, 47})
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                length = case["length_bytes"]
                parameters = (f"{length}\nR0\nR100" if case["sub_id"] == 45 else "R0\nR100")
                result = compile_source(f"SUB 1\nRD X0.0\nSUB {case['sub_id']}\n{parameters}\nSUB 2\nSUB 64")
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile("B").areas)
                memory.write_bytes(Address("R", 0), bytes.fromhex(case["source_hex"]))
                memory.write_bytes(Address("R", 100), bytes.fromhex(case["destination_before_hex"]))
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name="B")
                session.set_input(Address("X", 0, 0), True)
                session.run()
                self.assertEqual(memory.snapshot_bytes("R", 100, length),
                                 bytes.fromhex(case["expected_destination_hex"]))

    def test_independent_setn_exchange_swap_225_to_232_manual_fixture_matrix(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-setn-exchange-swap-225-232.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-SETN-EXCHANGE-SWAP-225-232")
        self.assertEqual(len(fixture["cases"]), 16)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(225, 233)))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                result = compile_source("SUB 1\nRD X0.0\nSUB " + str(case["sub_id"])
                                        + "\n" + "\n".join(map(str, case["args"]))
                                        + "\nWRT Y0.0\nSUB 2\nSUB 64")
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                if case["op"] == "set":
                    memory.write_bytes(Address("R", 100), bytes.fromhex(case["initial_hex"]))
                elif case["op"] == "exchange":
                    memory.write_bytes(Address("R", 100), bytes.fromhex(case["initial_a_hex"]))
                    memory.write_bytes(Address("R", 200), bytes.fromhex(case["initial_b_hex"]))
                else:
                    memory.write_bytes(Address("R", 100), bytes.fromhex(case["source_hex"]))
                    memory.write_bytes(Address("R", 200), bytes.fromhex(case["destination_before_hex"]))
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address("X", 0, 0), True)
                session.run()
                if case["op"] in {"set", "swap"}:
                    expected = bytes.fromhex(case["expected_hex"])
                    destination = 100 if case["op"] == "set" else 200
                    self.assertEqual(memory.snapshot_bytes("R", destination, len(expected)), expected)
                else:
                    self.assertEqual(memory.snapshot_bytes("R", 100, case["width_bytes"]),
                                     bytes.fromhex(case["expected_a_hex"]))
                    self.assertEqual(memory.snapshot_bytes("R", 200, case["width_bytes"]),
                                     bytes.fromhex(case["expected_b_hex"]))
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), bool(case["expected_w1"]))

    def test_independent_movbt_224_manual_fixture_matrix(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-movbt-bit-transfer-224.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-MOVBT-BIT-TRANSFER-224")
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {224})
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                params = "\n".join(map(str, case["args"]))
                result = compile_source(f"SUB 1\nRD X0.0\nSUB 224\n{params}\nWRT Y0.0\nSUB 2\nSUB 64")
                if not case.get("compile_valid", True):
                    self.assertFalse(result.valid)
                    continue
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                memory.write_bytes(Address("R", 100), bytes.fromhex(case["source_hex"]))
                memory.write_bytes(Address("R", 500), bytes.fromhex(case["destination_before_hex"]))
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address("X", 0, 0), True)
                session.run()
                self.assertEqual(memory.snapshot_bytes("R", 500, case["length_bytes"]),
                                 bytes.fromhex(case["expected_destination_hex"]))
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), bool(case["expected_w1"]))

    def test_independent_constant_definition_23_40_manual_fixture_matrix(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-constant-definition-23-40.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-CONSTANT-DEFINITION-23-40")
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {23, 40})
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                params = "\n".join(map(str, case["args"]))
                if case["op"] == "bcd":
                    source = f"SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 23\n{params}\nWRT Y0.0\nPOP\nSUB 2\nSUB 64"
                else:
                    source = f"SUB 1\nRD X0.0\nSUB 40\n{params}\nSUB 2\nSUB 64"
                result = compile_source(source)
                if not case.get("compile_valid", True):
                    self.assertFalse(result.valid)
                    continue
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address("X", 0, 0), True)
                if case["op"] == "bcd":
                    session.set_input(Address("X", 0, 1), True)
                session.run()
                expected = bytes.fromhex(case["expected_hex"])
                self.assertEqual(memory.snapshot_bytes("R", 100, len(expected)), expected)

    def test_independent_move_mov_or_manual_fixture_matrix(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-move-movor-8-28.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {8, 28})
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                source = f"SUB 1\nRD X0.0\nSUB {case['sub_id']}\n" + \
                         "\n".join(map(str, case["args"])) + "\nWRT Y0.0\nSUB 2\nSUB 64"
                result = compile_source(source)
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                memory.write(Address("R", 100), int(case["source_hex"], 16))
                if "mask_hex" in case:
                    memory.write(Address("R", 101), int(case["mask_hex"], 16))
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address("X", 0, 0), True)
                session.run()
                self.assertEqual(memory.read(Address("R", 200)), int(case["expected_hex"], 16))
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)

    def test_movbt_crosses_byte_boundary_preserves_neighbors_and_allows_overlap(self):
        source = 'SUB 1\nRD X0.0\nSUB 224\n3\nR100\n6\nR500\n6\nSUB 2\nSUB 64'
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 100), 0b11000000)
        memory.write(Address('R', 101), 0b00000001)
        memory.write(Address('R', 500), 0b00111011)
        memory.write(Address('R', 501), 0b11111110)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        # Source bits 6,7,8 are 1,1,1; destination bits 6,7,8 span R500/R501.
        self.assertEqual(memory.read(Address('R', 500)), 0b11111011)
        self.assertEqual(memory.read(Address('R', 501)), 0b11111111)

        overlap = compile_source('SUB 1\nRD X0.0\nSUB 224\n5\nR0\n0\nR0\n1\nSUB 2\nSUB 64')
        self.assertTrue(overlap.valid, overlap.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), 0b10100101)
        session = RuntimeSession(memory=memory)
        session.load(overlap.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 0)), 0b10001011)

    def test_movbt_operand_bounds_and_no_write_when_inactive(self):
        for params in ('0\nR0\n0\nR1\n0', '257\nR0\n0\nR1\n0',
                       '1\nR0\n8\nR1\n0', '1\nR0\n0\nR1\n-1'):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB 224\n{params}\nSUB 2\nSUB 64')
            self.assertFalse(result.valid, params)
        memory = self.run_transfer(224, '3\nR0\n1\nR10\n4', active=False)
        self.assertEqual(memory.read(Address('R', 10)), 0)

    def test_xmov_reads_and_writes_table_using_indexed_memory(self):
        def run(rw):
            source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n'
                      'SUB 18\n4\nR100\nR200\nR300\nWRT Y0.0\nPOP\nPOP\nPOP\nSUB 2\nSUB 64')
            result = compile_source(source)
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write_bytes(Address('R', 100), bytes((0x10, 0x20, 0x30, 0x40)))
            memory.write(Address('R', 200), 0x77)
            memory.write(Address('R', 300), 2)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            for bit, value in ((0, False), (1, bool(rw)), (2, False), (3, True)):
                session.set_input(Address('X', 0, bit), value)
            session.run()
            return memory
        self.assertEqual(run(0).read(Address('R', 200)), 0x30)
        written = run(1)
        self.assertEqual(written.read(Address('R', 102)), 0x77)

    def test_xmovb_extended_index_arrays_partial_invalid_indices(self):
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\n'
                  'SUB 35\n0041\nR0\nR100\nR300\nR200\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), 4)
        memory.write_bytes(Address('R', 100), bytes((11, 22, 33, 44)))
        memory.write_bytes(Address('R', 200), bytes((2, 0, 9, 1)))
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), False)  # RW=read
        session.set_input(Address('X', 0, 1), False)  # RST=off
        session.set_input(Address('X', 0, 2), True)   # ACT=on
        session.run()
        self.assertEqual(memory.snapshot_bytes('R', 300, 4), bytes((33, 11, 0, 22)))
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))  # invalid index sets W1

    def test_dsch_and_dschb_found_missing_reset_and_inactive_retention(self):
        bcd = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\n'
               'SUB 17\n3\nR100\nR200\nR210\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64')
        result = compile_source(bcd)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write_bytes(Address('R', 100), bytes((0x11, 0x25, 0x42)))
        memory.write(Address('R', 200), 0x25)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), False)  # BYT=0
        session.set_input(Address('X', 0, 1), False)  # RST=off
        session.set_input(Address('X', 0, 2), True)   # ACT=on
        session.run()
        self.assertEqual(memory.read(Address('R', 210)), 1)
        self.assertFalse(memory.read_bit(Address('Y', 0, 0)))

        binary = ('SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 34\n1\nR0\nR100\nR200\nR210\n'
                  'WRT Y0.0\nPOP\nSUB 2\nSUB 64')
        result = compile_source(binary)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), 3)
        memory.write_bytes(Address('R', 100), bytes((5, 8, 13)))
        memory.write(Address('R', 200), 13)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), False)  # RST=off
        session.set_input(Address('X', 0, 1), True)   # ACT=on
        session.run()
        self.assertEqual(memory.read(Address('R', 210)), 2)
        self.assertFalse(memory.read_bit(Address('Y', 0, 0)))

    def test_dsch_missing_retains_on_inactive_and_reset_clears_w1(self):
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\n'
                  'SUB 17\n2\nR100\nR200\nR210\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write_bytes(Address('R', 100), bytes((0x11, 0x25)))
        memory.write(Address('R', 200), 0x99)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), False)  # BYT=0
        session.set_input(Address('X', 0, 1), False)  # RST=off
        session.set_input(Address('X', 0, 2), True)   # ACT=on
        session.run()
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))
        session.set_input(Address('X', 0, 2), False)  # inactive retains W1
        session.run()
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))
        session.set_input(Address('X', 0, 1), True)   # reset has priority
        session.run()
        self.assertFalse(memory.read_bit(Address('Y', 0, 0)))

    def test_xmov_prevalidates_table_range_before_any_write(self):
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n'
                  'SUB 18\n4\nR7999\nR200\nR300\nWRT Y0.0\nPOP\nPOP\nPOP\nSUB 2\nSUB 64')
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile("B").areas)
        memory.write(Address('R', 200), 0x77)
        memory.write(Address('R', 300), 2)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name="B")
        for bit, value in ((0, False), (1, True), (2, False), (3, True)):
            session.set_input(Address('X', 0, bit), value)
        with self.assertRaises(ValueError):
            session.run()
        self.assertEqual(memory.read(Address('R', 200)), 0x77)

    def test_variable_width_and_invalid_operands(self):
        mem = self.run_transfer(45, '3\nR0\nR10')
        self.assertEqual(mem.snapshot_bytes('R', 10, 3), b'\x12\x34\x56')
        for params in ('0\nR0\nR10', '10000\nR0\nR10', '3\nR0.0\nR10', '3\nR0'):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB 45\n{params}\nSUB 2\nSUB 64')
            self.assertFalse(result.valid, params)

    def test_overlapping_word_is_rejected_before_writing(self):
        source = 'SUB 1\nRD X0.0\nSUB 44\nR0\nR1\nSUB 2\nSUB 64'
        result = compile_source(source)
        if result.valid:
            memory = MemoryStore(memory_profile().areas)
            memory.write(Address('R', 0), 0x3412, 2)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            with self.assertRaises(ValueError): session.run()
            self.assertEqual(memory.snapshot_bytes('R', 0, 3), b'\x12\x34\x00')
        else:
            self.assertTrue(any(d.blocks_load for d in result.diagnostics))

    def test_forced_source_is_read_and_block_appears_in_graph(self):
        result = compile_source('SUB 1\nRD X0.0\nSUB 43\nR0\nR10\nSUB 2\nSUB 64')
        self.assertTrue(result.valid, result.diagnostics)
        rung = build_rungs(result.program)[0]
        self.assertEqual((rung.function_opcode, rung.function_operands),
                         ('MOVB', (Address('R', 0), Address('R', 10))))
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_force(Address('R', 0, 0), True)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 0)), 0)
        self.assertEqual(memory.read(Address('R', 10)), 1)

    def test_move_masks_bits_and_mov_or_combines_sources(self):
        move = compile_source('SUB 1\nRD X0.0\nSUB 8\n0001\n1111\nR0\nR10\nSUB 2\nSUB 64')
        self.assertTrue(move.valid, move.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), 0xE5)
        session = RuntimeSession(memory=memory)
        session.load(move.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 10)), 0x05)
        logical_or = compile_source('SUB 1\nRD X0.0\nSUB 28\nR0\nR1\nR1\nSUB 2\nSUB 64')
        self.assertTrue(logical_or.valid, logical_or.diagnostics)
        memory.write(Address('R', 1), 0x12)
        session = RuntimeSession(memory=memory)
        session.load(logical_or.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 1)), 0xF7)
        invalid = compile_source('SUB 1\nRD X0.0\nSUB 8\n0021\n1111\nR0\nR10\nSUB 2\nSUB 64')
        self.assertFalse(invalid.valid)

    def test_exchange_widths_and_atomic_validation(self):
        for sub, width in ((228, 1), (229, 2), (230, 4)):
            with self.subTest(sub=sub):
                result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\nR0\nR10\nSUB 2\nSUB 64')
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                memory.write(Address('R', 0), 0x12345678 % (1 << (width * 8)), width)
                memory.write(Address('R', 10), 0xAABBCCDD % (1 << (width * 8)), width)
                original_a, original_b = memory.read(Address('R', 0), width), memory.read(Address('R', 10), width)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address('X', 0, 0), True)
                session.run()
                self.assertEqual(memory.read(Address('R', 0), width), original_b)
                self.assertEqual(memory.read(Address('R', 10), width), original_a)

    def test_setn_repeats_signed_constant_or_address(self):
        for sub, width in ((225, 1), (226, 2), (227, 4)):
            with self.subTest(sub=sub):
                result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n3\n-2\nR10\nSUB 2\nSUB 64')
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address('X', 0, 0), True)
                session.run()
                self.assertEqual([memory.read(Address('R', 10 + i * width), width, signed=True)
                                  for i in range(3)], [-2, -2, -2])
        invalid = compile_source('SUB 1\nRD X0.0\nSUB 225\n257\n1\nR0\nSUB 2\nSUB 64')
        self.assertFalse(invalid.valid)

    def test_swap_word_and_dword_with_in_place_output(self):
        for sub, expected in ((231, b'\x02\x01\x03\x04'), (232, b'\x03\x04\x01\x02')):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n1\nR0\nR0\nSUB 2\nSUB 64')
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write_bytes(Address('R', 0), b'\x01\x02\x03\x04')
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.snapshot_bytes('R', 0, 4), expected)

    def test_numeb_signed_and_array_format(self):
        result = compile_source('SUB 1\nRD X0.0\nSUB 40\n0032\n-1\nR10\nSUB 2\nSUB 64')
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.snapshot_bytes('R', 10, 6), b'\xff' * 6)
        for format_value, constant in (('3', '1'), ('1', '256'), ('1002', '1')):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB 40\n{format_value}\n{constant}\nR10\nSUB 2\nSUB 64')
            self.assertFalse(result.valid, (format_value, constant))
        result = compile_source('SUB 1\nRD X0.0\nSUB 40\n0001\n255\nR10\nSUB 2\nSUB 64')
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.snapshot_bytes('R', 10, 1), b'\xff')
