"""Manual-derived high-speed WINDR/26 actual-velocity response cases."""
import unittest
import json
from pathlib import Path
import struct

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.engine.session import RuntimeSession
from fls.domain.fanuc_document import ProfileMetadata
from fls.instructions.cnc_window import execute_windr28, execute_windw, execute_windw139, execute_windw150, execute_windw60


SOURCE = "SUB 1\nRD X0.0\nSUB 51\nR700\nWRT Y0.0\nSUB 2\nSUB 64"


def make_session(fixture, *, attribute=0, number=0, profile="B"):
    result = compile_source(SOURCE)
    if not result.valid:
        raise AssertionError(result.diagnostics)
    memory = MemoryStore(memory_profile(profile).areas)
    session = RuntimeSession(memory=memory)
    session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
    memory.write(Address("R", 700), 26, 2)
    memory.write(Address("R", 702), 0xAAAA, 2)
    memory.write(Address("R", 704), 0xBBBB, 2)
    memory.write(Address("R", 706), number, 2, signed=True)
    memory.write(Address("R", 708), attribute, 2, signed=True)
    memory.write_bytes(Address("R", 710), bytes(range(32)))
    session.set_input(Address("X", 0, 0), True)
    return session, memory


class CncWindowTests(unittest.TestCase):
    def test_windw425_writes_and_windr426_reads_pot_properties(self):
        payload = struct.pack("<HHBBH10I", 23, 2, 1, 0, 0, *range(10))
        write_request = struct.pack("<HHhhh", 425, 48, 5, 1, 7) + payload
        write_fixture = CncFixtureSet(2425, ("window", "tool-pair"),
            (CncResponse(52, 425, write_request, payload, 0, 1,
                         "manual 5.7.18 pot-property write", 1),),
            provenance="manual 5.7.18 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write_bytes(control, struct.pack("<HHHhhhH", 425, 0, 48, 5, 1, 7, 0) + payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, write_fixture, "B", None, 0,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, write_fixture, "B", None, 0,
                                      True, 1, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)

        read_request = struct.pack("<HHhhh", 426, 0, 5, 0, 7)
        read_fixture = CncFixtureSet(2426, ("window", "tool-pair"),
            (CncResponse(51, 426, read_request, payload, 0, 2,
                         "manual 5.7.19 pot-property read", 2),),
            provenance="manual 5.7.19 fixture")
        memory.write_bytes(control, struct.pack("<HHHhhhH", 426, 0, 0, 5, 0, 7, 0) + bytes(48))
        pending.clear()
        completed.clear()
        self.assertFalse(execute_windr28(memory, control, read_fixture, "B", True, 0,
                                         426, pending, completed))
        self.assertTrue(execute_windr28(memory, control, read_fixture, "B", True, 2,
                                        426, pending, completed))
        self.assertEqual(memory.read(Address("R", 704), 2), 48)
        self.assertEqual(memory.snapshot_bytes("R", 714, 48), payload)

    def test_windw425_reports_invalid_magazine_across_profiles(self):
        payload = struct.pack("<HHBBH10I", 23, 2, 1, 0, 0, *range(10))
        request = struct.pack("<HHhhh", 425, 48, -1, 1, 7) + payload
        response = CncResponse(52, 425, request, b"", 3, 1,
            "manual 5.7.18 invalid magazine detailed completion 21", effective_cycle=1,
            detailed_completion=21)
        fixture = CncFixtureSet(2427, ("window", "tool-pair"), (response,),
            provenance="manual 5.7.18 invalid-magazine fixture")
        for profile in "ABCD":
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                original = struct.pack("<HHHhhhH", 425, 0, 48, -1, 1, 7, 0) + payload
                memory.write_bytes(control, original)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, profile, None, 0,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, profile, None, 0,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 3)
                self.assertEqual(memory.read(Address("R", 712), 2), 21)
                self.assertEqual(memory.snapshot_bytes("R", 714, 48), payload)
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertTrue(memory.read_bit(flag))

    def test_windw425_reports_invalid_length_completion_two_across_profiles(self):
        payload = struct.pack("<HHBBH10I", 23, 2, 1, 0, 0, *range(10))
        request = struct.pack("<HHhhh", 425, 47, 5, 1, 7) + payload
        response = CncResponse(52, 425, request, b"", 2, 1,
            "manual 5.7.18 invalid pot-property data length", effective_cycle=1)
        fixture = CncFixtureSet(2428, ("window", "tool-pair"), (response,),
            provenance="manual 5.7.18 invalid-length fixture")
        for profile in "ABCD":
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhH", 425, 0, 47, 5, 1, 7, 0) + payload)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, profile, None, 0,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, profile, None, 0,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 2)
                self.assertEqual(memory.snapshot_bytes("R", 714, 48), payload)

    def test_windw423_writes_and_windr424_reads_magazine_properties(self):
        payload = bytes([3]) + bytes(7) + struct.pack("<IIII", 11, 12, 13, 14)
        write_request = struct.pack("<HHhhh", 423, 24, 7, 0, 0) + payload
        write_fixture = CncFixtureSet(2423, ("window", "tool-pair"),
            (CncResponse(52, 423, write_request, payload, 0, 1,
                         "manual 5.7.16 magazine-property write", 1),),
            provenance="manual 5.7.16 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write_bytes(control, struct.pack("<HHHhhhH", 423, 0, 24, 7, 0, 0, 0) + payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, write_fixture, "B", None, 0,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, write_fixture, "B", None, 0,
                                      True, 1, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)

        read_request = struct.pack("<HHhhh", 424, 0, 7, 0, 0)
        read_fixture = CncFixtureSet(2424, ("window", "tool-pair"),
            (CncResponse(51, 424, read_request, payload, 0, 2,
                         "manual 5.7.17 magazine-property read", 2),),
            provenance="manual 5.7.17 fixture")
        memory.write_bytes(control, struct.pack("<HHHhhhH", 424, 0, 0, 7, 0, 0, 0) + bytes(24))
        pending.clear()
        completed.clear()
        self.assertFalse(execute_windr28(memory, control, read_fixture, "B", True, 0,
                                         424, pending, completed))
        self.assertTrue(execute_windr28(memory, control, read_fixture, "B", True, 2,
                                        424, pending, completed))
        self.assertEqual(memory.read(Address("R", 704), 2), 24)
        self.assertEqual(memory.snapshot_bytes("R", 714, 24), payload)

    def test_windw163_registers_tool_group_and_checks_life_range(self):
        for life, completion in ((600, 0), (70000, 5)):
            with self.subTest(life=life):
                request = struct.pack("<HHhHHHI", 163, 8, 0, 123, 4, 1, life)
                echo = struct.pack("<HHI", 4, 1, life) if completion == 0 else b""
                fixture = CncFixtureSet(2163 + completion, ("window", "tool-life-management"),
                    (CncResponse(52, 163, request, echo, completion, 2,
                                 "manual 5.6.14 tool-group registration", 2),),
                    provenance="manual 5.6.14 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhHHHI", 163, 0, 8, 0, 123, 4, 1, life))
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, 0,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, 0,
                                              True, 2, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), completion)

    def test_windr427_searches_by_tool_data_and_reports_bad_search_kind(self):
        for search_kind, completion, detailed, result in (
                (1, 0, 0, struct.pack("<hh", 4, 9)),
                (17, 3, 100, b"")):
            with self.subTest(search_kind=search_kind):
                search_data = struct.pack("<I", 12 if search_kind == 1 else 0)
                request = struct.pack("<HHhhh", 427, 0, 2, 10, 5) + struct.pack("<hH", search_kind, 0) + search_data
                fixture = CncFixtureSet(2427 + search_kind, ("window", "tool-pair"),
                    (CncResponse(51, 427, request, result, completion, 2,
                                 "manual 5.7.20 constrained free-pot search", 2,
                                 detailed_completion=detailed),),
                    provenance="manual 5.7.20 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control,
                    struct.pack("<HHHhhhHhH", 427, 0, 0, 2, 10, 5, 0, search_kind, 0) +
                    search_data + bytes(12) + bytes(4))
                pending, completed = {}, {}
                self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                                 427, pending, completed))
                self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                                427, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                self.assertEqual(memory.read(Address("R", 712), 2), detailed)
                if result:
                    self.assertEqual(memory.snapshot_bytes("R", 734, 4), result)

    def test_windw335_writes_typed_spindle_data_and_invalid_type(self):
        for data_type, payload, completion in ((10, struct.pack("<I", 12500), 0), (20, b"", 4)):
            with self.subTest(data_type=data_type):
                length = len(payload)
                request = struct.pack("<HHhhh", 335, length, 2, data_type, 3) + payload
                fixture = CncFixtureSet(2335 + data_type, ("window", "tool-life-management"),
                    (CncResponse(52, 335, request, payload if completion == 0 else b"",
                                 completion, 1, "manual 5.7.7 typed tool data", 1),),
                    provenance="manual 5.7.7 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhH", 335, 0, length, 2, data_type, 3, 0) + payload)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, 0,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, 0,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                if payload:
                    self.assertEqual(memory.snapshot_bytes("R", 714, len(payload)), payload)

    def test_windw432_moves_tool_data_and_reports_invalid_source_pot(self):
        for source_pot, completion, detail in ((2, 0, 0), (-1, 5, 2)):
            with self.subTest(source_pot=source_pot):
                payload = struct.pack("<hhhh", 2, source_pot, 4, 7)
                request = struct.pack("<HHhhh", 432, 8, 0, 0, 0) + payload
                fixture = CncFixtureSet(2432 + source_pot,
                    ("window", "tool-pair"),
                    (CncResponse(52, 432, request, payload if completion == 0 else b"",
                                 completion, 1, "manual 5.7.23 move tool data", 1,
                                 detailed_completion=detail),),
                    provenance="manual 5.7.23 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhH", 432, 0, 8, 0, 0, 0, 0) + payload)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, 0,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, 0,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                self.assertEqual(memory.read(Address("R", 712), 2), detail)

    def test_windr429_reads_and_windw430_writes_tool_geometry(self):
        geometry = struct.pack("<5b", 1, 2, 0, 4, 1)
        read_request = struct.pack("<HHhhh", 429, 0, 12, 0, 0)
        read_fixture = CncFixtureSet(2429, ("window", "tool-pair", "oversize-tools"),
            (CncResponse(51, 429, read_request, geometry, 0, 2,
                         "manual 5.7.21 tool geometry", 2),),
            provenance="manual 5.7.21 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write_bytes(control, struct.pack("<HHHhhhH", 429, 0, 0, 12, 0, 0, 0) + bytes(5))
        pending, completed = {}, {}
        self.assertFalse(execute_windr28(memory, control, read_fixture, "B", True, 0,
                                         429, pending, completed))
        self.assertTrue(execute_windr28(memory, control, read_fixture, "B", True, 2,
                                        429, pending, completed))
        self.assertEqual(memory.snapshot_bytes("R", 714, 5), geometry)

        write_request = struct.pack("<HHhhh", 430, 5, 12, 0, 0) + geometry
        write_fixture = CncFixtureSet(2430, ("window", "tool-pair", "oversize-tools"),
            (CncResponse(52, 430, write_request, geometry, 0, 2,
                         "manual 5.7.22 tool geometry write", 2),),
            provenance="manual 5.7.22 fixture")
        memory.write_bytes(control, struct.pack("<HHHhhhH", 430, 0, 5, 12, 0, 0, 0) + geometry)
        pending.clear()
        completed.clear()
        self.assertFalse(execute_windw(memory, control, write_fixture, "B", None, 0,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, write_fixture, "B", None, 0,
                                      True, 2, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)

    def test_windw430_reports_invalid_geometry_detailed_completion(self):
        geometry = struct.pack("<5b", 1, 2, 1, 0, 2)
        request = struct.pack("<HHhhh", 430, 5, 4, 0, 0) + geometry
        fixture = CncFixtureSet(2431, ("window", "tool-pair", "oversize-tools"),
            (CncResponse(52, 430, request, b"", 5, 1,
                         "manual 5.7.22 invalid geometry type", 1,
                         detailed_completion=5),),
            provenance="manual 5.7.22 detailed completion fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write_bytes(control, struct.pack("<HHHhhhH", 430, 0, 5, 4, 0, 0, 0) + geometry)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, fixture, "B", None, 0,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, fixture, "B", None, 0,
                                      True, 1, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 5)
        self.assertEqual(memory.read(Address("R", 712), 2), 5)

    def test_windr366_searches_custom_data_and_returns_match_location(self):
        request = struct.pack("<HHhhh", 366, 0, 3, 0x1234, 1)
        result = struct.pack("<hh", 5, 12)
        fixture = CncFixtureSet(2366, ("window", "tool-life-management"),
            (CncResponse(51, 366, request, result, 0, 2,
                         "manual 5.7.8 customized-data match", 2),),
            provenance="manual 5.7.8 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write_bytes(control, struct.pack("<HHHhhhH", 366, 0, 0, 3, 0x1234, 1, 0) + bytes(4))
        pending, completed = {}, {}
        self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                         366, pending, completed))
        self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                        366, pending, completed))
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.snapshot_bytes("R", 714, 4), result)

    def test_windr366_reports_custom_data_out_of_range(self):
        request = struct.pack("<HHhhh", 366, 0, 5, 0, 0)
        fixture = CncFixtureSet(2367, ("window", "tool-life-management"),
            (CncResponse(51, 366, request, b"", 3, 1,
                         "manual 5.7.8 custom data number too large", 1,
                         detailed_completion=2),),
            provenance="manual 5.7.8 detailed completion fixture")
        for profile in "ABCD":
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhH", 366, 0, 0, 5, 0, 0, 0) + bytes(4))
                pending, completed = {}, {}
                self.assertFalse(execute_windr28(memory, control, fixture, profile, True, 0,
                                                 366, pending, completed))
                self.assertTrue(execute_windr28(memory, control, fixture, profile, True, 1,
                                                366, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 3)
                self.assertEqual(memory.read(Address("R", 712), 2), 2)

    def test_windr397_searches_oversize_pot_and_validates_geometry(self):
        for geometry, completion, detailed, result in (
                (6, 0, 0, struct.pack("<hh", 3, 12)),
                (-1, 3, 26, b"")):
            with self.subTest(geometry=geometry):
                request = struct.pack("<HHhhh", 397, 0, 2, -1, 5) + struct.pack("<h", geometry)
                fixture = CncFixtureSet(2397 + geometry,
                    ("window", "tool-pair", "oversize-tools"),
                    (CncResponse(51, 397, request, result, completion, 2,
                                 "manual 5.7.10 oversize-compatible pot search", 2,
                                 detailed_completion=detailed),),
                    provenance="manual 5.7.10 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhHh", 397, 0, 0, 2, -1, 5, 0, geometry) + bytes(4))
                pending, completed = {}, {}
                self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                                 397, pending, completed))
                self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                                397, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                self.assertEqual(memory.read(Address("R", 712), 2), detailed)
                if result:
                    self.assertEqual(memory.snapshot_bytes("R", 716, 4), result)

    def test_windw333_deletes_tool_record_and_maps_free_pot(self):
        for selector, completion, detailed in ((7, 0, 0), (7, 9, 0), (-1, 3, 22)):
            with self.subTest(selector=selector, completion=completion):
                request = struct.pack("<HHhhh", 333, 0, 2, 0, selector)
                fixture = CncFixtureSet(2333 + abs(selector),
                    ("window", "tool-life-management"),
                    (CncResponse(52, 333, request, b"", completion, 2,
                                 "manual 5.7.5 delete tool data", 2,
                                 detailed_completion=detailed),),
                    provenance="manual 5.7.5 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhH", 333, 0, 0, 2, 0, selector, 0))
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, 0,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, 0,
                                              True, 2, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                self.assertEqual(memory.read(Address("R", 712), 2), detailed)

    def test_windw420_deletes_lowest_matching_tool_by_search_key(self):
        for search_kind, search1, search2, completion, detailed in (
                (0, 5, 7, 0, 0), (1, 1234, 0, 3, 103), (9, 0, 0, 3, 100)):
            with self.subTest(search_kind=search_kind, completion=completion):
                request = struct.pack("<HHhhhii", 420, 0, search_kind, 0, 0,
                                      search1, search2)
                fixture = CncFixtureSet(2420 + search_kind, ("window", "tool-pair"),
                    (CncResponse(52, 420, request, b"", completion, 2,
                                 "manual 5.7.13 search deletion", 2,
                                 detailed_completion=detailed),),
                    provenance="manual 5.7.13 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhHii", 420, 0, 0,
                    search_kind, 0, 0, 0, search1, search2))
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, 2,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, 2,
                                              True, 2, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                self.assertEqual(memory.read(Address("R", 712), 2), detailed)
                self.assertEqual(memory.read(Address("R", 9000, 0), 1), completion != 0)

    def test_windr334_reads_tool_record_using_option_sized_data_area(self):
        for options, length in ((('window', 'tool-pair'), 76),
                                (('window', 'tool-pair', 'customized-data-5-20'), 140),
                                (('window', 'tool-pair', 'customized-data-5-40'), 220)):
            with self.subTest(length=length):
                request = struct.pack("<Hhhh", 334, 4, 0, 9)
                payload = bytes(length)
                fixture = CncFixtureSet(3340 + length, options,
                    (CncResponse(51, 334, request, payload, 0, 2,
                                 "manual 5.7.6 complete tool record", 2),),
                    provenance="manual 5.7.6 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhH", 334, 0, 0, 4, 0, 9, 0))
                pending, completed = {}, {}
                self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                                 1, pending, completed))
                self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                                1, pending, completed))
                self.assertEqual(memory.read(Address("R", 704), 2), length)
                self.assertEqual(memory.snapshot_bytes("R", 714, length), payload)
                self.assertFalse(memory.read(Address("R", 9000, 0), 1))

    def test_windw331_and_332_register_or_replace_full_tool_records(self):
        length = 76
        payload = struct.pack("<I", 1234) + bytes(length - 4)
        for code, magazine, selector in ((331, 2, 9), (332, 0, 1234)):
            with self.subTest(function_code=code):
                header = struct.pack("<HHHhhhH", code, 0, length, magazine, 0, selector, 0)
                request = struct.pack("<HHHhh", code, length, magazine, 0, selector) + payload
                fixture = CncFixtureSet(3310 + code, ("window", "tool-pair"),
                    (CncResponse(52, code, request, payload, 0, 2,
                                 "manual full tool-management record", 2),),
                    provenance=f"manual fixture for WINDW/{code}")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, header + payload)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, code,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, code,
                                              True, 2, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.snapshot_bytes("R", 714, length), payload)

    def test_windr440_reads_requested_or_current_multi_edge_data(self):
        for requested_edge, returned_edge in ((3, 3), (0, 1)):
            with self.subTest(requested_edge=requested_edge):
                edge_data = bytearray(48)
                edge_data[12] = 1
                payload = struct.pack("<i", returned_edge) + bytes(edge_data)
                request = struct.pack("<Hhhhi", 440, 2, 0, 7, requested_edge)
                fixture = CncFixtureSet(4440 + requested_edge, ("window", "multi-edge-tools"),
                    (CncResponse(51, 440, request, payload, 0, 2,
                                 "manual 5.7.26 edge read", 2),),
                    provenance="manual 5.7.26 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhHi", 440, 0, 0,
                    2, 0, 7, 0, requested_edge))
                pending, completed = {}, {}
                self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                                 0, pending, completed))
                self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                                0, pending, completed))
                self.assertEqual(memory.read(Address("R", 704), 2), 48)
                self.assertEqual(memory.read(Address("R", 718), 4, signed=True), returned_edge)
                self.assertEqual(memory.snapshot_bytes("R", 722, 48), bytes(edge_data))

    def test_windw439_writes_multi_edge_record_and_returns_selected_edge(self):
        edge_data = bytearray(48)
        edge_data[12] = 1
        edge = 4
        request = struct.pack("<HHhhhiI", 439, 48, 2, 0, 7, edge, 0) + bytes(edge_data)
        fixture = CncFixtureSet(4439, ("window", "multi-edge-tools"),
            (CncResponse(52, 439, request, struct.pack("<i", edge) + bytes(edge_data),
                         0, 2, "manual 5.7.25 edge write", 2),),
            provenance="manual 5.7.25 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        header = struct.pack("<HHHhhhH", 439, 0, 48, 2, 0, 7, 0)
        memory.write_bytes(control, header + struct.pack("<iI", edge, 0) + bytes(edge_data))
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, fixture, "B", None, 4,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, fixture, "B", None, 4,
                                      True, 2, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 718), 4, signed=True), edge)
        self.assertEqual(memory.snapshot_bytes("R", 722, 48), bytes(edge_data))

    def test_windw441_writes_one_typed_edge_field_with_exact_width(self):
        edge, value = 2, 123456
        data = struct.pack("<I", value)
        request = struct.pack("<HHhhhiI", 441, 4, 2, 2, 7, edge, 0) + data
        fixture = CncFixtureSet(4441, ("window", "multi-edge-tools"),
            (CncResponse(52, 441, request, struct.pack("<i", edge) + data,
                         0, 2, "manual 5.7.27 typed edge write", 2),),
            provenance="manual 5.7.27 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        header = struct.pack("<HHHhhhH", 441, 0, 4, 2, 2, 7, 0)
        memory.write_bytes(control, header + struct.pack("<iI", edge, 0) + data)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, fixture, "B", None, 7,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, fixture, "B", None, 7,
                                      True, 2, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 718), 4, signed=True), edge)
        self.assertEqual(memory.snapshot_bytes("R", 722, 4), data)

    def test_windw422_searches_and_writes_typed_tool_fields(self):
        for data_type, value in ((2, struct.pack("<I", 1200)),
                                 (6, b"\x05"), (100, b"")):
            with self.subTest(data_type=data_type):
                length = len(value)
                request = struct.pack("<HHhhhii", 422, length, 0,
                    data_type, 0, 5, 7) + value
                fixture = CncFixtureSet(4422 + data_type, ("window", "tool-pair"),
                    (CncResponse(52, 422, request, value, 0, 2,
                                 "manual 5.7.15 typed search write", 2),),
                    provenance="manual 5.7.15 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                header = struct.pack("<HHHhhhHii", 422, 0, length, 0,
                    data_type, 0, 0, 5, 7)
                memory.write_bytes(control, header + value)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None,
                                               data_type, True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None,
                                              data_type, True, 2, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                if value:
                    self.assertEqual(memory.snapshot_bytes("R", 722, length), value)

    def test_windw422_invalid_data_type_completion_four_across_profiles(self):
        request = struct.pack("<HHhhhii", 422, 0, 0, 999, 0, 5, 7)
        response = CncResponse(52, 422, request, b"", 4, 1,
            "manual 5.7.15 invalid data type", effective_cycle=1)
        fixture = CncFixtureSet(4423, ("window", "tool-pair"), (response,),
            provenance="manual 5.7.15 invalid-type fixture")
        for profile in "ABCD":
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhHii", 422, 0, 0,
                    0, 999, 0, 0, 5, 7))
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, profile, None, 0,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, profile, None, 0,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 4)
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertTrue(memory.read_bit(flag))

    def test_windw419_and_windr421_search_and_transfer_full_records(self):
        record = struct.pack("<I", 5678) + bytes(76 - 4)
        for code, write in ((419, True), (421, False)):
            with self.subTest(function_code=code):
                wire_length = 84
                request = struct.pack("<HHhhhii", code, wire_length, 0, 0, 0, 2, 7)
                if write:
                    request += record
                fixture = CncFixtureSet(4420 + code, ("window", "tool-pair"),
                    (CncResponse(52 if write else 51, code, request, record, 0, 2,
                                 "manual search by magazine/pot", 2),),
                    provenance=f"manual fixture for CNC/{code}")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                header = struct.pack("<HHHhhhHii", code, 0,
                                     wire_length if write else 0, 0, 0, 0, 0, 2, 7)
                memory.write_bytes(control, header + (record if write else bytes(76)))
                pending, completed = {}, {}
                if write:
                    self.assertFalse(execute_windw(memory, control, fixture, "B", None, 9,
                                                   True, 0, pending, completed))
                    self.assertTrue(execute_windw(memory, control, fixture, "B", None, 9,
                                                  True, 2, pending, completed))
                else:
                    self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                                     9, pending, completed))
                    self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                                    9, pending, completed))
                self.assertEqual(memory.read(Address("R", 704), 2), 84)
                self.assertEqual(memory.snapshot_bytes("R", 722, 76), record)

    def test_manual_all_axes_workpiece_offset_read_write(self):
        axes = (-10, 20, -30)
        request = struct.pack("<hh", 0, -1)
        read_fixture = CncFixtureSet(15015, ("window",),
            (CncResponse(51, 15, request, struct.pack("<3i", *axes), 0, 0,
                         "manual 5.4.4 all-axis offsets"),), axis_coordinates=(0,0,0),
            provenance="manual 5.4.4 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write_bytes(control, struct.pack("<HHHhh", 15, 0, 0, 0, -1))
        self.assertTrue(execute_windr28(memory, control, read_fixture, "B", True, 0))
        self.assertEqual(memory.read(Address("R", 704), 2), 12)
        self.assertEqual(memory.snapshot_bytes("R", 710, 12), struct.pack("<3i", *axes))

        write_payload = struct.pack("<3i", -1, -2, -3)
        write_request = struct.pack("<HHhh", 16, 12, 1, -1) + write_payload
        write_fixture = CncFixtureSet(15016, ("window",),
            (CncResponse(52, 16, write_request, write_payload, 0, 1,
                         "manual 5.4.5 all-axis write", 1),), axis_coordinates=(0,0,0),
            provenance="manual 5.4.5 fixture")
        memory.write_bytes(control, struct.pack("<HHHhh", 16, 0, 12, 1, -1) + write_payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, write_fixture, "B", None, 15,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, write_fixture, "B", None, 15,
                                      True, 1, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)

    def test_windr_15_returns_manual_group_and_axis_completions_3_and_4_across_profiles(self):
        cases = ((307, 1, 3), (0, 4, 4))
        for profile in ("A", "B", "C", "D"):
            fixture = CncFixtureSet(15017 + ord(profile), ("window",), (),
                axis_coordinates=(0, 0, 0),
                provenance="FANUC B-64513EN/01 §5.4.4 error fixtures")
            for index, (group, axis, completion) in enumerate(cases):
                with self.subTest(profile=profile, group=group, axis=axis, completion=completion):
                    memory = MemoryStore(memory_profile(profile).areas)
                    control = Address("R", 700)
                    memory.write_bytes(control, struct.pack("<HHHhh", 15, 0, 0, group, axis))
                    memory.write_bytes(Address("R", 710), b"\xA5" * 12)
                    self.assertTrue(execute_windr28(memory, control, fixture, profile, True, index))
                    self.assertEqual(memory.read(Address("R", 702), 2), completion)
                    self.assertEqual(memory.read(Address("R", 704), 2), 0)
                    self.assertEqual(memory.snapshot_bytes("R", 710, 12), b"\xA5" * 12)

    def test_windw_16_returns_invalid_all_axis_length_after_delay_atomically_across_profiles(self):
        payload = struct.pack("<2i", -11, 22)
        request = struct.pack("<HHhh", 16, len(payload), 1, -1) + payload
        control_data = struct.pack("<HHHhh", 16, 0, len(payload), 1, -1) + payload
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                response = CncResponse(52, 16, request, b"", 2, 1,
                    "FANUC B-64513EN/01 §5.4.5 invalid data length", effective_cycle=1)
                fixture = CncFixtureSet(16017 + ord(profile), ("window",), (response,),
                    axis_coordinates=(0, 0, 0),
                    provenance="manual 5.4.5 invalid multi-axis length")
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write_bytes(control, control_data)
                pending, completed = {}, {}
                before_payload = memory.snapshot_bytes("R", 710, len(payload))
                self.assertFalse(execute_windw(memory, control, fixture, profile, None, 17,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, profile, None, 17,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 2)
                self.assertEqual(memory.snapshot_bytes("R", 710, len(payload)), before_payload)
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertTrue(memory.read_bit(flag))

    def test_windw_16_returns_missing_coordinate_pair_option_across_profiles(self):
        payload = struct.pack("<i", -11)
        request = struct.pack("<HHhh", 16, 4, 7, 1) + payload
        control_data = struct.pack("<HHHhh", 16, 0, 4, 7, 1) + payload
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                response = CncResponse(52, 16, request, b"", 6, 1,
                    "FANUC B-64513EN/01 §5.4.5 workpiece-coordinate-pairs option absent",
                    effective_cycle=1)
                fixture = CncFixtureSet(16027 + ord(profile), ("window",), (response,),
                    axis_coordinates=(0, 0, 0),
                    provenance="manual 5.4.5 missing coordinate-pair option")
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write_bytes(control, control_data)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, profile, None, 18,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, profile, None, 18,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 6)
                self.assertEqual(memory.snapshot_bytes("R", 710, 4), payload)
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertTrue(memory.read_bit(flag))

    def test_manual_all_axes_integer_parameter_and_setting_read_write_widths(self):
        axis_count = (0, 0, 0)
        param_payload = struct.pack("<3h", 1, -2, 3)
        param_request = struct.pack("<HHhh", 18, 6, 100, -1) + param_payload
        param_fixture = CncFixtureSet(1800, ("window",),
            (CncResponse(52, 18, param_request, param_payload, 0, 1,
                         "manual 5.4.7 integer parameter", 1),),
            axis_coordinates=axis_count, parameter_widths=((100, 2),),
            provenance="manual 5.4.7 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write_bytes(control, struct.pack("<HHHhh", 18, 0, 6, 100, -1) + param_payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, param_fixture, "B", None, 18,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, param_fixture, "B", None, 18,
                                      True, 1, pending, completed))

        for code in (19, 155):
            request = struct.pack("<hh", 501, -1)
            setting_data = struct.pack("<3H", 11, 22, 33)
            fixture = CncFixtureSet(1900 + code, ("window",),
                (CncResponse(51, code, request, setting_data, 0, 0,
                             "manual 5.4.10 all-axis setting read"),),
                axis_coordinates=axis_count, provenance=f"manual setting fixture {code}")
            memory.write_bytes(control, struct.pack("<HHHhh", code, 0, 0, 501, -1))
            self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 0))
            self.assertEqual(memory.snapshot_bytes("R", 710, 6), setting_data)

        setting_data = b"\x01\x02\x03"
        setting_request = struct.pack("<HHhh", 20, 3, 501, -1) + setting_data
        setting_fixture = CncFixtureSet(2000, ("window",),
            (CncResponse(52, 20, setting_request, setting_data, 0, 1,
                         "manual 5.4.11 all-axis setting write", 1),),
            axis_coordinates=axis_count, provenance="manual 5.4.11 fixture")
        memory.write_bytes(control, struct.pack("<HHHhh", 20, 0, 3, 501, -1) + setting_data)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, setting_fixture, "B", None, 20,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, setting_fixture, "B", None, 20,
                                      True, 1, pending, completed))

    def test_windw_18_accepts_fixture_selected_range_and_option_completions_across_profiles(self):
        payload = b"\xFF\x7F"
        request = struct.pack("<HHhh", 18, len(payload), 100, 1) + payload
        for profile in ("A", "B", "C", "D"):
            for completion in (5, 6):
                with self.subTest(profile=profile, completion=completion):
                    response = CncResponse(52, 18, request, b"", completion, 1,
                        f"FANUC B-64513EN/01 §5.4.7 parameter write completion {completion}",
                        effective_cycle=1)
                    fixture = CncFixtureSet(18017 + ord(profile) * 10 + completion,
                        ("window",), (response,), axis_coordinates=(0, 0, 0),
                        parameter_widths=((100, 2),),
                        provenance="manual §5.4.7 fixture-selected parameter range/option outcome")
                    memory = MemoryStore(memory_profile(profile).areas)
                    control = Address("R", 700)
                    control_data = struct.pack("<HHHhh", 18, 0, len(payload), 100, 1) + payload
                    memory.write_bytes(control, control_data)
                    pending, completed = {}, {}
                    self.assertFalse(execute_windw(memory, control, fixture, profile, None, 18,
                                                   True, 0, pending, completed))
                    self.assertTrue(execute_windw(memory, control, fixture, profile, None, 18,
                                                  True, 1, pending, completed))
                    self.assertEqual(memory.read(Address("R", 702), 2), completion)
                    self.assertEqual(memory.snapshot_bytes("R", 710, len(payload)), payload)
                    flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                    self.assertTrue(memory.read_bit(flag))

    def test_windw_20_accepts_fixture_selected_range_option_and_state_completions_across_profiles(self):
        payload = struct.pack("<h", -321)
        request = struct.pack("<HHhh", 20, len(payload), 501, 1) + payload
        for profile in ("A", "B", "C", "D"):
            for completion in (5, 6, 113):
                with self.subTest(profile=profile, completion=completion):
                    response = CncResponse(52, 20, request, b"", completion, 1,
                        f"FANUC B-64513EN/01 §5.4.11 setting write completion {completion}",
                        effective_cycle=1)
                    fixture = CncFixtureSet(20017 + ord(profile) * 10 + completion,
                        ("window",), (response,), axis_coordinates=(0, 0, 0),
                        provenance="manual §5.4.11 fixture-selected setting outcome")
                    memory = MemoryStore(memory_profile(profile).areas)
                    control = Address("R", 700)
                    control_data = struct.pack("<HHHhh", 20, 0, len(payload), 501, 1) + payload
                    memory.write_bytes(control, control_data)
                    pending, completed = {}, {}
                    self.assertFalse(execute_windw(memory, control, fixture, profile, None, 20,
                                                   True, 0, pending, completed))
                    self.assertTrue(execute_windw(memory, control, fixture, profile, None, 20,
                                                  True, 1, pending, completed))
                    self.assertEqual(memory.read(Address("R", 702), 2), completion)
                    self.assertEqual(memory.snapshot_bytes("R", 710, len(payload)), payload)
                    flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                    self.assertTrue(memory.read_bit(flag))

    def test_windr434_reads_signed_free_numbers_and_option_error(self):
        request = struct.pack("<HHhhh", 434, 0, 0, 0, 0)
        values = struct.pack("<8h", 1, 5, -1, 7, 8, -2, -2, -2)
        for options, completion, data in ((
                ("window", "tool-pair"), 0, values),
                (("window",), 6, b"")):
            with self.subTest(options=options):
                fixture = CncFixtureSet(2434 + completion, options,
                    (CncResponse(51, 434, request, data, completion, 0,
                                 "manual 5.7.24 free tool numbers"),),
                    provenance="manual 5.7.24 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhH", 434, 0, 0, 0, 0, 0, 0) + bytes(16))
                self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 0))
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                self.assertEqual(memory.read(Address("R", 704), 2), 16)
                if data:
                    self.assertEqual(memory.snapshot_bytes("R", 714, 16), values)

    def test_windw367_shifts_magazine_and_reports_invalid_shift_count(self):
        for count, completion, detail in ((3, 0, 0), (0, 3, 2)):
            with self.subTest(count=count):
                request = struct.pack("<HHhhh", 367, 0, 2, -1, count)
                fixture = CncFixtureSet(2367 + count, ("window", "tool-pair"),
                    (CncResponse(52, 367, request, b"", completion, 1,
                                 "manual 5.7.9 magazine shift", 1,
                                 detailed_completion=detail),),
                    provenance="manual 5.7.9 fixture")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhH", 367, 0, 0, 2, -1, count, 0))
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, 0,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, 0,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                self.assertEqual(memory.read(Address("R", 712), 2), detail)

    def test_windr330_searches_for_free_pot_and_returns_magazine_pot(self):
        request = struct.pack("<HHhhh", 330, 0, 2, 1, 6)
        result = struct.pack("<hh", 2, 8)
        fixture = CncFixtureSet(2330, ("window", "tool-pair"),
            (CncResponse(51, 330, request, result, 0, 2,
                         "manual 5.7.2 free-pot search", 2),),
            provenance="manual 5.7.2 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write_bytes(control, struct.pack("<HHHhhhH", 330, 0, 0, 2, 1, 6, 0) + bytes(4))
        pending, completed = {}, {}
        self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                         330, pending, completed))
        self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                        330, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.snapshot_bytes("R", 714, 4), result)

    def test_windr330_maps_invalid_pot_to_detailed_completion(self):
        request = struct.pack("<HHhhh", 330, 0, 2, 1, -1)
        fixture = CncFixtureSet(2331, ("window", "tool-pair"),
            (CncResponse(51, 330, request, b"", 3, 1,
                         "manual 5.7.2 invalid pot selector", 1,
                         detailed_completion=22),),
            provenance="manual 5.7.2 detailed completion fixture")
        for profile in "ABCD":
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhhhH", 330, 0, 0, 2, 1, -1, 0) + bytes(4))
                pending, completed = {}, {}
                self.assertFalse(execute_windr28(memory, control, fixture, profile, True, 0,
                                                 331, pending, completed))
                self.assertTrue(execute_windr28(memory, control, fixture, profile, True, 1,
                                                331, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 3)
                self.assertEqual(memory.read(Address("R", 712), 2), 22)

    def test_windw329_exchanges_magazine_tool_data_with_delayed_response(self):
        payload = struct.pack("<hhhh", 2, 0, 3, 4)
        request = struct.pack("<HHhhH", 329, 8, 0, 0, 0) + payload
        fixture = CncFixtureSet(2329,
            ("window", "tool-pair", "tool-storage-position-reservation", "exchange-type-enabled"),
            (CncResponse(52, 329, request, payload, 0, 2,
                         "manual 5.7.1 magazine exchange", 2),),
            provenance="manual 5.7.1 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write_bytes(control, struct.pack("<HHHhhH", 329, 0, 8, 0, 0, 0) + b"\0\0" + payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, fixture, "B", None, 0,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, fixture, "B", None, 0,
                                      True, 2, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 8)
        self.assertEqual(memory.snapshot_bytes("R", 712, 10), b"\0\0" + payload)
        self.assertFalse(memory.read_bit(Address("R", 9000, 0)))

    def test_windw329_reports_manual_detailed_invalid_magazine(self):
        payload = struct.pack("<hhhh", 0, 0, 3, 4)
        request = struct.pack("<HHhhH", 329, 8, 0, 0, 0) + payload
        fixture = CncFixtureSet(2330,
            ("window", "tool-pair"),
            (CncResponse(52, 329, request, b"", 5, 1,
                         "manual 5.7.1 invalid first magazine", 1,
                         detailed_completion=21),),
            provenance="manual 5.7.1 detailed completion fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write_bytes(control, struct.pack("<HHHhhH", 329, 0, 8, 0, 0, 0) + b"\0\0" + payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, fixture, "B", None, 0,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, fixture, "B", None, 0,
                                      True, 2, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 5)
        self.assertEqual(memory.read(Address("R", 712), 2), 21)

    def test_windr38_reads_multiple_unsigned_tool_groups(self):
        groups = struct.pack("<III", 7, 19, 22)
        fixture = CncFixtureSet(693, ("window", "tool-life-management"),
            (CncResponse(51, 38, struct.pack("<hh", 0, 845), groups, 0, 0,
                         "manual 5.6.1 tool number belongs to three groups"),),
            provenance="manual 5.6.1 multi-group tool-life fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 38, 2)
        memory.write(Address("R", 706), 0, 2)
        memory.write(Address("R", 708), 845, 2, signed=True)
        self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 0))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 12)
        self.assertEqual(memory.snapshot_bytes("R", 710, 12), groups)

    def test_windr39_reads_unsigned_tool_group_count_and_option_error(self):
        count = struct.pack("<I", 32)
        fixture = CncFixtureSet(696, ("window", "tool-life-management"),
            (CncResponse(51, 39, struct.pack("<hh", 0, 0), count, 0, 0,
                         "manual 5.6.2 tool group count"),),
            provenance="manual 5.6.2 tool-life fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 39, 2)
        self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 0))
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 710), 4), 32)
        option_off = CncFixtureSet(697, ("window",), (), provenance="option absent")
        self.assertTrue(execute_windr28(memory, control, option_off, "B", True, 0))
        self.assertEqual(memory.read(Address("R", 702), 2), 6)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_windr40_to_42_read_manual_tool_group_values(self):
        for code, value in ((40, 8), (41, 3600), (42, 17)):
            with self.subTest(function_code=code):
                payload = struct.pack("<I", value)
                request = struct.pack("<hh", 12, 0)
                fixture = CncFixtureSet(700 + code, ("window", "tool-life-management"),
                    (CncResponse(51, code, request, payload, 0, 0,
                                 f"manual 5.6 tool-life function {code}"),),
                    provenance=f"manual fixture for WINDR/{code}")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write(control, code, 2)
                memory.write(Address("R", 706), 12, 2, signed=True)
                memory.write(Address("R", 708), 0, 2, signed=True)
                self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 0))
                self.assertEqual(memory.read(Address("R", 704), 2), 4)
                self.assertEqual(memory.read(Address("R", 710), 4), value)

    def test_windr43_to_49_read_manual_tool_metadata_and_status(self):
        for code in range(43, 50):
            with self.subTest(function_code=code):
                value = 2 if code in {47, 48} else 1234 + code
                payload = struct.pack("<I", value)
                request = struct.pack("<hh", 12, 3)
                fixture = CncFixtureSet(800 + code, ("window", "tool-life-management"),
                    (CncResponse(51, code, request, payload, 0, 0,
                                 f"manual 5.6 tool metadata {code}"),),
                    provenance=f"manual fixture for WINDR/{code}")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write(control, code, 2)
                memory.write(Address("R", 706), 12, 2, signed=True)
                memory.write(Address("R", 708), 3, 2, signed=True)
                self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 0))
                self.assertEqual(memory.read(Address("R", 704), 2), 4)
                self.assertEqual(memory.read(Address("R", 710), 4), value)

    def test_windr160_reads_counter_type_and_rejects_undefined_value(self):
        payload = struct.pack("<H", 2)
        request = struct.pack("<hh", 12, 0)
        fixture = CncFixtureSet(960, ("window", "tool-life-management"),
            (CncResponse(51, 160, request, payload, 0, 0,
                         "manual 5.6.13 real-time counter type"),),
            provenance="manual 5.6.13 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 160, 2)
        memory.write(Address("R", 706), 12, 2, signed=True)
        self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 0))
        self.assertEqual(memory.read(Address("R", 704), 2), 2)
        self.assertEqual(memory.read(Address("R", 710), 2), 2)
        bad_fixture = CncFixtureSet(961, ("window", "tool-life-management"),
            (CncResponse(51, 160, request, struct.pack("<H", 3), 0, 0,
                         "invalid documented counter type"),), provenance="invalid type")
        with self.assertRaisesRegex(ValueError, "counter type"):
            execute_windr28(memory, control, bad_fixture, "B", True, 0)

    def test_windr200_and_201_use_four_byte_tool_number_header(self):
        cases = ((200, 0, 12345678, struct.pack("<II", 7, 8)),
                 (201, 12, 12345678, struct.pack("<I", 2)),
                 (227, 12, 12345678, struct.pack("<I", 12)),
                 (228, 12, 12345678, struct.pack("<I", 13)))
        for code, group, tool, payload in cases:
            with self.subTest(function_code=code):
                request = struct.pack("<HI", group, tool)
                fixture = CncFixtureSet(1200 + code, ("window", "tool-life-management"),
                    (CncResponse(51, code, request, payload, 0, 0,
                                 f"manual 5.6.{code - 175} eight-digit tool fixture"),),
                    provenance=f"manual fixture WINDR/{code}")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write(control, code, 2)
                memory.write(Address("R", 706), group, 2, signed=True)
                memory.write(Address("R", 708), tool, 4)
                self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 0))
                self.assertEqual(memory.read(Address("R", 704), 2), len(payload))
                self.assertEqual(memory.snapshot_bytes("R", 712, len(payload)), payload)

    def test_windw229_to_231_write_eight_digit_tool_metadata(self):
        for code, length, value in ((229, 4, 12), (230, 4, 13), (231, 2, 2)):
            with self.subTest(function_code=code):
                payload = struct.pack("<I" if length == 4 else "<H", value)
                request = struct.pack("<HHHI", code, length, 12, 12345678) + payload
                fixture = CncFixtureSet(1400 + code, ("window", "tool-life-management"),
                    (CncResponse(52, code, request, payload, 0, 1,
                                 f"manual 5.6 extended tool write {code}", 1),),
                    provenance=f"manual fixture for WINDW/{code}")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write(control, code, 2)
                memory.write(Address("R", 704), length, 2)
                memory.write(Address("R", 706), 12, 2, signed=True)
                memory.write(Address("R", 708), 12345678, 4)
                memory.write_bytes(Address("R", 712), payload)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, 19,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, 19,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.snapshot_bytes("R", 712, length), payload)

    def test_windw202_registers_eight_digit_tool_and_life_configuration(self):
        tool_number = 12345678
        payload = struct.pack("<HHI", 12, 1, 5000)
        request = struct.pack("<HHHI", 202, 8, 0, tool_number) + payload
        fixture = CncFixtureSet(1500, ("window", "tool-life-management"),
            (CncResponse(52, 202, request, payload, 0, 2,
                         "manual 5.6.27 delayed registration", 2),),
            provenance="manual 5.6.27 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 202, 2)
        memory.write(Address("R", 704), 8, 2)
        memory.write(Address("R", 708), tool_number, 4)
        memory.write_bytes(Address("R", 712), payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, fixture, "B", None, 20,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, fixture, "B", None, 20,
                                      True, 2, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 712, 8), payload)

    def test_windw164_to_166_write_tool_life_scalars_with_delayed_echo(self):
        for code, length, value in ((164, 4, 1200), (165, 4, 12), (166, 2, 1),
                                    (327, 4, 55), (328, 4, 900)):
            with self.subTest(function_code=code):
                payload = struct.pack("<I" if length == 4 else "<H", value)
                request = struct.pack("<HHhh", code, length, 12, 0) + payload
                fixture = CncFixtureSet(1000 + code,
                    ("window", "tool-life-management", "tool-life-management-b"),
                    (CncResponse(52, code, request, payload, 0, 2,
                                 f"manual 5.6.{code - 149} delayed write echo", 2),),
                    provenance=f"manual fixture for WINDW/{code}")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write(control, code, 2)
                memory.write(Address("R", 704), length, 2)
                memory.write(Address("R", 706), 12, 2, signed=True)
                memory.write(Address("R", 708), 0, 2, signed=True)
                memory.write_bytes(Address("R", 710), payload)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, 7,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, 7,
                                              True, 2, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.snapshot_bytes("R", 710, length), payload)
                self.assertEqual(pending, {})

    def test_windw327_requires_tool_life_management_b_option(self):
        payload = struct.pack("<I", 55)
        request = struct.pack("<HHhh", 327, 4, 12, 0) + payload
        fixture = CncFixtureSet(1600, ("window", "tool-life-management"),
            (CncResponse(52, 327, request, payload, 0, 1,
                         "manual 5.6.36 B option fixture", 1),),
            provenance="tool-life B option absent")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 327, 2)
        memory.write(Address("R", 704), 4, 2)
        memory.write(Address("R", 706), 12, 2, signed=True)
        memory.write_bytes(Address("R", 710), payload)
        with self.assertRaisesRegex(ValueError, "tool-life-management-B"):
            execute_windw(memory, control, fixture, "B", None, 21, True, 0, {}, {})

    def test_windw324_to_326_delete_or_clear_without_data_area(self):
        for code, order in ((324, 0), (325, 3), (326, 0)):
            with self.subTest(function_code=code):
                request = struct.pack("<HHhh", code, 0, 12, order)
                fixture = CncFixtureSet(1700 + code, ("window", "tool-life-management"),
                    (CncResponse(52, code, request, b"", 0, 1,
                                 f"manual tool-life deletion {code}", 1),),
                    provenance=f"manual fixture for WINDW/{code}")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write(control, code, 2)
                memory.write(Address("R", 706), 12, 2, signed=True)
                memory.write(Address("R", 708), order, 2, signed=True)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, 22,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, 22,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)
                self.assertEqual(pending, {})

    def test_windr395_reads_and_windw396_writes_one_pitch_error_byte(self):
        read_request = struct.pack("<hh", 5, 0)
        read_fixture = CncFixtureSet(1800, ("window",),
            (CncResponse(51, 395, read_request, b"\xfe", 0, 0,
                         "manual 5.4.29 pitch-error read"),),
            provenance="manual 5.4.29 fixture")
        read_memory = MemoryStore(memory_profile("B").areas)
        read_control = Address("R", 700)
        read_memory.write(read_control, 395, 2)
        read_memory.write(Address("R", 706), 5, 2, signed=True)
        self.assertTrue(execute_windr28(read_memory, read_control, read_fixture, "B", True, 0))
        self.assertEqual(read_memory.read(Address("R", 704), 2), 1)
        self.assertEqual(read_memory.read(Address("R", 710), 1), 0xFE)

        payload = b"\x7f"
        request = struct.pack("<HHhh", 396, 1, 5, 0) + payload
        write_fixture = CncFixtureSet(1801, ("window",),
            (CncResponse(52, 396, request, payload, 0, 1,
                         "manual 5.4.30 delayed pitch-error write", 1),),
            provenance="manual 5.4.30 fixture")
        write_memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        write_memory.write(control, 396, 2)
        write_memory.write(Address("R", 704), 1, 2)
        write_memory.write(Address("R", 706), 5, 2, signed=True)
        write_memory.write_bytes(Address("R", 710), payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(write_memory, control, write_fixture, "B", None, 23,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(write_memory, control, write_fixture, "B", None, 23,
                                      True, 1, pending, completed))
        self.assertEqual(write_memory.read(Address("R", 702), 2), 0)
        self.assertEqual(write_memory.snapshot_bytes("R", 710, 1), payload)

    def test_windw396_invalid_length_completion_two_across_profiles(self):
        request = struct.pack("<HHhh", 396, 0, 5, 0)
        response = CncResponse(52, 396, request, b"", 2, 1,
            "manual 5.4.30 invalid pitch-error data length", effective_cycle=1)
        fixture = CncFixtureSet(1802, ("window",), (response,),
            provenance="manual 5.4.30 invalid-length fixture")
        for profile in "ABCD":
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write_bytes(control, struct.pack("<HHHhh", 396, 0, 0, 5, 0))
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, profile, None, 0,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, profile, None, 0,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 2)
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertTrue(memory.read_bit(flag))

    def test_windw431_creates_tool_figure_and_checks_tditl(self):
        from fls.domain.fanuc_document import ProfileMetadata
        payload = struct.pack("<h", 8)
        request = struct.pack("<HHhh", 431, 2, 0, 0) + payload
        success = CncFixtureSet(1900, ("window", "tool-figure-making"),
            (CncResponse(52, 431, request, payload, 0, 1,
                         "manual 5.4.31 delayed tool-figure creation", 1),),
            provenance="manual 5.4.31 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 431, 2)
        memory.write(Address("R", 704), 2, 2)
        memory.write_bytes(Address("R", 710), payload)
        context = ProfileMetadata("0i-F PMC(MEM-B)", "binary", {"10930": "0"}, "manual fixture")
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, success, "B", context, 24,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, success, "B", context, 24,
                                      True, 1, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)

        blocked = CncFixtureSet(1901, ("window", "tool-figure-making"),
            (CncResponse(52, 431, request, b"", 6, 1,
                         "manual 10930#2 TDITL inhibits tool-figure creation", 1),),
            provenance="manual parameter 10930#2 fixture")
        memory.write(control, 431, 2)
        memory.write(Address("R", 702), 0, 2)
        context = ProfileMetadata("0i-F PMC(MEM-B)", "binary", {"TDITL": "1"}, "manual fixture")
        pending.clear()
        completed.clear()
        self.assertFalse(execute_windw(memory, control, blocked, "B", context, 24,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, blocked, "B", context, 24,
                                      True, 1, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 6)

    def test_windw436_changes_interference_object_with_delayed_response(self):
        payload = struct.pack("<h", 10)
        request = struct.pack("<HHhh", 436, 2, 4, 0) + payload
        fixture = CncFixtureSet(2000, ("window", "built-in-3d-interference"),
            (CncResponse(52, 436, request, payload, 0, 1,
                         "manual 5.4.33 interference object update", 1),),
            provenance="manual 5.4.33 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 436, 2)
        memory.write(Address("R", 704), 2, 2)
        memory.write(Address("R", 706), 4, 2, signed=True)
        memory.write_bytes(Address("R", 710), payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(memory, control, fixture, "B", None, 25,
                                       True, 0, pending, completed))
        self.assertTrue(execute_windw(memory, control, fixture, "B", None, 25,
                                      True, 1, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 710, 2), payload)

    def test_windr437_and_windw438_use_extended_macro_number_and_null_encoding(self):
        read_request = struct.pack("<HiH", 437, 100, 2)
        read_data = struct.pack("<ih", 123, 2)
        fixture = CncFixtureSet(2100, ("window", "custom-macro-variables"),
            (CncResponse(51, 437, read_request, read_data, 0, 2,
                         "manual 5.4.14 delayed extended macro read", 2),),
            provenance="manual 5.4.14 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 437, 2)
        memory.write(Address("R", 706), 100, 4, signed=True)
        memory.write(Address("R", 710), 2, 2)
        pending, completed = {}, {}
        self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                         26, pending, completed))
        self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                        26, pending, completed))
        self.assertEqual(memory.read(Address("R", 704), 2), 6)
        self.assertEqual(memory.snapshot_bytes("R", 712, 6), read_data)

        payload = struct.pack("<ih", 0, -1)
        write_request = struct.pack("<HHiH", 438, 6, 100, 0) + payload
        write_fixture = CncFixtureSet(2101, ("window", "custom-macro-variables"),
            (CncResponse(52, 438, write_request, payload, 0, 1,
                         "manual 5.4.15 delayed null macro write", 1),),
            provenance="manual 5.4.15 null fixture")
        write_memory = MemoryStore(memory_profile("B").areas)
        write_control = Address("R", 700)
        write_memory.write(write_control, 438, 2)
        write_memory.write(Address("R", 704), 6, 2)
        write_memory.write(Address("R", 706), 100, 4, signed=True)
        write_memory.write(Address("R", 710), 0, 2)
        write_memory.write_bytes(Address("R", 712), payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw(write_memory, write_control, write_fixture,
                                       "B", None, 27, True, 0, pending, completed))
        self.assertTrue(execute_windw(write_memory, write_control, write_fixture,
                                      "B", None, 27, True, 1, pending, completed))
        self.assertEqual(write_memory.read(Address("R", 702), 2), 0)
        self.assertEqual(write_memory.snapshot_bytes("R", 712, 6), payload)

    def test_windr433_reads_detailed_alarms_and_manual_unused_record_fill(self):
        records = struct.pack("<H", 1) + struct.pack("<Ihh", 1, 6, 302) + struct.pack("<Ihh", 0, -1, -1)
        request = struct.pack("<hh", 2, -1)
        fixture = CncFixtureSet(2200, ("window",),
            (CncResponse(51, 433, request, records, 0, 2,
                         "manual 5.4.32 two-slot detailed alarm result", 2),),
            provenance="manual 5.4.32 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 433, 2)
        memory.write(Address("R", 706), 2, 2, signed=True)
        memory.write(Address("R", 708), -1, 2, signed=True)
        pending, completed = {}, {}
        self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                         28, pending, completed))
        self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                        28, pending, completed))
        self.assertEqual(memory.read(Address("R", 704), 2), 18)
        self.assertEqual(memory.snapshot_bytes("R", 710, 18), records)

    def test_windr409_reads_tool_life_and_detailed_not_found_completion(self):
        tool_type, count_type = 12345, 0
        request = struct.pack("<ih", tool_type, count_type)
        data = struct.pack("<IIIIIHBB", tool_type, 1000, 800, 2000, 500, 3, 1, count_type)
        fixture = CncFixtureSet(2300, ("window",),
            (CncResponse(51, 409, request, data, 0, 2,
                         "manual 5.7.11 total tool-life data", 2),),
            provenance="manual 5.7.11 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 409, 2)
        memory.write(Address("R", 706), tool_type, 4, signed=True)
        memory.write(Address("R", 710), count_type, 2, signed=True)
        pending, completed = {}, {}
        self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                         29, pending, completed))
        self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                        29, pending, completed))
        self.assertEqual(memory.read(Address("R", 704), 2), 24)
        self.assertEqual(memory.read(Address("R", 712), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 714, 24), data)

        missing = CncFixtureSet(2301, ("window",),
            (CncResponse(51, 409, request, b"", 3, 1,
                         "manual 5.7.11 no matching type", effective_cycle=4, detailed_completion=28),),
            provenance="manual detailed completion 28")
        pending.clear()
        completed.clear()
        self.assertFalse(execute_windr28(memory, control, missing, "B", True, 3,
                                         29, pending, completed))
        self.assertTrue(execute_windr28(memory, control, missing, "B", True, 4,
                                        29, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 3)
        self.assertEqual(memory.read(Address("R", 712), 2), 28)

    def test_windr409_detailed_not_found_completion_across_profiles(self):
        tool_type, count_type = 12345, 0
        request = struct.pack("<ih", tool_type, count_type)
        response = CncResponse(51, 409, request, b"", 3, 1,
            "manual 5.7.11 no matching tool type", effective_cycle=1,
            detailed_completion=28)
        fixture = CncFixtureSet(2409, ("window", "tool-life-management"), (response,),
            provenance="manual 5.7.11 detailed completion 28")
        for profile in "ABCD":
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write(control, 409, 2)
                memory.write(Address("R", 706), tool_type, 4, signed=True)
                memory.write(Address("R", 710), count_type, 2, signed=True)
                pending, completed = {}, {}
                self.assertFalse(execute_windr28(memory, control, fixture, profile, True, 0,
                                                 29, pending, completed))
                self.assertTrue(execute_windr28(memory, control, fixture, profile, True, 1,
                                                29, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 3)
                self.assertEqual(memory.read(Address("R", 712), 2), 28)

    def test_windr409_invalid_tool_type_detail_one_across_profiles(self):
        tool_type, count_type = 0, 0
        request = struct.pack("<ih", tool_type, count_type)
        response = CncResponse(51, 409, request, b"", 3, 1,
            "manual 5.7.11 invalid tool type", effective_cycle=1,
            detailed_completion=1)
        fixture = CncFixtureSet(2410, ("window", "tool-life-management"), (response,),
            provenance="manual 5.7.11 detailed completion 1")
        for profile in "ABCD":
            with self.subTest(profile=profile):
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write(control, 409, 2)
                memory.write(Address("R", 706), tool_type, 4, signed=True)
                memory.write(Address("R", 710), count_type, 2, signed=True)
                pending, completed = {}, {}
                self.assertFalse(execute_windr28(memory, control, fixture, profile, True, 0,
                                                 29, pending, completed))
                self.assertTrue(execute_windr28(memory, control, fixture, profile, True, 1,
                                                29, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 3)
                self.assertEqual(memory.read(Address("R", 712), 2), 1)

    def test_windr442_reads_edge_tool_life_and_detailed_not_multi_edge(self):
        tool_type, count_type, edge = 12345, 1, 4
        request = struct.pack("<ihiI", tool_type, count_type, edge, 0)
        data = struct.pack("<iI", edge, 0) + struct.pack(
            "<IIIIIHBB", tool_type, 1000, 800, 2000, 500, 3, 1, 2)
        fixture = CncFixtureSet(2442, ("window", "multi-edge-tools"),
            (CncResponse(51, 442, request, data, 0, 2,
                         "manual 5.7.28 edge total tool-life data", 2),),
            provenance="manual 5.7.28 fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 442, 2)
        memory.write(Address("R", 706), tool_type, 4, signed=True)
        memory.write(Address("R", 710), count_type, 2, signed=True)
        memory.write(Address("R", 714), edge, 4, signed=True)
        pending, completed = {}, {}
        self.assertFalse(execute_windr28(memory, control, fixture, "B", True, 0,
                                         42, pending, completed))
        self.assertTrue(execute_windr28(memory, control, fixture, "B", True, 2,
                                        42, pending, completed))
        self.assertEqual(memory.read(Address("R", 704), 2), 24)
        self.assertEqual(memory.read(Address("R", 712), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 714, 32), data)

        unsupported = CncFixtureSet(2443, ("window", "multi-edge-tools"),
            (CncResponse(51, 442, request, b"", 5, 1,
                         "manual 5.7.28 selected tool is not multi-edge", 4,
                         detailed_completion=95),),
            provenance="manual 5.7.28 detailed completion fixture")
        pending.clear()
        completed.clear()
        self.assertFalse(execute_windr28(memory, control, unsupported, "B", True, 3,
                                         42, pending, completed))
        self.assertTrue(execute_windr28(memory, control, unsupported, "B", True, 4,
                                        42, pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 5)
        self.assertEqual(memory.read(Address("R", 712), 2), 95)

    def test_windw167_to_173_write_manual_tool_metadata(self):
        for code, length, value in ((167, 4, 12), (168, 4, 13), (169, 4, 14),
                                    (170, 4, 15), (171, 2, 1), (172, 2, 2),
                                    (173, 4, 123456)):
            with self.subTest(function_code=code):
                payload = struct.pack("<I" if length == 4 else "<H", value)
                request = struct.pack("<HHhh", code, length, 12, 3) + payload
                fixture = CncFixtureSet(1100 + code, ("window", "tool-life-management"),
                    (CncResponse(52, code, request, payload, 0, 1,
                                 f"manual tool metadata write {code}", 1),),
                    provenance=f"manual fixture for WINDW/{code}")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write(control, code, 2)
                memory.write(Address("R", 704), length, 2)
                memory.write(Address("R", 706), 12, 2, signed=True)
                memory.write(Address("R", 708), 3, 2, signed=True)
                memory.write_bytes(Address("R", 710), payload)
                pending, completed = {}, {}
                self.assertFalse(execute_windw(memory, control, fixture, "B", None, 17,
                                               True, 0, pending, completed))
                self.assertTrue(execute_windw(memory, control, fixture, "B", None, 17,
                                              True, 1, pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.snapshot_bytes("R", 710, length), payload)
                self.assertEqual(pending, {})

    def test_windr38_rejects_delayed_fixture_and_requires_tool_life_option(self):
        groups = struct.pack("<I", 7)
        request = struct.pack("<hh", 0, 845)
        fixture = CncFixtureSet(694, ("window", "tool-life-management"),
            (CncResponse(51, 38, request, groups, 0, 1,
                         "high-speed read cannot be delayed", 2),),
            provenance="manual 5.6.1 high-speed and option fixture")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 38, 2)
        memory.write(Address("R", 706), 0, 2)
        memory.write(Address("R", 708), 845, 2, signed=True)
        with self.assertRaisesRegex(ValueError, "high-speed"):
            execute_windr28(memory, control, fixture, "B", True, 0)
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        disabled = CncFixtureSet(695, ("window",), (), provenance="option absent")
        self.assertTrue(execute_windr28(memory, control, disabled, "B", True, 0))
        self.assertEqual(memory.read(Address("R", 702), 2), 6)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_windw150_enters_four_byte_tool_number_after_delayed_fixture(self):
        payload = struct.pack("<I", 87654321)
        request = struct.pack("<HHhh", 150, 4, 1, 0) + payload
        fixture = CncFixtureSet(690, ("window", "program-check-screen-input"),
            (CncResponse(52, 150, request, payload, 0, 2,
                         "manual 5.4.26 program check fixture", 2),),
            provenance="program-check tool number")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 150, 2)
        memory.write(Address("R", 702), 0xAAAA, 2)
        memory.write(Address("R", 704), 4, 2)
        memory.write(Address("R", 706), 1, 2, signed=True)
        memory.write(Address("R", 708), 0, 2, signed=True)
        memory.write_bytes(Address("R", 710), payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw150(memory, control, fixture, "B", 0, 0,
                                          pending, completed))
        self.assertTrue(execute_windw150(memory, control, fixture, "B", 0, 2,
                                         pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 710, 4), payload)
        self.assertEqual(pending, {})

    def test_windw150_requires_option_and_maps_invalid_number(self):
        payload = struct.pack("<I", 101)
        request = struct.pack("<HHhh", 150, 4, 9, 0) + payload
        fixture = CncFixtureSet(691, ("window",),
            (CncResponse(52, 150, request, b"", 3, 1,
                         "manual invalid data number", 1),),
            provenance="program-check option absent and invalid N")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 150, 2)
        memory.write(Address("R", 702), 0xAAAA, 2)
        memory.write(Address("R", 704), 4, 2)
        memory.write(Address("R", 706), 9, 2, signed=True)
        memory.write(Address("R", 708), 0, 2, signed=True)
        memory.write_bytes(Address("R", 710), payload)
        pending, completed = {}, {}
        with self.assertRaisesRegex(ValueError, "requires parameter"):
            execute_windw150(memory, control, fixture, "B", 0, 0, pending, completed)
        self.assertEqual(memory.read(Address("R", 702), 2), 0xAAAA)
        fixture = CncFixtureSet(692, ("window", "program-check-screen-input"),
            fixture.responses, provenance="program-check enabled, invalid number fixture")
        self.assertFalse(execute_windw150(memory, control, fixture, "B", 0, 0,
                                          pending, completed))
        self.assertTrue(execute_windw150(memory, control, fixture, "B", 0, 1,
                                         pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 3)
        self.assertTrue(memory.read_bit(Address("R", 9000, 0)))

    def test_windw139_writes_date_time_layouts_after_declared_low_speed_delay(self):
        cases = ((0, (2026, 11, 14)), (1, (23, 59, 58)),
                 (-1, (2026, 11, 14, 23, 59, 58)))
        for number, values in cases:
            with self.subTest(number=number):
                payload = struct.pack("<" + "h" * len(values), *values)
                request = struct.pack("<HHhh", 139, len(payload), number, 0) + payload
                fixture = CncFixtureSet(670 + number, ("window",),
                    (CncResponse(52, 139, request, payload, 0, 3,
                                 "manual 5.4.28 clock write fixture", 4),),
                    provenance="date/time echo payload")
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                memory.write(control, 139, 2)
                memory.write(Address("R", 704), len(payload), 2)
                memory.write(Address("R", 706), number, 2, signed=True)
                memory.write(Address("R", 708), 0, 2, signed=True)
                memory.write_bytes(Address("R", 710), payload)
                pending, completed = {}, {}
                self.assertFalse(execute_windw139(memory, control, fixture, "B", 0, 1,
                                                  pending, completed))
                self.assertTrue(execute_windw139(memory, control, fixture, "B", 0, 4,
                                                 pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.snapshot_bytes("R", 710, len(payload)), payload)
                self.assertEqual(pending, {})

    def test_windw139_invalid_clock_fields_return_documented_completion_five(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                payload = struct.pack("<hhh", 2026, 13, 1)
                request = struct.pack("<HHhh", 139, 6, 0, 0) + payload
                fixture = CncFixtureSet(680 + ord(profile), ("window",),
                    (CncResponse(52, 139, request, b"", 5, 2,
                                 "manual 5.4.28 invalid clock field", 3),),
                    provenance="invalid month test")
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write(control, 139, 2)
                memory.write(Address("R", 704), 6, 2)
                memory.write(Address("R", 706), 0, 2, signed=True)
                memory.write(Address("R", 708), 0, 2, signed=True)
                memory.write_bytes(Address("R", 710), payload)
                pending, completed = {}, {}
                self.assertFalse(execute_windw139(memory, control, fixture, profile, 0, 1,
                                                  pending, completed))
                self.assertTrue(execute_windw139(memory, control, fixture, profile, 0, 3,
                                                 pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 5)
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertTrue(memory.read_bit(flag))

    def test_windr59_reads_six_byte_p_code_value_through_runtime_dispatch(self):
        request = struct.pack("<ih", 12500, 3)
        payload = bytes.fromhex("785634120300")
        fixture = CncFixtureSet(660, ("window", "p-code-macro-executor"),
            (CncResponse(51, 59, request, payload, 0, 0, "manual 5.4.22 fixture"),),
            provenance="P-code value and decimal-place bytes")
        session, memory = make_session(fixture)
        control = Address("R", 700)
        memory.write(control, 59, 2)
        memory.write(Address("R", 704), 0, 2)
        memory.write(Address("R", 706), 12500, 4, signed=True)
        memory.write(Address("R", 710), 3, 2, signed=True)
        session.run(1)
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 6)
        self.assertEqual(memory.snapshot_bytes("R", 712, 6), payload)

    def test_windr59_returns_documented_invalid_number_without_fabricating_data(self):
        fixture = CncFixtureSet(662, ("window",), (), provenance="invalid P-code result")
        session, memory = make_session(fixture)
        memory.write(Address("R", 700), 59, 2)
        memory.write(Address("R", 704), 0, 2)
        memory.write(Address("R", 706), 9999, 4, signed=True)
        memory.write(Address("R", 710), 0, 2, signed=True)
        session.run(1)
        self.assertEqual(memory.read(Address("R", 702), 2), 3)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_windw60_waits_for_fixture_then_commits_macro_write(self):
        payload = bytes.fromhex("785634120300")
        request = struct.pack("<HHih", 60, 6, 12500, 0) + payload
        fixture = CncFixtureSet(661, ("window", "p-code-macro-executor"),
            (CncResponse(52, 60, request, payload, 0, 2, "manual 5.4.23 fixture", 3),),
            provenance="P-code write value")
        memory = MemoryStore(memory_profile("B").areas)
        control = Address("R", 700)
        memory.write(control, 60, 2)
        memory.write(Address("R", 704), 6, 2)
        memory.write(Address("R", 706), 12500, 4, signed=True)
        memory.write(Address("R", 710), 0, 2, signed=True)
        memory.write_bytes(Address("R", 712), payload)
        pending, completed = {}, {}
        self.assertFalse(execute_windw60(memory, control, fixture, "B", 0, 1,
                                         pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertTrue(execute_windw60(memory, control, fixture, "B", 0, 3,
                                        pending, completed))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 712, 6), payload)
        self.assertEqual(pending, {})

    def test_windw60_missing_executor_option_reports_completion_six(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                payload = bytes.fromhex("010000000000")
                request = struct.pack("<HHih", 60, 6, 12500, 0) + payload
                fixture = CncFixtureSet(663 + ord(profile), ("window",),
                    (CncResponse(52, 60, request, b"", 6, 2,
                                 "manual 5.4.23 missing P-code executor", 3),),
                    provenance="P-code executor intentionally absent")
                memory = MemoryStore(memory_profile(profile).areas)
                control = Address("R", 700)
                memory.write(control, 60, 2)
                memory.write(Address("R", 704), 6, 2)
                memory.write(Address("R", 706), 12500, 4, signed=True)
                memory.write(Address("R", 710), 0, 2, signed=True)
                memory.write_bytes(Address("R", 712), payload)
                pending, completed = {}, {}
                self.assertFalse(execute_windw60(memory, control, fixture, profile, 0, 1,
                                                 pending, completed))
                self.assertTrue(execute_windw60(memory, control, fixture, profile, 0, 3,
                                                pending, completed))
                self.assertEqual(memory.read(Address("R", 702), 2), 6)
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertTrue(memory.read_bit(flag))

    def test_function_32_reads_individual_and_collective_modal_groups(self):
        for number, block, payload in ((5, 0, bytes.fromhex("0012")),
                                       (-1, 1, bytes.fromhex("000100020003"))):
            with self.subTest(number=number, block=block):
                request = struct.pack("<hh", number, block)
                response = CncResponse(51, 32, request, payload, 0, 0,
                                       "FANUC B-64513EN/01 section 5.4.19 modal fixture")
                fixture = CncFixtureSet(645, ("window",), (response,),
                                        provenance="modal group bytes for selected CNC series")
                session, memory = make_session(fixture, number=number, attribute=block)
                memory.write(Address("R", 700), 32, 2)
                session.run(1)
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.read(Address("R", 704), 2), len(payload))
                self.assertEqual(memory.snapshot_bytes("R", 710, len(payload)), payload)

    def test_function_32_returns_documented_invalid_number_and_block_completions(self):
        fixture = CncFixtureSet(646, ("window",), (), provenance="manual error mapping")
        for number, block, completion in ((34, 0, 3), (5, 2, 4)):
            with self.subTest(number=number, block=block):
                session, memory = make_session(fixture, number=number, attribute=block)
                memory.write(Address("R", 700), 32, 2)
                session.run(1)
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_156_reads_all_spindle_diagnosis_words_at_high_speed(self):
        request = struct.pack("<hh", 445, -1)
        payload = bytes.fromhex("0000000100000fff")
        response = CncResponse(51, 156, request, payload, 0, 0,
                               "FANUC B-64513EN/01 section 5.4.21 diagnosis 445",
                               effective_cycle=0)
        fixture = CncFixtureSet(643, ("window",), (response,), axis_coordinates=(0, 0),
                                provenance="two configured spindle channels")
        session, memory = make_session(fixture, number=445, attribute=-1)
        memory.write(Address("R", 700), 156, 2)
        session.run(1)
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 8)
        self.assertEqual(memory.snapshot_bytes("R", 710, 8), payload)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_function_156_returns_manual_invalid_number_and_axis_results(self):
        fixture = CncFixtureSet(644, ("window",), (), axis_coordinates=(0, 0),
                                provenance="two configured spindle channels")
        for number, axis, completion in ((444, 0, 3), (445, 3, 4)):
            with self.subTest(number=number, axis=axis):
                session, memory = make_session(fixture, number=number, attribute=axis)
                memory.write(Address("R", 700), 156, 2)
                session.run(1)
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_33_reads_exact_diagnosis_bytes_for_all_axes_after_delay(self):
        request = struct.pack("<hh", 700, -1)
        payload = struct.pack("<hhh", -123, 456, -789)
        response = CncResponse(51, 33, request, payload, 0, 1,
                               "FANUC B-64513EN/01 section 5.4.20 manual-derived payload",
                               effective_cycle=1)
        fixture = CncFixtureSet(640, ("window",), (response,), axis_coordinates=(0, 0, 0),
                                diagnosis_widths=((700, 2),),
                                provenance="diagnosis 700 is a three-axis word value")
        session, memory = make_session(fixture, number=700, attribute=-1)
        memory.write(Address("R", 700), 33, 2)
        original = memory.snapshot_bytes("R", 700, 16)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        self.assertEqual(memory.snapshot_bytes("R", 700, 16), original)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertFalse(session.cnc_pending)
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), len(payload))
        self.assertEqual(memory.snapshot_bytes("R", 710, len(payload)), payload)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_function_33_preserves_manual_invalid_diagnosis_completion(self):
        request = struct.pack("<hh", 9000, 0)
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                response = CncResponse(51, 33, request, b"", 3, 1,
                    "FANUC B-64513EN/01 section 5.4.20 invalid diagnosis number",
                    effective_cycle=1)
                fixture = CncFixtureSet(641 + ord(profile), ("window",), (response,),
                    diagnosis_widths=((700, 2),), provenance="only diagnosis 700 is configured")
                result = compile_source("SUB 1\nRD X0.0\nSUB 51\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile(profile).areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
                memory.write_bytes(Address("R", 700), struct.pack("<HHHhh", 33, 0, 0, 9000, 0))
                session.set_input(Address("X", 0, 0), True)
                session.run(1)
                session.run(1)
                self.assertEqual(memory.read(Address("R", 702), 2), 3)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_33_rejects_wrong_axis_width_without_partial_commit(self):
        request = struct.pack("<hh", 700, -1)
        response = CncResponse(51, 33, request, b"\x01\x02", 0, 1,
                               "FANUC B-64513EN/01 section 5.4.20 malformed width",
                               effective_cycle=1)
        fixture = CncFixtureSet(642, ("window",), (response,), axis_coordinates=(0, 0),
                                diagnosis_widths=((700, 2),), provenance="two-axis word data")
        session, memory = make_session(fixture, number=700, attribute=-1)
        memory.write(Address("R", 700), 33, 2)
        session.run(1)
        before = memory.snapshot_bytes("R", 700, 12)
        with self.assertRaisesRegex(ValueError, "response width"):
            session.run(1)
        self.assertEqual(memory.snapshot_bytes("R", 700, 12), before)

    def test_compile_reports_fixture_option_failure_at_instruction_source(self):
        missing = CncFixtureSet(1, (), (), provenance="fixture for validator test")
        result = compile_source(SOURCE, cnc_fixtures=missing)
        diagnostic = next(item for item in result.diagnostics if item.code == "CNC_FIXTURE_OPTION_MISSING")
        self.assertEqual(diagnostic.manual_section, "4.11.3")
        self.assertEqual(diagnostic.manual_page, 499)
        self.assertEqual(diagnostic.span.line, 3)

    def test_windr_321_reads_real_parameter_decimal_value_pairs_for_all_axes(self):
        decimals = struct.pack("<hh", 2, 3)
        request = struct.pack("<Hih", 321, 100000, -1) + decimals
        payload = struct.pack("<hi", 2, -1234) + struct.pack("<hi", 3, 5678)
        response = CncResponse(51, 321, request, payload, 0, 0,
                               "FANUC B-64513EN/01 §5.4.8 real parameter fixture")
        fixture = CncFixtureSet(560, ("window",), (response,), axis_coordinates=(0, 0),
                                provenance="two controlled axes")
        session, memory = make_session(fixture, number=0, attribute=-1)
        memory.write(Address("R", 700), 321, 2)
        memory.write(Address("R", 706), 100000, 4, signed=True)
        memory.write(Address("R", 710), -1, 2, signed=True)
        memory.write_bytes(Address("R", 712), decimals)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), len(payload))
        self.assertEqual(memory.snapshot_bytes("R", 712, len(payload)), payload)
        self.assertEqual(session.cnc_results[-1], ("WINDR/321", "R700", 0, payload))

    def test_windw_323_writes_all_axes_real_parameter_pairs_after_delay(self):
        payload = struct.pack("<hi", 2, -1234) + struct.pack("<hi", 3, 5678)
        request = struct.pack("<HHih", 323, len(payload), 100000, -1) + payload
        response = CncResponse(52, 323, request, payload, 0, 1,
                               "FANUC B-64513EN/01 §5.4.9 real parameter write", effective_cycle=1)
        fixture = CncFixtureSet(550, ("window",), (response,), axis_coordinates=(0, 0),
                                provenance="two controlled axes")
        result = compile_source("SUB 1\nRD X0.0\nSUB 52\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile("B").areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name="B", cnc_fixtures=fixture)
        memory.write(Address("R", 700), 323, 2)
        memory.write(Address("R", 704), len(payload), 2)
        memory.write(Address("R", 706), 100000, 4, signed=True)
        memory.write(Address("R", 710), -1, 2, signed=True)
        memory.write_bytes(Address("R", 712), payload)
        session.set_input(Address("X", 0, 0), True)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertFalse(session.cnc_pending)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 712, len(payload)), payload)
        self.assertEqual(session.cnc_results[-1], ("WINDW/323", "R700", 0, payload))
        self.assertFalse(memory.read_bit(Address("R", 9000, 0)))

    def test_function_17_and_154_read_typed_parameter_for_all_axes(self):
        request = struct.pack("<hh", 500, -1)
        data = struct.pack("<hh", -250, 1000)
        for code in (17, 154):
            with self.subTest(function_code=code):
                response = CncResponse(51, code, request, data, 0, 0,
                                       "FANUC B-64513EN/01 §5.4.6 parameter fixture")
                fixture = CncFixtureSet(540 + code, ("window",), (response,), axis_coordinates=(0, 0),
                                        provenance="parameter 500 is a two-byte axis parameter",
                                        parameter_widths=((500, 2),))
                session, memory = make_session(fixture, number=500, attribute=-1)
                memory.write(Address("R", 700), code, 2)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.read(Address("R", 704), 2), 4)
                self.assertEqual(memory.snapshot_bytes("R", 710, 4), data)

    def test_function_154_rejects_axis_outside_fixture_count(self):
        fixture = CncFixtureSet(541, ("window",), (), axis_coordinates=(0,),
                                provenance="one controlled axis")
        session, memory = make_session(fixture, number=500, attribute=2)
        memory.write(Address("R", 700), 154, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 4)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_17_rejects_macro_executor_parameters_reserved_by_manual(self):
        fixture = CncFixtureSet(542, ("window",), (), provenance="explicit window fixture")
        session, memory = make_session(fixture, number=9000, attribute=0)
        memory.write(Address("R", 700), 17, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 3)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_functions_17_154_invalid_parameter_and_axis_completions_across_profiles(self):
        for profile in ("A", "B", "C", "D"):
            for code in (17, 154):
                fixture = CncFixtureSet(17000 + code + ord(profile), ("window",), (),
                    axis_coordinates=(0, 0, 0),
                    provenance="FANUC B-64513EN/01 §5.4.6 parameter read errors")
                for number, axis, completion in ((9000, 0, 3), (100, 4, 4)):
                    with self.subTest(profile=profile, code=code, number=number, axis=axis):
                        memory = MemoryStore(memory_profile(profile).areas)
                        control = Address("R", 700)
                        memory.write_bytes(control, struct.pack("<HHHhh", code, 0, 0,
                                                                 number, axis))
                        memory.write_bytes(Address("R", 710), b"\xA5" * 8)
                        self.assertTrue(execute_windr28(memory, control, fixture, profile,
                                                        True, 0))
                        self.assertEqual(memory.read(Address("R", 702), 2), completion)
                        self.assertEqual(memory.read(Address("R", 704), 2), 0)
                        self.assertEqual(memory.snapshot_bytes("R", 710, 8), b"\xA5" * 8)

    def test_functions_19_155_invalid_setting_and_axis_completions_across_profiles(self):
        for profile in ("A", "B", "C", "D"):
            for code in (19, 155):
                fixture = CncFixtureSet(19000 + code + ord(profile), ("window",), (),
                    axis_coordinates=(0, 0, 0),
                    provenance="FANUC B-64513EN/01 §§5.4.10-11 setting read errors")
                for number, axis, completion in ((-1, 0, 3), (501, 4, 4)):
                    with self.subTest(profile=profile, code=code, number=number, axis=axis):
                        memory = MemoryStore(memory_profile(profile).areas)
                        control = Address("R", 700)
                        memory.write_bytes(control, struct.pack("<HHHhh", code, 0, 0,
                                                                 number, axis))
                        memory.write_bytes(Address("R", 710), b"\x5A" * 8)
                        self.assertTrue(execute_windr28(memory, control, fixture, profile,
                                                        True, 0))
                        self.assertEqual(memory.read(Address("R", 702), 2), completion)
                        self.assertEqual(memory.read(Address("R", 704), 2), 0)
                        self.assertEqual(memory.snapshot_bytes("R", 710, 8), b"\x5A" * 8)

    @staticmethod
    def tool_offset_write_session(fixture, *, number=3, offset_type=1, value=-1200,
                                  data_length=4, profile="B", control_byte=700):
        source = "SUB 1\nRD X0.0\nSUB 52\nR700\nWRT Y0.0\nSUB 2\nSUB 64"
        result = compile_source(source.replace("R700", f"R{control_byte}"))
        if not result.valid:
            raise AssertionError(result.diagnostics)
        memory = MemoryStore(memory_profile(profile).areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
        payload = struct.pack("<i", value)[:data_length]
        memory.write(Address("R", control_byte), 14, 2)
        memory.write(Address("R", control_byte + 4), data_length, 2)
        memory.write(Address("R", control_byte + 6), number, 2, signed=True)
        memory.write(Address("R", control_byte + 8), offset_type, 2, signed=True)
        memory.write_bytes(Address("R", control_byte + 10), payload)
        session.set_input(Address("X", 0, 0), True)
        return session, memory, payload

    def test_windw14_exact_last_fit_control_and_data_block(self):
        payload = struct.pack("<i", -1200)
        request = struct.pack("<HHhh", 14, 4, 3, 1) + payload
        response = CncResponse(52, 14, request, payload, 0, 1,
            "FANUC B-64513EN/01 §5.4.3 maximum R-area control/data extent", effective_cycle=1)
        fixture = CncFixtureSet(539, ("window",), (response,),
            provenance="manual 5.4.3; R9499 is the final byte of profile B",
            tool_offset_count=20, tool_offset_system="machining-center")
        session, memory, _ = self.tool_offset_write_session(fixture, control_byte=9486)
        session.run(1)
        session.run(1)
        self.assertEqual(memory.snapshot_bytes("R", 9486, 14),
                         struct.pack("<HHHhh", 14, 0, 4, 3, 1) + payload)

    def test_windw14_rejects_one_byte_past_last_fit_data_block_atomically(self):
        fixture = CncFixtureSet(540, ("window",), (), provenance="manual 5.4.3 buffer extent",
                                tool_offset_count=20, tool_offset_system="machining-center")
        source = "SUB 1\nRD X0.0\nSUB 52\nR9490\nWRT Y0.0\nSUB 2\nSUB 64"
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile("B").areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name="B", cnc_fixtures=fixture)
        memory.write_bytes(Address("R", 9490), struct.pack("<HHHhh", 14, 0, 4, 3, 1))
        before = memory.snapshot_bytes("R", 9490, 10)
        session.set_input(Address("X", 0, 0), True)
        with self.assertRaisesRegex(ValueError, "R9490"):
            session.run(1)
        self.assertEqual(memory.snapshot_bytes("R", 9490, 10), before)

    def test_windw_14_writes_tool_offset_after_fixture_delay(self):
        payload = struct.pack("<i", -1200)
        request = struct.pack("<HHhh", 14, 4, 3, 1) + payload
        response = CncResponse(52, 14, request, payload, 0, 1,
                               "FANUC B-64513EN/01 §5.4.3 tool-offset write", effective_cycle=1)
        fixture = CncFixtureSet(530, ("window",), (response,), provenance="20-offset machining center",
                                tool_offset_count=20, tool_offset_system="machining-center")
        session, memory, _ = self.tool_offset_write_session(fixture)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertFalse(session.cnc_pending)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 710, 4), payload)
        self.assertFalse(memory.read_bit(Address("R", 9000, 0)))

    def test_windw_14_returns_invalid_offset_number_completion(self):
        request = struct.pack("<HHhh", 14, 4, 21, 1) + struct.pack("<i", 0)
        response = CncResponse(52, 14, request, b"", 3, 1,
                               "FANUC B-64513EN/01 §5.4.3 invalid offset-number", effective_cycle=1)
        fixture = CncFixtureSet(531, ("window",), (response,), provenance="20-offset machining center",
                                tool_offset_count=20, tool_offset_system="machining-center")
        session, memory, _ = self.tool_offset_write_session(fixture, number=21, value=0)
        session.run(1)
        session.run(1)
        self.assertEqual(memory.read(Address("R", 702), 2), 3)
        self.assertTrue(memory.read_bit(Address("R", 9000, 0)))

    def test_windw_14_returns_invalid_data_length_atomically(self):
        payload = struct.pack("<h", -1200)
        request = struct.pack("<HHhh", 14, 2, 3, 1) + payload
        response = CncResponse(52, 14, request, b"", 2, 1,
                               "FANUC B-64513EN/01 §5.4.3 invalid data byte length",
                               effective_cycle=1)
        fixture = CncFixtureSet(532, ("window",), (response,), provenance="20-offset machining center",
                                tool_offset_count=20, tool_offset_system="machining-center")
        session, memory, _ = self.tool_offset_write_session(fixture, data_length=2)
        before = memory.snapshot_bytes("R", 700, 12)
        session.run(1)
        session.run(1)
        self.assertEqual(memory.read(Address("R", 702), 2), 2)
        self.assertEqual(memory.snapshot_bytes("R", 710, 2), payload)
        self.assertEqual(memory.snapshot_bytes("R", 700, 2) +
                         memory.snapshot_bytes("R", 704, 8),
                         before[:2] + before[4:])
        self.assertTrue(memory.read_bit(Address("R", 9000, 0)))
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_windw_14_returns_invalid_offset_type_atomically(self):
        payload = struct.pack("<i", -1200)
        request = struct.pack("<HHhh", 14, 4, 3, 15) + payload
        response = CncResponse(52, 14, request, b"", 4, 1,
                               "FANUC B-64513EN/01 §5.4.3 invalid offset type",
                               effective_cycle=1)
        fixture = CncFixtureSet(533, ("window",), (response,), provenance="20-offset machining center",
                                tool_offset_count=20, tool_offset_system="machining-center")
        session, memory, _ = self.tool_offset_write_session(fixture, offset_type=15)
        before = memory.snapshot_bytes("R", 700, 14)
        session.run(1)
        session.run(1)
        self.assertEqual(memory.read(Address("R", 702), 2), 4)
        self.assertEqual(memory.snapshot_bytes("R", 710, 4), payload)
        self.assertEqual(memory.snapshot_bytes("R", 700, 2) +
                         memory.snapshot_bytes("R", 704, 10),
                         before[:2] + before[4:])
        self.assertTrue(memory.read_bit(Address("R", 9000, 0)))
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_windw_14_invalid_type_completion_is_consistent_across_profiles(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                payload = struct.pack("<i", -1200)
                request = struct.pack("<HHhh", 14, 4, 3, 15) + payload
                response = CncResponse(52, 14, request, b"", 4, 1,
                    "FANUC B-64513EN/01 §5.4.3 invalid offset type", effective_cycle=1)
                fixture = CncFixtureSet(534 + ord(profile), ("window",), (response,),
                    provenance="20-offset machining center", tool_offset_count=20,
                    tool_offset_system="machining-center")
                session, memory, _ = self.tool_offset_write_session(
                    fixture, offset_type=15, profile=profile)
                session.run(1)
                session.run(1)
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertEqual(memory.read(Address("R", 702), 2), 4)
                self.assertEqual(memory.snapshot_bytes("R", 710, 4), payload)
                self.assertTrue(memory.read_bit(flag))
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_function_13_reads_signed_tool_offset_with_explicit_cnc_system(self):
        request = struct.pack("<hh", 3, 1)
        data = struct.pack("<i", -12500)
        response = CncResponse(51, 13, request, data, 0, 0,
                               "FANUC B-64513EN/01 §5.4.2 tool-offset fixture")
        fixture = CncFixtureSet(520, ("window",), (response,),
                                provenance="machining center with 20 offsets",
                                tool_offset_count=20, tool_offset_system="machining-center")
        session, memory = make_session(fixture, number=3, attribute=1)
        memory.write(Address("R", 700), 13, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), -12500)

    def test_function_13_returns_manual_invalid_offset_number_completion(self):
        fixture = CncFixtureSet(521, ("window",), (),
                                provenance="machining center with 20 offsets",
                                tool_offset_count=20, tool_offset_system="machining-center")
        session, memory = make_session(fixture, number=21, attribute=1)
        memory.write(Address("R", 700), 13, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 3)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_windw_22_writes_custom_macro_mantissa_after_low_speed_response(self):
        payload = struct.pack("<ih", 1234, 2)
        request = struct.pack("<HHhh", 22, 6, 500, 0) + payload
        response = CncResponse(52, 22, request, payload, 0, 1,
                               "FANUC B-64513EN/01 §5.4.13 macro write", effective_cycle=1)
        fixture = CncFixtureSet(510, ("window", "custom-macro-variables"), (response,))
        result = compile_source("SUB 1\nRD X0.0\nSUB 52\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile("B").areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name="B", cnc_fixtures=fixture)
        memory.write(Address("R", 700), 22, 2)
        memory.write(Address("R", 704), 6, 2)
        memory.write(Address("R", 706), 500, 2, signed=True)
        memory.write(Address("R", 708), 0, 2, signed=True)
        memory.write_bytes(Address("R", 710), payload)
        self.assertEqual(memory.snapshot_bytes("R", 700, 16),
                         struct.pack("<HHHhh", 22, 0, 6, 500, 0) + payload)
        session.set_input(Address("X", 0, 0), True)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertFalse(session.cnc_pending)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 710, 6), payload)
        self.assertFalse(memory.read_bit(Address("R", 9000, 0)))

    def test_function_21_preserves_null_custom_macro_value(self):
        data = struct.pack("<ih", 0, -1)
        response = CncResponse(51, 21, struct.pack("<hh", 500, 0), data, 0, 0,
                               "FANUC B-64513EN/01 §5.4.12 null macro fixture")
        session, memory = make_session(CncFixtureSet(502, ("window", "custom-macro-variables"), (response,)),
                                       number=500, attribute=0)
        memory.write(Address("R", 700), 21, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 704), 2), 6)
        self.assertEqual(memory.snapshot_bytes("R", 710, 6), data)

    def test_function_21_returns_documented_missing_option_and_invalid_number(self):
        for revision, options, number, completion in (
                (503, ("window",), 500, 1),
                (504, ("window", "custom-macro-variables"), 400, 3)):
            with self.subTest(number=number, completion=completion):
                fixture = CncFixtureSet(revision, options, ())
                session, memory = make_session(fixture, number=number, attribute=0)
                memory.write(Address("R", 700), 21, 2)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), completion)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_functions_23_24_25_76_90_and_151_return_manual_layouts(self):
        cases = (
            (21, 500, struct.pack("<ih", 1234, 3)),
            (23, 0, struct.pack("<I", 0x12345678)),
            (24, 0, struct.pack("<HH", 1234, 1000)),
            (25, 0, struct.pack("<I", 54321)),
            (76, 0, struct.pack("<7H", 1, 3, 1, 0, 0, 2, 0)),
            (90, 0, struct.pack("<II", 12345678, 10000000)),
            (151, -1, struct.pack("<6H", 2026, 11, 14, 12, 34, 56)),
        )
        for code, number, data in cases:
            with self.subTest(function_code=code):
                request = struct.pack("<hh", number, 0)
                response = CncResponse(51, code, request, data, 0, 0,
                                       f"FANUC B-64513EN/01 §5.4 function {code}")
                options = ("window", "custom-macro-variables") if code == 21 else ("window",)
                fixture = CncFixtureSet(200 + code, options, (response,))
                session, memory = make_session(fixture, number=number)
                memory.write(Address("R", 700), code, 2)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.read(Address("R", 704), 2), len(data))
                self.assertEqual(memory.snapshot_bytes("R", 710, len(data)), data)

    def test_function_151_invalid_number_returns_documented_completion(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                fixture = CncFixtureSet(500 + ord(profile), ("window",), (),
                    provenance="manual 5.4.32 invalid clock data number")
                result = compile_source("SUB 1\nRD X0.0\nSUB 51\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile(profile).areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
                memory.write_bytes(Address("R", 700), struct.pack("<HHHhh", 151, 0, 0, 2, 0))
                session.set_input(Address("X", 0, 0), True)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 3)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_status_function_rejects_wrong_fixture_width_without_partial_write(self):
        request = struct.pack("<hh", 0, 0)
        response = CncResponse(51, 76, request, bytes(12), 0, 0,
                               "wrong CNC status fixture width")
        session, memory = make_session(CncFixtureSet(501, ("window",), (response,)))
        memory.write(Address("R", 700), 76, 2)
        before = memory.snapshot_bytes("R", 700, 24)
        with self.assertRaisesRegex(ValueError, "14 data bytes"):
            session.run()
        self.assertEqual(memory.snapshot_bytes("R", 700, 24), before)

    @staticmethod
    def torque_request(axis=1, value=50):
        return struct.pack("<HHHhH", 152, 2, 0, axis, value)

    @staticmethod
    def torque_session(fixture, *, option="1", value=50, profile="B"):
        context = ProfileMetadata(f"0i-F PMC(MEM-{profile})", "binary", {"6286": option}, "manual fixture")
        result = compile_source("SUB 1\nRD X0.0\nSUB 52\nR700\nWRT Y0.0\nSUB 2\nSUB 64",
                                profile_context=context)
        if not result.valid:
            raise AssertionError(result.diagnostics)
        memory = MemoryStore(memory_profile(profile).areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
        memory.write(Address("R", 700), 152, 2)
        memory.write(Address("R", 702), 0, 2)
        memory.write(Address("R", 704), 2, 2)
        memory.write(Address("R", 706), 0, 2)
        memory.write(Address("R", 708), 1, 2, signed=True)
        memory.write(Address("R", 710), value, 2)
        session.set_input(Address("X", 0, 0), True)
        return session, memory

    @staticmethod
    def preset_coordinate_session(fixture, *, axis=1, values=(-100,), profile="B"):
        result = compile_source("SUB 1\nRD X0.0\nSUB 52\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
        if not result.valid:
            raise AssertionError(result.diagnostics)
        memory = MemoryStore(memory_profile(profile).areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
        payload = b"".join(struct.pack("<i", value) for value in values)
        memory.write(Address("R", 700), 249, 2)
        memory.write(Address("R", 704), len(payload), 2)
        memory.write(Address("R", 706), 0, 2)
        memory.write(Address("R", 708), axis, 2, signed=True)
        memory.write_bytes(Address("R", 710), payload)
        session.set_input(Address("X", 0, 0), True)
        return session, memory

    @staticmethod
    def compensation_write_session(fixture, *, point=5, axis=-1, values=(-128, 0, 127), profile="B"):
        result = compile_source("SUB 1\nRD X0.0\nSUB 52\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
        if not result.valid:
            raise AssertionError(result.diagnostics)
        memory = MemoryStore(memory_profile(profile).areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
        payload = b"".join(struct.pack("<h", value) for value in values)
        memory.write(Address("R", 700), 414, 2)
        memory.write(Address("R", 704), len(payload), 2)
        memory.write(Address("R", 706), point, 2, signed=True)
        memory.write(Address("R", 708), axis, 2, signed=True)
        memory.write_bytes(Address("R", 710), payload)
        session.set_input(Address("X", 0, 0), True)
        return session, memory

    def test_transcribed_function_26_schema_is_manual_linked_and_explicit(self):
        data = json.loads((Path(__file__).parents[2] /
                           "src/fls/resources/help/cnc_function_codes.json").read_text(encoding="utf-8"))
        item = next(value for value in data["function_codes"] if value["function_code"] == 26)
        self.assertEqual(item["schema_status"], "schema-complete")
        self.assertEqual(item["manual_section"], "5.5.1")
        self.assertEqual(item["header_data_layout"]["output"]["value_bytes"], 4)
        self.assertFalse(item["header_data_layout"]["output"]["signed"])
        self.assertEqual(item["completion_mapping"], [{"code": 0, "meaning": "actual velocity read normally"}])
        self.assertIn("not stated", item["byte_order"])

    def test_function_26_writes_four_byte_unsigned_composite_velocity(self):
        response = CncResponse(51, 26, b"\0\0", (123456).to_bytes(4, "little"),
                               0, 0, "manual 5.5.1 fixture")
        session, memory = make_session(CncFixtureSet(1, ("window",), (response,)))
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 710), 4), 123456)
        self.assertEqual(memory.read(Address("R", 714), 1), 4)

    def test_function_0_reads_exact_fourteen_byte_cnc_identity_record(self):
        identity = b"30M G001000103"
        self.assertEqual(len(identity), 14)
        response = CncResponse(51, 0, struct.pack("<hh", 0, 0), identity, 0, 0,
                               "manual 5.4.1 CNC identity fixture")
        fixture = CncFixtureSet(44, ("window",), (response,), provenance="CNC identity fixture")
        session, memory = make_session(fixture)
        memory.write(Address("R", 700), 0, 2)
        memory.write(Address("R", 706), 0, 2)
        memory.write(Address("R", 708), 0, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 704), 2), 14)
        self.assertEqual(memory.snapshot_bytes("R", 710, 14), identity)

    def test_windr0_exact_last_fit_response_block_and_one_byte_overrun(self):
        identity = b"30M G001000103"
        request = struct.pack("<hh", 0, 0)
        response = CncResponse(51, 0, request, identity, 0, 0,
            "FANUC B-64513EN/01 §5.4.1 identity at final R-area byte")
        fixture = CncFixtureSet(541, ("window",), (response,), provenance="manual 5.4.1")

        def make_at(control_byte):
            source = SOURCE.replace("R700", f"R{control_byte}")
            result = compile_source(source)
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile("B").areas)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory, profile_name="B", cnc_fixtures=fixture)
            memory.write(Address("R", control_byte), 0, 2)
            memory.write(Address("R", control_byte + 6), 0, 2)
            memory.write(Address("R", control_byte + 8), 0, 2)
            session.set_input(Address("X", 0, 0), True)
            return session, memory

        session, memory = make_at(9476)
        session.run()
        self.assertEqual(memory.snapshot_bytes("R", 9486, 14), identity)

        session, memory = make_at(9477)
        before = memory.snapshot_bytes("R", 9477, 23)
        with self.assertRaisesRegex(ValueError, "R9477"):
            session.run()
        self.assertEqual(memory.snapshot_bytes("R", 9477, 23), before)

    def test_function_26_requires_zero_attribute_and_does_not_commit_on_error(self):
        response = CncResponse(51, 26, b"\0\0", bytes((1, 0, 0, 0)), 0, 0, "manual 5.5.1 fixture")
        session, memory = make_session(CncFixtureSet(2, ("window",), (response,)), attribute=1)
        before = memory.snapshot_bytes("R", 700, 14)
        with self.assertRaisesRegex(ValueError, "data attribute"):
            session.run()
        self.assertEqual(memory.snapshot_bytes("R", 700, 14), before)

    def test_function_26_rejects_delayed_or_wrong_width_fixture(self):
        delayed = CncResponse(51, 26, b"\0\0", bytes(4), 0, 1, "delayed high-speed fixture",
                              effective_cycle=2)
        session, _ = make_session(CncFixtureSet(3, ("window",), (delayed,)))
        with self.assertRaisesRegex(ValueError, "high-speed"):
            session.run()

        short = CncResponse(51, 26, b"\0\0", bytes(2), 0, 0, "wrong-width fixture")
        session, _ = make_session(CncFixtureSet(4, ("window",), (short,)))
        with self.assertRaisesRegex(ValueError, "4-byte"):
            session.run()

    def test_act_zero_leaves_window_control_area_unchanged(self):
        response = CncResponse(51, 26, b"\0\0", bytes((9, 0, 0, 0)), 0, 0, "manual fixture")
        session, memory = make_session(CncFixtureSet(5, ("window",), (response,)))
        session.set_input(Address("X", 0, 0), False)
        before = memory.snapshot_bytes("R", 700, 42)
        session.run()
        self.assertEqual(memory.snapshot_bytes("R", 700, 42), before)

    def test_function_27_reads_fixture_backed_signed_absolute_coordinates(self):
        source = SOURCE.replace("SUB 51", "SUB 51")
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        response = CncResponse(51, 27, (1).to_bytes(2, "little", signed=True),
                               (-1234).to_bytes(4, "little", signed=True), 0, 0,
                               "manual 5.5.2 absolute coordinate fixture")
        fixture = CncFixtureSet(6, ("window",), (response,), axis_coordinates=(0,), provenance="axis count")
        memory = MemoryStore(memory_profile("B").areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name="B", cnc_fixtures=fixture)
        memory.write(Address("R", 700), 27, 2)
        memory.write(Address("R", 706), 0, 2)
        memory.write(Address("R", 708), 1, 2, signed=True)
        session.set_input(Address("X", 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), -1234)

    def test_function_27_invalid_axis_returns_manual_completion_four(self):
        result = compile_source(SOURCE)
        fixture = CncFixtureSet(7, ("window",), (), axis_coordinates=(0,), provenance="one controlled axis")
        memory = MemoryStore(memory_profile("B").areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory, profile_name="B", cnc_fixtures=fixture)
        memory.write(Address("R", 700), 27, 2)
        memory.write(Address("R", 706), 0, 2)
        memory.write(Address("R", 708), 2, 2, signed=True)
        session.set_input(Address("X", 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 4)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_27_all_axes_returns_one_signed_word_per_controlled_axis(self):
        response_data = (-5).to_bytes(4, "little", signed=True) + (9).to_bytes(4, "little", signed=True)
        response = CncResponse(51, 27, (-1).to_bytes(2, "little", signed=True), response_data,
                               0, 0, "manual 5.5.2 all-axis fixture")
        fixture = CncFixtureSet(8, ("window",), (response,), axis_coordinates=(0, 0), provenance="axis count")
        session, memory = make_session(fixture, attribute=-1)
        memory.write(Address("R", 700), 27, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 704), 2), 8)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), -5)
        self.assertEqual(memory.read(Address("R", 714), 4, signed=True), 9)

    def test_function_29_reads_skip_coordinates_for_all_axes(self):
        response_data = (-200).to_bytes(4, "little", signed=True) + (450).to_bytes(4, "little", signed=True)
        response = CncResponse(51, 29, (-1).to_bytes(2, "little", signed=True), response_data,
                               0, 0, "manual 5.5.4 skip-coordinate fixture")
        fixture = CncFixtureSet(9, ("window",), (response,), axis_coordinates=(0, 0), provenance="axis count")
        session, memory = make_session(fixture, attribute=-1)
        memory.write(Address("R", 700), 29, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 8)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), -200)
        self.assertEqual(memory.read(Address("R", 714), 4, signed=True), 450)

    def test_function_30_servo_delay_echoes_detection_unit_and_signed_value(self):
        request = (1).to_bytes(2, "little") + (1).to_bytes(2, "little", signed=True)
        response = CncResponse(51, 30, request, (-17).to_bytes(4, "little", signed=True),
                               0, 0, "manual 5.5.5 servo-delay fixture")
        fixture = CncFixtureSet(10, ("window",), (response,), axis_coordinates=(0,), provenance="axis count")
        session, memory = make_session(fixture, attribute=1, number=1)
        memory.write(Address("R", 700), 30, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 706), 2), 1)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), -17)

    def test_function_31_invalid_unit_returns_completion_three_without_data_write(self):
        fixture = CncFixtureSet(11, ("window",), (), axis_coordinates=(0,), provenance="axis count")
        session, memory = make_session(fixture, attribute=1, number=2)
        memory.write(Address("R", 700), 31, 2)
        before = memory.snapshot_bytes("R", 710, 32)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 3)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 710, 32), before)

    def test_function_31_invalid_unit_error_is_stable_across_profiles(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                fixture = CncFixtureSet(311 + ord(profile), ("window",), (),
                    axis_coordinates=(0,), provenance="manual 5.5.6 invalid unit")
                result = compile_source("SUB 1\nRD X0.0\nSUB 51\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile(profile).areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
                memory.write_bytes(Address("R", 700), struct.pack("<HHHhh", 31, 0, 0, 2, 1))
                memory.write_bytes(Address("R", 710), b"\x5A" * 32)
                before = memory.snapshot_bytes("R", 710, 32)
                session.set_input(Address("X", 0, 0), True)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 3)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)
                self.assertEqual(memory.snapshot_bytes("R", 710, 32), before)

    def test_function_31_reads_signed_acceleration_delay_for_selected_axis(self):
        request = (1).to_bytes(2, "little") + (1).to_bytes(2, "little", signed=True)
        value = -250
        response = CncResponse(51, 31, request, value.to_bytes(4, "little", signed=True),
                               0, 0, "manual 5.5.6 acceleration-delay fixture")
        fixture = CncFixtureSet(110, ("window",), (response,), axis_coordinates=(0,),
                                provenance="manual 5.5.6 fixture")
        session, memory = make_session(fixture, attribute=1, number=1)
        memory.write(Address("R", 700), 31, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 706), 2), 1)
        self.assertEqual(memory.read(Address("R", 708), 2, signed=True), 1)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), value)

    def test_manual_all_axes_servo_delay_and_acceleration_delay(self):
        for code, values, section in ((30, (-17, 23), "5.5.5"),
                                      (31, (-250, 125), "5.5.6")):
            with self.subTest(function_code=code):
                request = struct.pack("<hh", 1, -1)
                payload = struct.pack("<2i", *values)
                fixture = CncFixtureSet(3100 + code, ("window",),
                    (CncResponse(51, code, request, payload, 0, 0,
                        f"FANUC B-64513EN/01 §{section} all-axis response"),),
                    axis_coordinates=(0, 0), provenance=f"manual §{section} two-axis fixture")
                session, memory = make_session(fixture, number=1, attribute=-1)
                memory.write(Address("R", 700), code, 2)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.read(Address("R", 704), 2), 8)
                self.assertEqual(tuple(memory.read(Address("R", 710 + n * 4), 4, signed=True)
                                       for n in range(2)), values)

    def test_function_34_reads_two_byte_feed_motor_load_data_for_one_axis(self):
        request = (2).to_bytes(2, "little") + (1).to_bytes(2, "little", signed=True)
        response = CncResponse(51, 34, request, bytes((0x66, 0xE6)), 0, 0,
                               "manual 5.5.7 A/D conversion fixture")
        fixture = CncFixtureSet(12, ("window",), (response,), axis_coordinates=(0,), provenance="axis count")
        session, memory = make_session(fixture, attribute=1, number=2)
        memory.write(Address("R", 700), 34, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 2)
        self.assertEqual(memory.snapshot_bytes("R", 710, 2), bytes((0x66, 0xE6)))

    def test_function_34_rejects_reserved_data_number_with_completion_three(self):
        fixture = CncFixtureSet(13, ("window",), (), axis_coordinates=(0,), provenance="axis count")
        session, memory = make_session(fixture, attribute=1, number=0)
        memory.write(Address("R", 700), 34, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 3)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_axis_read_does_not_guess_priority_for_two_invalid_fields(self):
        fixture = CncFixtureSet(16, ("window",), (), axis_coordinates=(0,), provenance="axis count")
        session, memory = make_session(fixture, attribute=9, number=2)
        memory.write(Address("R", 700), 30, 2)
        before = memory.snapshot_bytes("R", 700, 42)
        with self.assertRaisesRegex(ValueError, "no documented priority"):
            session.run()
        self.assertEqual(memory.snapshot_bytes("R", 700, 42), before)

    def test_function_50_reads_unsigned_actual_spindle_speed(self):
        response = CncResponse(51, 50, bytes(2), (18000).to_bytes(4, "little"),
                               0, 0, "manual 5.5.8 spindle-speed fixture")
        fixture = CncFixtureSet(14, ("window",), (response,))
        session, memory = make_session(fixture)
        memory.write(Address("R", 700), 50, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 710), 4), 18000)

    def test_axis_coordinate_and_velocity_reads_use_distinct_fixture_data(self):
        cases = (
            (74, 1, (-11).to_bytes(4, "little", signed=True), (-11,)),
            (75, -1, (-20).to_bytes(4, "little", signed=True) +
             (30).to_bytes(4, "little", signed=True), (-20, 30)),
            (91, 1, (850).to_bytes(4, "little", signed=True), (850,)),
        )
        for index, (code, axis, payload, expected) in enumerate(cases, start=15):
            with self.subTest(function_code=code):
                response = CncResponse(51, code, axis.to_bytes(2, "little", signed=True),
                                       payload, 0, 0, f"manual-derived function {code} fixture")
                fixture = CncFixtureSet(index, ("window",), (response,),
                    axis_coordinates=tuple(0 for _ in expected), provenance=f"{code} axis count")
                session, memory = make_session(fixture, attribute=axis)
                memory.write(Address("R", 700), code, 2)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.read(Address("R", 704), 2), len(expected) * 4)
                actual = tuple(memory.read(Address("R", 710 + n * 4), 4, signed=True)
                               for n in range(len(expected)))
                self.assertEqual(actual, expected)

    def test_axis_coordinate_velocity_reads_return_all_axes(self):
        cases = ((74, (-11, 20)), (75, (-20, 30)), (91, (850, -950)))
        for code, values in cases:
            with self.subTest(function_code=code):
                request = (-1).to_bytes(2, "little", signed=True)
                payload = struct.pack("<2i", *values)
                fixture = CncFixtureSet(7400 + code, ("window",),
                    (CncResponse(51, code, request, payload, 0, 0,
                        f"FANUC B-64513EN/01 all-axis function {code}"),),
                    axis_coordinates=(0, 0), provenance=f"manual all-axis fixture {code}")
                session, memory = make_session(fixture, attribute=-1)
                memory.write(Address("R", 700), code, 2)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.read(Address("R", 704), 2), 8)
                self.assertEqual(tuple(memory.read(Address("R", 710 + n * 4), 4, signed=True)
                                       for n in range(2)), values)

    def test_function_138_reads_multiple_spindle_speeds_from_exact_fixture(self):
        speeds = (-500).to_bytes(4, "little", signed=True) + (900).to_bytes(4, "little", signed=True) + (0).to_bytes(4, "little", signed=True)
        response = CncResponse(51, 138, (-2).to_bytes(2, "little", signed=True), speeds,
                               0, 0, "manual 5.5.12 multi-spindle fixture")
        fixture = CncFixtureSet(17, ("window",), (response,), provenance="three serial spindles",
                                spindle_count=3)
        session, memory = make_session(fixture, attribute=-2)
        memory.write(Address("R", 700), 138, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 12)
        self.assertEqual(tuple(memory.read(Address("R", 710 + n * 4), 4, signed=True)
                               for n in range(3)), (-500, 900, 0))

    def test_function_138_invalid_spindle_attribute_returns_completion_four(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                fixture = CncFixtureSet(18 + ord(profile), ("window",), (),
                    provenance="FANUC B-64513EN/01 §5.5.12 two serial spindles", spindle_count=2)
                result = compile_source("SUB 1\nRD X0.0\nSUB 51\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile(profile).areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
                memory.write_bytes(Address("R", 700), struct.pack("<HHHhh", 138, 0, 0, 0, 3))
                session.set_input(Address("X", 0, 0), True)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 4)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_138_position_coderless_attribute_uses_distinct_fixture(self):
        response = CncResponse(51, 138, (11).to_bytes(2, "little", signed=True),
                               (-725).to_bytes(4, "little", signed=True), 0, 0,
                               "manual 5.5.12 position-coderless fixture")
        fixture = CncFixtureSet(19, ("window",), (response,), provenance="one serial spindle",
                                spindle_count=1)
        session, memory = make_session(fixture, attribute=11)
        memory.write(Address("R", 700), 138, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), -725)

    def test_function_153_reads_unsigned_load_for_selected_spindle_group(self):
        response = CncResponse(51, 153, struct.pack("<h", -2),
                               struct.pack("<HHH", 1200, 2400, 3300), 0, 0,
                               "manual 5.5.14 three-spindle load fixture")
        fixture = CncFixtureSet(23, ("window",), (response,), provenance="three serial spindles",
                                spindle_count=3)
        session, memory = make_session(fixture)
        memory.write(Address("R", 700), 153, 2)
        memory.write(Address("R", 706), -2, 2, signed=True)
        memory.write(Address("R", 708), 0, 2, signed=True)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 6)
        self.assertEqual(tuple(memory.read(Address("R", 710 + n * 2), 2) for n in range(3)),
                         (1200, 2400, 3300))

    def test_function_153_rejects_unconfigured_spindle_group_atomically(self):
        fixture = CncFixtureSet(24, ("window",), (), provenance="two serial spindles", spindle_count=2)
        session, memory = make_session(fixture)
        memory.write(Address("R", 700), 153, 2)
        memory.write(Address("R", 706), -3, 2, signed=True)
        before = memory.snapshot_bytes("R", 700, 14)
        with self.assertRaisesRegex(ValueError, "does not select configured"):
            session.run()
        self.assertEqual(memory.snapshot_bytes("R", 700, 14), before)

    def test_function_207_reads_two_byte_ovc_values_for_all_axes(self):
        request = struct.pack("<hh", 14, -1)
        response = CncResponse(51, 207, request, struct.pack("<hh", 80, 100), 0, 0,
                               "manual 5.5.16 OVC axis fixture")
        fixture = CncFixtureSet(25, ("window",), (response,), axis_coordinates=(0, 0),
                                provenance="two controlled axes")
        session, memory = make_session(fixture, attribute=-1, number=14)
        memory.write(Address("R", 700), 207, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 710), 2, signed=True), 80)
        self.assertEqual(memory.read(Address("R", 712), 2, signed=True), 100)

    def test_function_207_returns_documented_invalid_number_without_fabricated_data(self):
        fixture = CncFixtureSet(26, ("window",), (), axis_coordinates=(0,), provenance="one axis")
        session, memory = make_session(fixture, attribute=1, number=99)
        memory.write(Address("R", 700), 207, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 3)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_206_reads_chopping_position_after_low_speed_delay(self):
        response = CncResponse(51, 206, struct.pack("<h", 4), struct.pack("<i", -12345),
                               0, 2, "manual 5.5.15 current-position fixture", effective_cycle=2)
        fixture = CncFixtureSet(27, ("window", "chopping"), (response,), provenance="chopping option")
        session, memory = make_session(fixture, number=4)
        memory.write(Address("R", 700), 206, 2)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        self.assertEqual(memory.read(Address("R", 702), 2), 0xAAAA)
        session.run(1)
        self.assertEqual(memory.read(Address("R", 702), 2), 0xAAAA)
        session.run(1)
        self.assertFalse(session.cnc_pending)
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), -12345)

    def test_function_206_missing_option_returns_manual_completion_six(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                response = CncResponse(51, 206, struct.pack("<h", 1), b"", 6, 1,
                    "manual 5.5.15 missing-option response", effective_cycle=1)
                fixture = CncFixtureSet(28 + ord(profile), ("window",), (response,),
                    provenance="manual 5.5.15 chopping option absent")
                result = compile_source("SUB 1\nRD X0.0\nSUB 51\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile(profile).areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
                memory.write_bytes(Address("R", 700), struct.pack("<HHHhh", 206, 0, 0, 1, 0))
                session.set_input(Address("X", 0, 0), True)
                session.run(1)
                session.run(1)
                self.assertEqual(memory.read(Address("R", 702), 2), 6)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_206_invalid_number_uses_delayed_manual_error_fixture(self):
        response = CncResponse(51, 206, struct.pack("<h", 9), b"", 3, 1,
                               "manual 5.5.15 invalid number response", effective_cycle=1)
        fixture = CncFixtureSet(29, ("window", "chopping"), (response,), provenance="chopping option")
        session, memory = make_session(fixture, number=9)
        memory.write(Address("R", 700), 206, 2)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 3)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_211_reads_signed_disturbance_torque_for_all_servo_axes(self):
        request = struct.pack("<hh", 0, -1)
        response = CncResponse(51, 211, request, struct.pack("<hh", -7282, 123), 0, 0,
                               "manual 5.5.17 servo disturbance fixture")
        fixture = CncFixtureSet(30, ("window", "abnormal-load-detection"), (response,),
                                axis_coordinates=(0, 0), provenance="two axes, option enabled")
        session, memory = make_session(fixture, attribute=-1, number=0)
        memory.write(Address("R", 700), 211, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 704), 2), 4)
        self.assertEqual(memory.read(Address("R", 710), 2, signed=True), -7282)
        self.assertEqual(memory.read(Address("R", 712), 2, signed=True), 123)

    def test_function_211_reads_signed_group_of_spindle_values(self):
        request = struct.pack("<hh", 1, -2)
        response = CncResponse(51, 211, request, struct.pack("<hhh", -10, 20, 30), 0, 0,
                               "manual 5.5.17 spindle disturbance fixture")
        fixture = CncFixtureSet(31, ("window", "abnormal-load-detection"), (response,),
                                provenance="three spindle option fixture", spindle_count=3)
        session, memory = make_session(fixture, attribute=-2, number=1)
        memory.write(Address("R", 700), 211, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 704), 2), 6)
        self.assertEqual(tuple(memory.read(Address("R", 710 + n * 2), 2, signed=True)
                               for n in range(3)), (-10, 20, 30))

    def test_function_226_reads_three_signed_statistics_for_all_target_axes(self):
        request = struct.pack("<hh", -1, 0)
        response = CncResponse(51, 226, request, struct.pack("<hhhhhh", -100, 200, 30, 5, 8, 2),
                               0, 0, "manual 5.5.18 statistical fixture")
        fixture = CncFixtureSet(32, ("window", "fine-torque-sensing"), (response,),
                                fine_torque_axes=(2, 4), provenance="fine torque axes 2 and 4")
        session, memory = make_session(fixture, attribute=0, number=-1)
        memory.write(Address("R", 700), 226, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 704), 2), 12)
        self.assertEqual(memory.read(Address("R", 710), 2, signed=True), -100)
        self.assertEqual(memory.read(Address("R", 712), 2, signed=True), 200)
        self.assertEqual(memory.read(Address("R", 718), 2, signed=True), 8)
        self.assertEqual(memory.read(Address("R", 720), 2, signed=True), 2)

    def test_function_226_reports_missing_fine_torque_option(self):
        fixture = CncFixtureSet(33, ("window",), (), fine_torque_axes=(2,),
                                provenance="Fine torque sensing not configured")
        session, memory = make_session(fixture, attribute=0, number=2)
        memory.write(Address("R", 700), 226, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 6)
        self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_232_returns_variable_range_with_echoed_start_and_count(self):
        request = struct.pack("<hhH", 4, 0, 6) + struct.pack("<ih", 10, 3)
        response = CncResponse(51, 232, request, struct.pack("<hh", -25, 50), 0, 0,
                               "manual 5.5.19 partial end-of-store range fixture")
        fixture = CncFixtureSet(34, ("window", "fine-torque-sensing"), (response,),
                                fine_torque_axes=(2, 4), provenance="fine torque store fixture")
        session, memory = make_session(fixture, attribute=0, number=4)
        memory.write(Address("R", 700), 232, 2)
        memory.write(Address("R", 704), 6, 2)
        memory.write(Address("R", 710), 10, 4, signed=True)
        memory.write(Address("R", 714), 3, 2, signed=True)
        session.run()
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 10)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), 10)
        self.assertEqual(memory.read(Address("R", 714), 2, signed=True), 3)
        self.assertEqual(memory.read(Address("R", 716), 2, signed=True), -25)
        self.assertEqual(memory.read(Address("R", 718), 2, signed=True), 50)

    def test_function_232_rejects_out_of_range_item_count_with_completion_five(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                fixture = CncFixtureSet(35 + ord(profile), ("window", "fine-torque-sensing"), (),
                    fine_torque_axes=(2,), provenance="manual 5.5.19 item-count limit")
                result = compile_source("SUB 1\nRD X0.0\nSUB 51\nR700\nWRT Y0.0\nSUB 2\nSUB 64")
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile(profile).areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name=profile, cnc_fixtures=fixture)
                memory.write_bytes(Address("R", 700), struct.pack("<HHHhh", 232, 0, 6, 2, 0))
                memory.write_bytes(Address("R", 710), struct.pack("<ih", 0, 121))
                session.set_input(Address("X", 0, 0), True)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 5)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_function_428_reads_machine_positions_for_all_axes_with_delay_compensation(self):
        request = struct.pack("<hh", 1, -1)
        response = CncResponse(51, 428, request, struct.pack("<ii", -400, 250), 0, 0,
                               "manual 5.5.23 delayed-position fixture")
        fixture = CncFixtureSet(36, ("window",), (response,), axis_coordinates=(0, 0),
                                provenance="two controlled axes")
        session, memory = make_session(fixture, attribute=-1, number=1)
        memory.write(Address("R", 700), 428, 2)
        session.run()
        self.assertEqual(memory.read(Address("R", 704), 2), 8)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), -400)
        self.assertEqual(memory.read(Address("R", 714), 4, signed=True), 250)

    def test_function_428_exposes_cnc_busy_completion_from_fixture(self):
        request = struct.pack("<hh", 0, 1)
        response = CncResponse(51, 428, request, b"", 13, 0, "manual 5.5.23 CNC busy")
        fixture = CncFixtureSet(37, ("window",), (response,), axis_coordinates=(0,),
                                provenance="one controlled axis")
        for profile in "ABCD":
            with self.subTest(profile=profile):
                session, memory = make_session(fixture, attribute=1, number=0, profile=profile)
                memory.write(Address("R", 700), 428, 2)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 13)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_windw_152_waits_for_low_speed_fixture_then_writes_w1_and_completion(self):
        response = CncResponse(52, 152, self.torque_request(), b"", 0, 2,
                               "manual 5.5.13 delayed torque-limit response", effective_cycle=2)
        fixture = CncFixtureSet(20, ("window",), (response,), axis_coordinates=(0,), provenance="axis count")
        session, memory = self.torque_session(fixture)
        session.run(1)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        self.assertTrue(session.cnc_pending)
        session.run(1)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 710), 2), 50)
        self.assertFalse(memory.read_bit(Address("R", 9000, 0)))

    def test_windw_152_parameter_lock_commits_documented_113_error_not_success(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                response = CncResponse(52, 152, self.torque_request(), b"", 113, 1,
                    "manual 5.5.13 write-protected fixture", effective_cycle=1)
                fixture = CncFixtureSet(21 + ord(profile), ("window",), (response,),
                    axis_coordinates=(0,), provenance="axis count")
                session, memory = self.torque_session(fixture, option="0", profile=profile)
                session.run(1)
                self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
                session.run(1)
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
                self.assertEqual(memory.read(Address("R", 702), 2), 113)
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertTrue(memory.read_bit(flag))

    def test_windw_152_rejects_bad_torque_width_without_partial_write(self):
        fixture = CncFixtureSet(22, ("window",), (), axis_coordinates=(0,), provenance="axis count")
        session, memory = self.torque_session(fixture, value=256)
        before = memory.snapshot_bytes("R", 700, 12)
        with self.assertRaisesRegex(ValueError, "0..255"):
            session.run(1)
        self.assertEqual(memory.snapshot_bytes("R", 700, 12), before)

    def test_windw_249_presets_relative_coordinate_after_declared_delay(self):
        payload = struct.pack("<i", -100)
        request = struct.pack("<HHhh", 249, 4, 0, 1) + payload
        response = CncResponse(52, 249, request, payload, 0, 2,
                               "manual 5.5.20 relative preset result", effective_cycle=2)
        fixture = CncFixtureSet(38, ("window",), (response,), axis_coordinates=(0, 0),
                                provenance="two controlled axes")
        session, memory = self.preset_coordinate_session(fixture)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertFalse(session.cnc_pending)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), -100)

    def test_windw_249_presets_all_axes_relative_coordinates_after_declared_delay(self):
        values = (-100, 250)
        payload = struct.pack("<2i", *values)
        request = struct.pack("<HHhh", 249, len(payload), 0, -1) + payload
        response = CncResponse(52, 249, request, payload, 0, 2,
            "FANUC B-64513EN/01 §5.5.20 all-axis relative preset", effective_cycle=2)
        fixture = CncFixtureSet(2490, ("window",), (response,), axis_coordinates=(0, 0),
            provenance="manual §5.5.20 two-axis delayed preset")
        session, memory = self.preset_coordinate_session(fixture, axis=-1, values=values)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        self.assertEqual(memory.snapshot_bytes("R", 710, 8), payload)
        session.run(1)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        self.assertEqual(memory.snapshot_bytes("R", 710, 8), payload)

    def test_windw_249_commits_manual_out_of_range_completion_five(self):
        for profile in ("A", "B", "C", "D"):
            with self.subTest(profile=profile):
                payload = struct.pack("<i", 999999)
                request = struct.pack("<HHhh", 249, 4, 0, 1) + payload
                response = CncResponse(52, 249, request, b"", 5, 1,
                    "manual 5.5.20 out-of-range preset", effective_cycle=1)
                fixture = CncFixtureSet(39 + ord(profile), ("window",), (response,),
                    axis_coordinates=(0,), provenance="one controlled axis")
                session, memory = self.preset_coordinate_session(fixture,
                    values=(999999,), profile=profile)
                session.run(1)
                session.run(1)
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
                self.assertEqual(memory.read(Address("R", 702), 2), 5)
                flag = Address("R", 9000, 0) if profile in {"A", "B"} else Address("Z", 0, 0)
                self.assertTrue(memory.read_bit(flag))

    def test_function_413_reads_all_compensation_axes_after_low_speed_delay(self):
        request = struct.pack("<hh", 4, -1)
        payload = struct.pack("<hhh", -128, 127, -1)
        response = CncResponse(51, 413, request, payload, 0, 1,
                               "manual 5.5.21 compensation fixture", effective_cycle=1)
        fixture = CncFixtureSet(40, ("window", "three-dimensional-error-compensation"),
                                (response,), provenance="three axes, 10 points",
                                compensation_point_count=10)
        session, memory = make_session(fixture, attribute=-1, number=4)
        memory.write(Address("R", 700), 413, 2)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        session.run(1)
        self.assertFalse(session.cnc_pending)
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.read(Address("R", 704), 2), 6)
        self.assertEqual(tuple(memory.read(Address("R", 710 + n * 2), 2, signed=True)
                               for n in range(3)), (-128, 127, -1))

    def test_function_413_preserves_delayed_missing_option_completion(self):
        request = struct.pack("<hh", 1, 1)
        response = CncResponse(51, 413, request, b"", 6, 2,
                               "manual 5.5.21 missing option", effective_cycle=2)
        fixture = CncFixtureSet(41, ("window",), (response,), provenance="compensation option absent",
                                compensation_point_count=10)
        for profile in "ABCD":
            with self.subTest(profile=profile):
                session, memory = make_session(fixture, attribute=1, number=1, profile=profile)
                memory.write(Address("R", 700), 413, 2)
                session.run(1)
                self.assertTrue(session.cnc_pending)
                session.run(2)
                self.assertEqual(memory.read(Address("R", 702), 2), 6)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)

    def test_windw_414_writes_three_axis_compensation_atomically(self):
        payload = struct.pack("<hhh", -128, 0, 127)
        request = struct.pack("<HHhh", 414, 6, 5, -1) + payload
        response = CncResponse(52, 414, request, payload, 0, 1,
                               "manual 5.5.22 compensation write", effective_cycle=1)
        fixture = CncFixtureSet(42, ("window", "three-dimensional-error-compensation"),
                                (response,), provenance="10 compensation points",
                                compensation_point_count=10)
        session, memory = self.compensation_write_session(fixture)
        session.run(1)
        self.assertTrue(session.cnc_pending)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertFalse(session.cnc_pending)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        self.assertEqual(memory.read(Address("R", 702), 2), 0)
        self.assertEqual(memory.snapshot_bytes("R", 710, 6), payload)
        self.assertFalse(memory.read_bit(Address("R", 9000, 0)))

    def test_windw_414_commits_manual_invalid_data_completion_five(self):
        payload = struct.pack("<h", 200)
        request = struct.pack("<HHhh", 414, 2, 5, 1) + payload
        response = CncResponse(52, 414, request, b"", 5, 1,
                               "manual 5.5.22 invalid data", effective_cycle=1)
        fixture = CncFixtureSet(43, ("window", "three-dimensional-error-compensation"),
                                (response,), provenance="10 compensation points",
                                compensation_point_count=10)
        session, memory = self.compensation_write_session(fixture, axis=1, values=(200,))
        session.run(1)
        session.run(1)
        self.assertEqual(memory.read(Address("R", 702), 2), 5)
        self.assertTrue(memory.read_bit(Address("R", 9000, 0)))

    def test_windw_414_reports_invalid_point_on_each_memory_profile(self):
        payload = struct.pack("<h", 10)
        request = struct.pack("<HHhh", 414, 2, 0, 1) + payload
        response = CncResponse(52, 414, request, b"", 3, 1,
                               "manual 5.5.22 invalid compensation point", effective_cycle=1)
        fixture = CncFixtureSet(44, ("window", "three-dimensional-error-compensation"),
                                (response,), provenance="10 compensation points",
                                compensation_point_count=10)
        for profile in "ABCD":
            with self.subTest(profile=profile):
                session, memory = self.compensation_write_session(
                    fixture, point=0, axis=1, values=(10,), profile=profile)
                session.run(1)
                session.run(1)
                self.assertEqual(memory.read(Address("R", 702), 2), 3)


if __name__ == "__main__":
    unittest.main()

