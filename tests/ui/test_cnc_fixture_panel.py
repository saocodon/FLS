"""CNC fixture results remain inspectable in the compact status panel."""
import unittest

from fls.ui.cnc_fixture_model import format_cnc_results, format_cnc_states, fixture_from_json


class CncFixturePanelTests(unittest.TestCase):
    def test_coordinate_result_shows_function_status_length_and_bytes(self):
        text = format_cnc_results((("WINDR/28", "R700", 0, b"\x64\x00\x00\x00"),))
        self.assertIn("WINDR/28 R700", text)
        self.assertIn("completion=0", text)
        self.assertIn("4 bytes", text)
        self.assertIn("64 00 00 00", text)

    def test_large_message_response_is_bounded_in_status(self):
        text = format_cnc_results((("DISPB/41", "A9000", 0, bytes(range(250))),))
        self.assertIn("250 bytes", text)
        self.assertTrue(text.endswith("…"))
        self.assertLess(len(text), 200)

    def test_pending_and_completed_operations_show_fixture_revision(self):
        text = format_cnc_states((("EXIN/42", "pending", 8), ("AXCTL/53", "completed", 9)))
        self.assertIn("EXIN/42 pending · fixture r8", text)
        self.assertIn("AXCTL/53 completed · fixture r9", text)

    def test_all_cnc_sub_families_expose_state_error_completion_and_result_bytes(self):
        states = tuple((name, "completed", 12) for name in (
            "DISPB/41", "EXIN/42", "PSGNL/50", "WINDR/51", "WINDW/52", "AXCTL/53", "PSGN2/63"))
        state_text = format_cnc_states(states)
        self.assertEqual(state_text.count("fixture r12"), 7)
        rows = tuple((name, "R700", 4, b"\x04\x00") for name, _, _ in states)
        result_text = format_cnc_results(rows)
        self.assertEqual(result_text.count("completion=4"), 7)
        self.assertEqual(result_text.count("04 00"), 7)

    def test_editor_json_builds_typed_multi_path_responses(self):
        fixture = fixture_from_json('''{
          "options": ["position", "external-input"],
          "supported_paths": 2,
          "spindle_count": 2,
          "tool_offset_count": 20,
          "tool_offset_system": "machining-center",
          "parameter_widths": {"500": 2},
          "diagnosis_widths": {"700": 2, "701": 6},
          "fine_torque_axes": [1, 4],
          "path_axis_coordinates": [[-5], [25]],
          "provenance": "test fixture",
          "responses": [{"sub_id": 42, "request_hex": "010203", "data_hex": "000102",
            "completion": 3, "detailed_completion": 28, "delay_cycles": 2,
            "effective_cycle": 3, "provenance": "manual test"}]
        }''', revision=7)
        self.assertEqual(fixture.revision, 7)
        self.assertEqual(fixture.path_axis_coordinates, ((-5,), (25,)))
        self.assertEqual(fixture.spindle_count, 2)
        self.assertEqual(fixture.tool_offset_count, 20)
        self.assertEqual(fixture.tool_offset_system, "machining-center")
        self.assertEqual(fixture.parameter_widths, ((500, 2),))
        self.assertEqual(fixture.diagnosis_widths, ((700, 2), (701, 6)))
        self.assertEqual(fixture.fine_torque_axes, (1, 4))
        self.assertEqual(fixture.responses[0].request, bytes((1, 2, 3)))
        self.assertEqual(fixture.responses[0].effective_cycle, 3)
        self.assertEqual(fixture.responses[0].detailed_completion, 28)

    def test_editor_rejects_unknown_fixture_fields(self):
        with self.assertRaisesRegex(ValueError, "Unknown CNC fixture fields"):
            fixture_from_json('{"options": [], "trust_success": true}', revision=1)

    def test_editor_rejects_non_mapping_parameter_widths(self):
        with self.assertRaisesRegex(ValueError, "parameter_widths must map"):
            fixture_from_json('{"options": [], "parameter_widths": [1, 2]}', revision=1)


if __name__ == "__main__":
    unittest.main()
