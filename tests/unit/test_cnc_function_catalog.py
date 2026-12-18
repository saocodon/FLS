"""Chapter 5 function inventory is source-derived, not an implementation claim."""
import json
from importlib.resources import files
import unittest
from fls.instructions.registry import (BASIC_INSTRUCTIONS, CNC_SCHEMAS,
    FUNCTIONAL_INSTRUCTIONS, INSTRUCTION_METADATA, InstructionMetadata,
    validate_cnc_schemas)


class CncFunctionCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(files("fls.resources").joinpath(
            "help/cnc_function_codes.json").read_text(encoding="utf-8"))

    def test_authoritative_metadata_schema_indexes_basics_and_every_numeric_sub(self):
        self.assertEqual(set(INSTRUCTION_METADATA), set(BASIC_INSTRUCTIONS) | set(FUNCTIONAL_INSTRUCTIONS))
        self.assertTrue(all(isinstance(item, InstructionMetadata)
                            for item in INSTRUCTION_METADATA.values()))
        for name, definition in BASIC_INSTRUCTIONS.items():
            entry = INSTRUCTION_METADATA[name]
            self.assertEqual(entry.aliases, definition.aliases)
            self.assertEqual(entry.typed_operands, definition.operand_types)
            self.assertTrue(entry.complete)
        self.assertTrue(INSTRUCTION_METADATA[345].complete,
                        "SUB 345 has a manual-derived signed arithmetic schema")

    def test_catalog_covers_manual_base_code_direction_and_speed_counts(self):
        rows = self.data["function_codes"]
        self.assertEqual(len(rows), 123)
        self.assertEqual(len({row["function_code"] for row in rows}), 123)
        self.assertEqual(sum(row["direction"] == "read" for row in rows), 72)
        self.assertEqual(sum(row["direction"] == "write" for row in rows), 51)
        self.assertTrue(all(row["description"].strip() for row in rows))
        self.assertTrue(all(row["response_speed"] in {"high", "low"} for row in rows))
        for row in rows:
            if row["function_code"] not in {0, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 160, 164, 165, 166, 167, 168, 169, 170, 171, 172, 173, 200, 201, 202, 227, 228, 229, 230, 231, 324, 325, 326, 327, 328, 59, 60, 74, 75, 76, 90, 91, 138, 139, 150, 151, 152, 153, 154, 155, 156, 206, 207, 211, 226, 232, 249, 321, 323, 395, 396, 431, 436, 437, 438, 433, 409, 442, 413, 414, 428, 329, 330, 367, 434, 333, 397, 366, 429, 430, 432, 335, 427, 163, 423, 424, 425, 426, 420, 334, 331, 332, 440, 439, 441, 422, 419, 421}:
                self.assertEqual((row["manual_section"], row["manual_pages"]),
                                 ("5.3.2", [557, 558, 559]))

    def test_catalog_keeps_untranscribed_semantics_explicit_and_null(self):
        schema_codes = {0, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 160, 164, 165, 166, 167, 168, 169, 170, 171, 172, 173, 200, 201, 202, 227, 228, 229, 230, 231, 324, 325, 326, 327, 328, 59, 60, 74, 75, 76, 90, 91, 138, 139, 150, 151, 152, 153, 154, 155, 156, 206, 207, 211, 226, 232, 249, 321, 323, 395, 396, 431, 436, 437, 438, 433, 409, 442, 413, 414, 428, 329, 330, 367, 434, 333, 397, 366, 429, 430, 432, 335, 427, 163, 423, 424, 425, 426, 420, 334, 331, 332, 440, 439, 441, 422, 419, 421}
        for row in self.data["function_codes"]:
            with self.subTest(function_code=row["function_code"]):
                if row["function_code"] in schema_codes:
                    self.assertEqual(row["schema_status"], "schema-complete")
                    self.assertTrue(row["profile_option_predicate"])
                    self.assertTrue(row["header_data_layout"])
                    self.assertTrue(row["byte_order"])
                    self.assertTrue(row["completion_mapping"])
                else:
                    self.assertEqual(row["schema_status"], "catalog-only")
                    self.assertIsNone(row["profile_option_predicate"])
                    self.assertIsNone(row["header_data_layout"])
                    self.assertIsNone(row["byte_order"])
                    self.assertIsNone(row["completion_mapping"])
        function_28 = next(row for row in self.data["function_codes"]
                           if row["function_code"] == 28)
        self.assertIn("machine position", function_28["description"].lower())
        self.assertEqual(function_28["direction"], "read")
        self.assertEqual(function_28["response_speed"], "high")

    def test_all_seven_cnc_subs_have_control_buffers_and_controller_conditions(self):
        from fls.instructions.registry import CNC_SCHEMAS
        self.assertEqual(set(CNC_SCHEMAS), {41, 42, 50, 51, 52, 53, 63})
        for sub_id, schema in CNC_SCHEMAS.items():
            with self.subTest(sub_id=sub_id):
                self.assertTrue(schema["buffer_ranges"])
                self.assertEqual(schema["availability"]["pmc_variants"], {
                    "first_to_fifth_path_pmc": "functional",
                    "dcs_pmc": "executed_as_nop"})
                self.assertTrue(schema["availability"]["manual_option_condition"])
        self.assertEqual(CNC_SCHEMAS[42]["buffer_ranges"]["basic_bytes"], 4)
        self.assertEqual(CNC_SCHEMAS[42]["buffer_ranges"]["extended_bytes"], 6)
        self.assertEqual(CNC_SCHEMAS[50]["buffer_ranges"]["control_bytes"], 29)
        self.assertEqual(CNC_SCHEMAS[53]["parameters"][0]["allowed_values"],
                         [1, 2, 3, 4] + [p * 1000 + i for p in range(1, 10) for i in range(1, 5)])
        self.assertEqual(CNC_SCHEMAS[63]["buffer_ranges"], {
            "basic_bytes": 9, "extended_bytes": 12, "position_bytes_each": 4})

    def test_common_header_and_path_offset_match_manual_citation(self):
        header = self.data["window_header"]
        self.assertEqual([header[key]["offset"] for key in
                          ("function_code", "completion", "data_length",
                           "data_number", "data_attribute", "data")],
                         [0, 2, 4, 6, 8, 10])
        self.assertEqual(len(self.data["common_completion_codes"]), 9)
        self.assertEqual(self.data["path_offsets"]["offset_per_path_after_first"], 1000)
        self.assertTrue(self.data["path_offsets"]["conditional_on_controller_support"])

    def test_supplemental_windw_152_schema_matches_full_runtime_handler(self):
        row = next(item for item in self.data["supplemental_function_schemas"]
                   if item["function_code"] == 152)
        self.assertEqual(row["mnemonic"], "WINDW")
        self.assertEqual(row["manual_section"], "5.5.13")
        self.assertIn("high byte must be 0", row["header_data_layout"]["input"]["data"])
        self.assertEqual({item["code"] for item in row["completion_mapping"]}, {0, 4, 113})
        self.assertEqual(row["runtime_handler_status"], "implemented")

    def test_registry_requires_complete_metadata_for_all_seven_cnc_subs(self):
        self.assertEqual(set(CNC_SCHEMAS), {41, 42, 50, 51, 52, 53, 63})
        validate_cnc_schemas()
        partial = dict(CNC_SCHEMAS)
        partial.pop(52)
        with self.assertRaisesRegex(ValueError, "inventory mismatch"):
            validate_cnc_schemas(partial)
        incomplete = dict(CNC_SCHEMAS)
        incomplete[52] = {**CNC_SCHEMAS[52], "parameters": []}
        with self.assertRaisesRegex(ValueError, "parameter count"):
            validate_cnc_schemas(incomplete)


if __name__ == "__main__":
    unittest.main()
