"""Full-file HIEN load/run milestone check over 1,000 virtual scans."""
import json
from pathlib import Path
import re
import struct
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.fanuc_document import FanucDocument
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.engine.session import RuntimeSession
from fls.ui.cnc_fixture_model import DEFAULT_CNC_FIXTURE_JSON, fixture_from_json


ROOT = Path(__file__).resolve().parents[2]


class HienRuntimeIntegrationTests(unittest.TestCase):
    def test_default_ui_fixture_completes_hien_windr_zero_and_1000_scans(self):
        document = FanucDocument((ROOT / "HIEN.txt").read_bytes())
        fixture = fixture_from_json(DEFAULT_CNC_FIXTURE_JSON, revision=1)
        compiled = compile_source(document.editor_text, profile_context=document.profile,
                                  message_context=document.messages, cnc_fixtures=fixture)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        profile = memory_profile("B", machine_managed_io_passthrough=True)
        memory = MemoryStore(profile.areas)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory, profile_name="B", cnc_fixtures=fixture)

        session.run(1000)

        self.assertIsNone(session.fault)
        self.assertEqual(session.virtual_time_ms, 8000)
        identity = next(result for result in session.cnc_results if result[0] == "WINDR/0")
        self.assertEqual(identity[2], 0)
        self.assertEqual(identity[3], b"SIMULATED-0i-F")

    def test_hien_1000_scan_characterization_milestones(self):
        expected = json.loads((ROOT / "tests/fixtures/hien/expected.json").read_text(encoding="utf-8"))
        oracle = json.loads((ROOT / "tests/fixtures/hien/oracle.json").read_text(encoding="utf-8"))
        self.assertEqual(expected["status"], "provisional-characterization")
        document = FanucDocument((ROOT / expected["source"]).read_bytes())
        independent_timers = {int(number): item["value"] for number, item in
                              oracle["independently_derived_timer_start_ms"].items()}
        self.assertEqual({int(number): value for number, value in
                          expected["expected"]["variable_timer_start_ms"].items()}, independent_timers)
        for number, item in oracle["independently_derived_timer_start_ms"].items():
            network = re.search(rf"(?ms)^\s*{item['network']}:.*?(?=^\s*N\d+:|^%$)",
                                document.editor_text)
            self.assertIsNotNone(network, item["network"])
            self.assertRegex(network.group(0), rf"\bTMR\s+{number}\b")
        independent_counters = oracle["counter_oracle"]["states_after_scans"]
        expected_counter_state = {str(number): list(value) for number, value in
                                  expected["expected"]["counter_state"].items()}
        self.assertEqual(expected_counter_state, independent_counters["1000"])
        independent_display = oracle["display_oracle"]["messages"]
        self.assertEqual(set(expected["expected"]["display_messages"]), set(independent_display))
        self.assertEqual(expected["cnc_fixture"]["display_capacity"], len(independent_display))
        for address, item in independent_display.items():
            message = document.messages[address]
            self.assertEqual(message.code, item["code"])
            network = re.search(rf"(?ms)^\s*{item['network']}:.*?(?=^\s*N\d+:|^%$)",
                                document.editor_text)
            self.assertIsNotNone(network, item["network"])
            self.assertRegex(network.group(0), rf"\bWRT\s+{re.escape(address)}\b")
        windr_oracle = oracle["windr28_oracle"]
        self.assertEqual(windr_oracle["coordinates_i32"], expected["cnc_fixture"]["coordinates_i32"])
        for source_network in windr_oracle["source_networks"]:
            self.assertRegex(document.editor_text,
                             rf"(?m)^\s*{source_network}:")
        windr_call = re.search(r"(?ms)^\s*N00141:.*?(?=^\s*N\d+:|^%$)", document.editor_text)
        self.assertIsNotNone(windr_call)
        self.assertRegex(windr_call.group(0), r"\bSUB\s+51\b[\s\S]*?R700")
        self.assertRegex(document.editor_text,
                         r"(?ms)^\s*N00142:.*?\b28\s*\n\s*R700\b")
        self.assertRegex(document.editor_text,
                         r"(?ms)^\s*N00143:.*?(?<!\d)-1(?!\d)\s*\n\s*R708\b")
        timer20_network = re.search(r"(?ms)^\s*N00308:.*?(?=^\s*N\d+:|^%$)",
                                    document.editor_text)
        self.assertIsNotNone(timer20_network)
        self.assertRegex(timer20_network.group(0), r"\bTMR\s+20\b")
        compiled = compile_source(document.editor_text, profile_context=document.profile,
                                  message_context=document.messages)
        self.assertTrue(compiled.valid, compiled.diagnostics)

        profile = memory_profile("B", machine_managed_io_passthrough=True)
        memory = MemoryStore(profile.areas)
        session = RuntimeSession(memory=memory)
        fixture_data = expected["cnc_fixture"]
        response = CncResponse(51, fixture_data["WINDR_51_function"],
            struct.pack("<h", fixture_data["WINDR_axis_request"]),
            struct.pack("<" + "i" * len(fixture_data["WINDR_response_coordinates_i32"]),
                        *fixture_data["WINDR_response_coordinates_i32"]), 0, 0,
            "HIEN manual-derived integration fixture")
        fixture = CncFixtureSet(fixture_data["revision"], tuple(fixture_data["options"]),
            (response,), tuple(fixture_data["coordinates_i32"]), fixture_data["display_capacity"],
            fixture_data["provenance"])
        session.load(compiled.program, memory, profile_name="B", cnc_fixtures=fixture)
        memory.write(Address("R", 700), expected["memory_seed"]["R700/2"], 2)
        memory.write(Address("R", 708), expected["memory_seed"]["R708/2:signed"], 2, signed=True)
        session.seed_bytes = {area: bytes(data) for area, data in memory.data.items()}

        # Check the manual-derived counter recurrence at the two transitions
        # that establish the stable 1,000-scan state, using a separate run.
        counter_memory = MemoryStore(profile.areas)
        counter_session = RuntimeSession(memory=counter_memory)
        counter_session.load(compiled.program, counter_memory, profile_name="B", cnc_fixtures=fixture)
        counter_memory.write(Address("R", 700), expected["memory_seed"]["R700/2"], 2)
        counter_memory.write(Address("R", 708), expected["memory_seed"]["R708/2:signed"], 2, signed=True)
        for checkpoint in (1, 2):
            counter_session.run(1)
            observed = {str(number): list(state) for number, state in counter_session.counters.items()}
            self.assertEqual(observed, independent_counters[str(checkpoint)])
            expected_values = oracle["counter_oracle"]["current_values_after_scans"][str(checkpoint)]
            for number, value in expected_values.items():
                byte = (int(number) - 1) * 4 + 2
                self.assertEqual(counter_memory.read(Address("C", byte), 2), value)

        # This second execution path models the continuous worker calling one
        # scan at a time; compare it with the finite 1,000-cycle batch below.
        for _ in range(expected["scans"] - 2):
            counter_session.run(1)

        session.run(expected["scans"])

        result = expected["expected"]
        self.assertEqual(session.virtual_time_ms, result["virtual_time_ms"])
        self.assertEqual(counter_session.virtual_time_ms, result["virtual_time_ms"])
        self.assertEqual(memory.read(Address("R", 700), 2), result["windr"]["R700/2"])
        self.assertEqual(memory.read(Address("R", 702), 2), result["windr"]["R702/2"])
        self.assertEqual(memory.read(Address("R", 704), 2), result["windr"]["R704/2"])
        self.assertEqual(memory.read(Address("R", 710), 4, signed=True), result["windr"]["R710/4:signed"])
        for address, value in windr_oracle["coordinate_registers"].items():
            address_part, offset_width = address.split("/")
            area, offset = address_part[0], address_part[1:]
            self.assertEqual(offset_width.split(":", 1)[0], "4")
            self.assertEqual(memory.read(Address(area, int(offset)), 4, signed=True), value)
        self.assertEqual(set(session.displayed_messages), set(independent_display))
        self.assertEqual(session.variable_timers, independent_timers)
        self.assertEqual({str(number): list(state) for number, state in session.counters.items()},
                         independent_counters["1000"])
        for number, value in oracle["counter_oracle"]["current_values_after_scans"]["1000"].items():
            byte = (int(number) - 1) * 4 + 2
            self.assertEqual(memory.read(Address("C", byte), 2), value)
        self.assertEqual({area: bytes(value) for area, value in counter_memory.data.items()},
                         {area: bytes(value) for area, value in memory.data.items()})
        self.assertEqual(counter_session.variable_timers, session.variable_timers)
        self.assertEqual(counter_session.counters, session.counters)
        self.assertEqual(counter_session.displayed_messages, session.displayed_messages)
        self.assertEqual(counter_session.cnc_results, session.cnc_results)
        for subprogram in result["call_targets"]:
            call = next(edge for edge in compiled.program.control_flow
                        if edge.kind == "call" and edge.scope_id == "level2" and
                        compiled.program.instructions[edge.source_instruction].operands[0].byte == subprogram)
            self.assertEqual(session.marks[call.source_instruction], "executed")
            self.assertEqual(session.marks[call.target_instruction], "executed")


if __name__ == "__main__":
    unittest.main()
