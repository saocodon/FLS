"""Legacy B-61863E/14 PMC models (for example PMC-RA1) in simulation."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.fanuc_document import ProfileMetadata
from fls.domain.memory import MemoryStore
from fls.domain.profile import controller_profile
from fls.engine.session import RuntimeSession
from fls.ui.cnc_fixture_model import DEFAULT_CNC_FIXTURE_JSON, fixture_from_json


def legacy_profile() -> ProfileMetadata:
    return ProfileMetadata("PMC-RA1", "BINARY", {}, "utf-8-validated")


LEGACY_LADDER = """SUB 1
RD X0.0
SUB 40
1
128
R70
RD X0.0
SUB 40
1
130
R72
RD X0.0
SUB 40
2
18
R60
RD X0.0
SUB 40
2
1
R64
RD X0.0
SUB 40
2
1300
R66
RD X0.0
SUB 40
2
0
R68
RD X0.0
SUB 52
R60
WRT R80.0
SUB 2"""


class LegacyRa1Tests(unittest.TestCase):
    def test_ra1_maps_to_memory_a_without_extended_subs(self):
        profile = controller_profile("PMC-RA1")
        self.assertIsNotNone(profile)
        self.assertEqual(profile.name, "A")
        self.assertFalse(profile.extended)
        self.assertTrue(profile.areas["X"].contains(1000))
        self.assertTrue(profile.areas["X"].contains(1127))

    def test_legacy_ladder_accepts_end1_end2_without_end_and_unsigned_numeb(self):
        compiled = compile_source(LEGACY_LADDER, profile_context=legacy_profile())
        self.assertTrue(compiled.valid, compiled.diagnostics)

    def test_modern_profile_still_requires_end(self):
        compiled = compile_source(LEGACY_LADDER,
                                  profile_context=ProfileMetadata("0i-F PMC(MEM-A)", "BINARY", {}, "utf-8"))
        self.assertIn("MISSING_END", {item.code for item in compiled.diagnostics})

    def test_unsigned_numeb_and_legacy_windw_run_without_fixture_response(self):
        fixtures = fixture_from_json(DEFAULT_CNC_FIXTURE_JSON, 1)
        compiled = compile_source(LEGACY_LADDER, profile_context=legacy_profile(),
                                  cnc_fixtures=fixtures)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        profile = controller_profile("PMC-RA1")
        memory = MemoryStore(profile.areas)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory, profile_name=profile.name,
                     cnc_fixtures=fixtures)
        session.set_input(Address("X", 0, 0), True)
        session.run(cycles=2)
        self.assertIsNone(session.fault)
        self.assertEqual(memory.snapshot_bytes("R", 70, 1), b"\x80")
        self.assertEqual(memory.snapshot_bytes("R", 72, 1), b"\x82")
        self.assertEqual(memory.snapshot_bytes("R", 62, 2), b"\x00\x00")
        self.assertTrue(any(result[0] == "WINDW/18" for result in session.cnc_results))


if __name__ == "__main__":
    unittest.main()
