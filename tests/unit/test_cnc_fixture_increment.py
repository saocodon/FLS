"""Typed deterministic CNC responses are explicit and never implicit success."""
import unittest
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.domain.program import CncRequest


class CncFixtureTests(unittest.TestCase):
    def test_exact_request_lookup_and_missing_response(self):
        response = CncResponse(51, 28, b'axis=1', b'\x01\x00\x00\x00', 0, 0, 'manual-test')
        fixtures = CncFixtureSet(1, ('window',), (response,))
        self.assertIs(fixtures.lookup(51, 28, b'axis=1'), response)
        self.assertIsNone(fixtures.lookup(51, 28, b'axis=2'))

    def test_invalid_or_duplicate_responses_are_rejected(self):
        with self.assertRaises(ValueError): CncResponse(51, 28, b'', b'', 0, -1, 'test')
        response = CncResponse(42, None, b'a', b'b', 0, 1, 'test')
        with self.assertRaises(ValueError): CncFixtureSet(0, (), (response, response))

    def test_axis_and_display_configuration_needs_provenance(self):
        with self.assertRaises(ValueError):
            CncFixtureSet(1, ('window',), (), axis_coordinates=(1,))
        fixture = CncFixtureSet(1, ('window', 'display'), (), axis_coordinates=(-12, 100),
                                display_capacity=20, provenance='manual fixture')
        self.assertEqual(fixture.axis_coordinates, (-12, 100))

    def test_diagnosis_widths_are_typed_unique_and_provenance_bound(self):
        with self.assertRaisesRegex(ValueError, "diagnosis-width fixture"):
            CncFixtureSet(1, ("window",), (), diagnosis_widths=((700, 3),),
                          provenance="invalid data width")
        with self.assertRaisesRegex(ValueError, "unique numbers"):
            CncFixtureSet(1, ("window",), (), diagnosis_widths=((700, 2), (700, 4)),
                          provenance="duplicate diagnosis")
        with self.assertRaises(ValueError):
            CncFixtureSet(1, ("window",), (), diagnosis_widths=((700, 2),))
        fixture = CncFixtureSet(1, ("window",), (), diagnosis_widths=((700, 6),),
                                provenance="manual diagnosis type")
        self.assertEqual(fixture.diagnosis_widths, ((700, 6),))

    def test_pending_request_is_typed_and_bound_to_due_cycle_and_fixture_revision(self):
        request = CncRequest(42, 8, 3, None, b"input", (2, 1), 4, 9, "fixture audit")
        self.assertEqual((request.fixture_revision, request.submitted_cycle, request.due_cycle), (3, 4, 9))
        with self.assertRaisesRegex(ValueError, "precedes submission"):
            CncRequest(42, 8, 3, None, b"input", (1,), 9, 4, "fixture audit")

    def test_request_contract_accepts_all_seven_cnc_instruction_ids(self):
        for sub_id in (41, 42, 50, 51, 52, 53, 63):
            with self.subTest(sub_id=sub_id):
                request = CncRequest(sub_id, 0, 1, None, b"request", (1,), 2, 3, "fixture")
                self.assertEqual(request.sub_id, sub_id)
                self.assertEqual(request.due_cycle, 3)
