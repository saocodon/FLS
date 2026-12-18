"""EXIN/42 handshake cases derived from manual 4.11.2, pp. 494-498."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.fanuc_document import ProfileMetadata
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.engine.session import RuntimeSession
from fls.instructions.registry import get_sub_help


SOURCE = "SUB 1\nRD X0.0\nSUB 42\nR100\nWRT Y0.0\nSUB 2\nSUB 64"


def make_session(fixture, *, profile_context=None, control_start=100, profile_name="B"):
    source = SOURCE.replace("R100", f"R{control_start}")
    compiled = compile_source(source, profile_context=profile_context)
    if not compiled.valid:
        raise AssertionError(compiled.diagnostics)
    memory_profile_data = memory_profile(profile_name)
    memory = MemoryStore(memory_profile_data.areas)
    session = RuntimeSession(memory=memory)
    session.load(compiled.program, memory, profile_name=profile_name, cnc_fixtures=fixture)
    return session, memory


class CncExinConformanceTests(unittest.TestCase):
    def test_registry_exposes_manual_linked_exin_schema_as_implemented(self):
        help_item = get_sub_help(42)
        self.assertEqual(help_item["support_status"], "implemented")
        self.assertEqual(help_item["schema"]["manual"]["section"], "4.11.2")

    def test_act_zero_does_not_request_or_write_external_data(self):
        fixture = CncFixtureSet(1, ("external-input",), (), supported_paths=1)
        session, memory = make_session(fixture)
        memory.write_bytes(Address("R", 100), bytes((1, 0x11, 0x22, 0x33)))
        session.run(1)
        self.assertEqual(memory.snapshot_bytes("G", 0, 3), b"\0\0\0")
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        self.assertFalse(memory.read_bit(Address("R", 9000, 0)))

    def test_delayed_response_holds_w1_low_then_commits_exact_three_bytes(self):
        request = bytes((0x11, 0x22, 0x33))
        response = CncResponse(42, None, request, b"ABC", 0, 2,
                               "manual-derived EXIN fixture", effective_cycle=2)
        fixture = CncFixtureSet(4, ("external-input",), (response,), supported_paths=1)
        session, memory = make_session(fixture)
        session.set_input(Address("X", 0, 0), True)
        memory.write_bytes(Address("R", 100), b"\x01" + request)
        session.run(2)
        self.assertEqual(memory.snapshot_bytes("G", 0, 3), b"\0\0\0")
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertEqual(memory.snapshot_bytes("G", 0, 3), b"ABC")
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        self.assertFalse(memory.read_bit(Address("R", 9000, 0)))
        # ACT remains high for another scan, but the same handshake is not replayed.
        session.run(1)
        self.assertEqual(memory.snapshot_bytes("G", 0, 3), b"ABC")

    def test_error_response_finishes_w1_sets_error_flag_and_does_not_write_partial_data(self):
        request = b"\x01\x02\x03"
        # EXIN has no completion-code field in the manual; a nonzero fixture
        # outcome represents the documented operation-error condition only.
        response = CncResponse(42, None, request, b"", 1, 0,
                               "manual-derived EXIN error fixture")
        fixture = CncFixtureSet(2, ("external-input",), (response,))
        session, memory = make_session(fixture)
        session.set_input(Address("X", 0, 0), True)
        memory.write_bytes(Address("R", 100), b"\x01" + request)
        session.run(1)
        self.assertEqual(memory.snapshot_bytes("G", 0, 3), b"\0\0\0")
        self.assertTrue(memory.read_bit(Address("R", 9000, 0)))
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_missing_busy_response_faults_without_fabricating_success(self):
        fixture = CncFixtureSet(1, ("external-input",), (), supported_paths=1)
        session, memory = make_session(fixture)
        session.set_input(Address("X", 0, 0), True)
        memory.write_bytes(Address("R", 100), b"\x01\x01\x02\x03")
        with self.assertRaisesRegex(ValueError, "matching external-input response"):
            session.run(1)
        self.assertEqual(memory.snapshot_bytes("G", 0, 3), b"\0\0\0")
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))

    def test_control_area_range_is_checked_before_any_interface_write(self):
        fixture = CncFixtureSet(1, ("external-input",), (), supported_paths=1)
        session, memory = make_session(fixture, control_start=7998)
        session.set_input(Address("X", 0, 0), True)
        with self.assertRaises(ValueError):
            session.run(1)
        self.assertEqual(memory.snapshot_bytes("G", 0, 3), b"\0\0\0")

    def test_extended_eex_uses_six_bytes_and_routes_path_two_extra_signals(self):
        profile = ProfileMetadata("0i-F", "binary", {"6300": "128"}, "explicit")
        request = b"\x11\x22\x33\x44\x55"
        response = CncResponse(42, None, request, b"ABCDE", 0, 0,
                               "manual-derived EEX fixture")
        fixture = CncFixtureSet(3, ("external-input",), (response,), supported_paths=2)
        session, memory = make_session(fixture, profile_context=profile)
        session.set_input(Address("X", 0, 0), True)
        memory.write_bytes(Address("R", 100), b"\x02" + request)
        session.run(1)
        self.assertEqual(memory.snapshot_bytes("G", 1000, 3), b"ABC")
        self.assertEqual(memory.snapshot_bytes("G", 1210, 2), b"DE")
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_fixture_option_is_required_before_load(self):
        fixture = CncFixtureSet(1, ("window",), ())
        compiled = compile_source(SOURCE)
        session = RuntimeSession(memory=MemoryStore(memory_profile("B").areas))
        with self.assertRaisesRegex(ValueError, "external-input"):
            session.load(compiled.program, session.memory, profile_name="B", cnc_fixtures=fixture)

    def test_stop_cancels_an_outstanding_external_input_request(self):
        response = CncResponse(42, None, b"\x01\x02\x03", b"ABC", 0, 2,
                               "manual-derived delayed fixture", effective_cycle=3)
        fixture = CncFixtureSet(1, ("external-input",), (response,))
        session, memory = make_session(fixture)
        session.set_input(Address("X", 0, 0), True)
        memory.write_bytes(Address("R", 100), b"\x01\x01\x02\x03")
        session.run(1)
        self.assertTrue(session.cnc_pending)
        session.stop()
        self.assertFalse(session.cnc_pending)
        self.assertEqual(memory.snapshot_bytes("G", 0, 3), b"\0\0\0")


if __name__ == "__main__":
    unittest.main()
