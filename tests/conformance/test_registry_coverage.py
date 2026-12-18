import ast
import unittest
import json
import re
from pathlib import Path
from fls.instructions.registry import (BASIC_INSTRUCTIONS, CNC_SCHEMAS,
    BASE_SUB_SCHEMAS, DEFERRED_SUBS, EXTENDED_SUB_SCHEMAS, FUNCTIONAL_INSTRUCTIONS, HIEN_SUB_SCHEMAS,
    IMPLEMENTED_SUBS, LEGACY_NOP_SUBS, RUNTIME_DISPATCH_SUBS, get_help, get_sub_help)
from fls.instructions.registry import TRANSFER_SCHEMAS
from fls.compiler.validator import compile_source


class RegistryCoverageTests(unittest.TestCase):
    def test_conformance_manifest_inventories_all_basics_and_sub_ids(self):
        manifest_path = Path(__file__).with_name("manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries = manifest["entries"]
        basics = [entry for entry in entries if entry["kind"] == "basic"]
        subs = [entry for entry in entries if entry["kind"] == "sub"]
        active = [entry for entry in subs if entry["classification"] == "active"]
        legacy = [entry for entry in subs if entry["classification"] == "legacy-nop"]
        self.assertEqual(len(basics), 24)
        self.assertEqual(len(active), 218)
        self.assertEqual(len(legacy), 12)
        self.assertEqual({entry["id"] for entry in subs}, set(FUNCTIONAL_INSTRUCTIONS))
        self.assertEqual({entry["mnemonic"] for entry in basics}, set(BASIC_INSTRUCTIONS))
        for entry in entries:
            with self.subTest(kind=entry["kind"], identifier=entry["id"]):
                self.assertTrue(entry["manual_section"])
                self.assertTrue(entry["manual_pages"])
                self.assertIsInstance(entry["test_references"], list)
                for reference in entry["test_references"]:
                    self.assertTrue((manifest_path.parents[2] / reference).is_file(), reference)
                cnc_profile_subs = {41, 42, 50, 51, 52, 53, 63}
                if entry["kind"] == "sub" and entry["id"] in cnc_profile_subs:
                    expected_fixtures = [f"CNC-SUB-{entry['id']}-PROFILE-{profile}-VALID"
                                         for profile in ("A", "B", "C", "D")]
                    if entry["id"] == 63:
                        expected_fixtures.extend(
                            f"CNC-SUB-63-PROFILE-{profile}-BOUNDARY"
                            for profile in ("A", "B", "C", "D"))
                    if entry["id"] == 50:
                        expected_fixtures.extend(
                            f"CNC-SUB-50-PROFILE-{profile}-BOUNDARY"
                            for profile in ("A", "B", "C", "D"))
                    if entry["id"] == 42:
                        expected_fixtures.extend(
                            f"CNC-SUB-42-PROFILE-{profile}-BOUNDARY"
                            for profile in ("A", "B", "C", "D"))
                    if entry["id"] == 41:
                        expected_fixtures.append("CNC-SUB-41-PROFILE-A-BOUNDARY")
                    if entry["id"] == 51:
                        expected_fixtures.append("CNC-SUB-51-LAST-FIT-RESPONSE-BOUNDARY")
                    if entry["id"] == 52:
                        expected_fixtures.append("CNC-SUB-52-LAST-FIT-DATA-BOUNDARY")
                    if entry["id"] == 53:
                        expected_fixtures.append("CNC-SUB-53-LAST-FIT-CONTROL-BOUNDARY")
                    if entry["id"] in {42, 50, 51, 52, 53, 63}:
                        expected_fixtures.extend(
                            f"CNC-SUB-{entry['id']}-PROFILE-{profile}-ERROR"
                            for profile in ("A", "B", "C", "D"))
                    self.assertEqual(entry["fixture_ids"], expected_fixtures)
                    self.assertTrue(entry["valid_case"])
                    self.assertTrue(entry["profile_case"])
                    self.assertEqual(entry["boundary_case"], entry["id"] in {41, 42, 50, 51, 52, 53, 63})
                    self.assertEqual(entry["error_case"], entry["id"] in {42, 50, 51, 52, 53, 63})
                elif entry["kind"] == "sub" and entry["id"] in {19, 20, 21, 22}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-BCD-19-22-ARITHMETIC"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertTrue(entry["error_case"])
                elif entry["kind"] == "sub" and 319 <= entry["id"] <= 345:
                    self.assertEqual(entry["fixture_ids"], ["CH4-SIGNED-319-345-ARITHMETIC"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertTrue(entry["error_case"])
                elif entry["kind"] == "sub" and 200 <= entry["id"] <= 220:
                    self.assertEqual(entry["fixture_ids"], ["CH4-SIGNED-COMPARE-200-220"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertFalse(entry["error_case"])
                elif entry["kind"] == "sub" and 265 <= entry["id"] <= 276:
                    self.assertEqual(entry["fixture_ids"], ["CH4-FIXED-BITWISE-265-276"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertFalse(entry["error_case"])
                elif entry["kind"] == "sub" and 277 <= entry["id"] <= 292:
                    self.assertEqual(entry["fixture_ids"], ["CH4-BIT-SHIFT-ROTATE-277-292"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertFalse(entry["error_case"])
                elif entry["kind"] == "sub" and 293 <= entry["id"] <= 312:
                    self.assertEqual(entry["fixture_ids"], ["CH4-BIT-SEARCH-COUNT-SET-RESET-293-312"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertEqual(entry["error_case"], entry["id"] <= 304)
                elif entry["kind"] == "sub" and 313 <= entry["id"] <= 318:
                    self.assertEqual(entry["fixture_ids"], ["CH4-BINARY-BCD-CONVERSION-313-318"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertTrue(entry["error_case"])
                elif entry["kind"] == "sub" and entry["id"] in {43, 44, 45, 47}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-FIXED-ARBITRARY-TRANSFER-43-44-45-47"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertEqual(entry["boundary_case"], entry["id"] in {43, 44, 45, 47})
                    self.assertFalse(entry["error_case"])
                elif entry["kind"] == "sub" and 233 <= entry["id"] <= 264:
                    self.assertEqual(entry["fixture_ids"], ["CH4-TABLE-READ-WRITE-SEARCH-EXTREMA-233-264"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertTrue(entry["error_case"])
                elif entry["kind"] == "sub" and 225 <= entry["id"] <= 232:
                    self.assertEqual(entry["fixture_ids"], ["CH4-SETN-EXCHANGE-SWAP-225-232"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertFalse(entry["error_case"])
                elif entry["kind"] == "sub" and entry["id"] in {59, 60, 61, 62}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-CONSTANT-BITWISE-59-62"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertFalse(entry["error_case"])
                elif entry["kind"] == "sub" and entry["id"] in {57, 58}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-EDGE-PULSE-57-58"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertFalse(entry["error_case"])
                elif entry["kind"] == "sub" and entry["id"] in {11, 33}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-PARITY-SHIFT-REGISTER-11-33"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertFalse(entry["error_case"])
                elif entry["kind"] == "sub" and entry["id"] in {36, 37, 38, 39}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-BINARY-ARITHMETIC-36-39"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertTrue(entry["error_case"])
                elif entry["kind"] == "sub" and entry["id"] == 224:
                    self.assertEqual(entry["fixture_ids"], ["CH4-MOVBT-BIT-TRANSFER-224"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertTrue(entry["error_case"])
                elif entry["kind"] == "sub" and entry["id"] in {23, 40}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-CONSTANT-DEFINITION-23-40"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertEqual(entry["error_case"], entry["id"] == 40)
                elif entry["kind"] == "sub" and entry["id"] in {8, 28}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-MOVE-MOVOR-8-28"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertFalse(entry["error_case"])
                elif entry["kind"] == "sub" and entry["id"] in {3, 24, 77}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-TIMER-FAMILY-3-24-77"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertEqual(entry["boundary_case"], entry["id"] in {3, 24, 77})
                    self.assertEqual(entry["error_case"], entry["id"] in {3, 24})
                elif entry["kind"] == "sub" and entry["id"] in {14, 25, 27, 31}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-DECODE-CONVERT-14-25-27-31"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertEqual(entry["boundary_case"], entry["id"] in {14, 25, 27, 31})
                    self.assertEqual(entry["error_case"], entry["id"] in {14, 27, 31})
                elif entry["kind"] == "sub" and entry["id"] in {9, 10, 29, 30}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-CONTROL-REGIONS-9-10-29-30"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertTrue(entry["error_case"])
                elif entry["kind"] == "sub" and entry["id"] in {5, 55, 56, 223}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-COUNTER-FAMILY-5-55-56-223"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertEqual(entry["boundary_case"], entry["id"] in {5, 55, 56, 223})
                    self.assertEqual(entry["error_case"], entry["id"] in {5, 55})
                elif entry["kind"] == "sub" and entry["id"] in {1, 2, 48, 64, 65, 66, 68, 69, 71, 72, 73, 74, 75, 76}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-CONTROL-FLOW-CALL-LABEL-65-76"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertEqual(entry["boundary_case"], entry["id"] in {1, 2, 48, 64, 65, 66, 68, 69, 71, 72, 73, 74, 75, 76})
                    self.assertEqual(entry["error_case"], entry["id"] in {65, 68, 69, 71, 72, 73, 74, 75, 76})
                elif entry["kind"] == "sub" and entry["id"] in {4, 7, 15, 16, 32}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-DECODE-COMPARE-4-7-15-16-32"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertEqual(entry["error_case"], entry["id"] in {4, 7, 15, 16})
                elif entry["kind"] == "sub" and entry["id"] in {6, 26}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-ROTATION-6-26"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertEqual(entry["boundary_case"], entry["id"] in {6, 26})
                    self.assertEqual(entry["error_case"], entry["id"] == 6)
                elif entry["kind"] == "sub" and entry["id"] in {17, 18, 34, 35}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-TABLE-SEARCH-TRANSFER-17-18-34-35"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertEqual(entry["error_case"], entry["id"] in {17, 18, 34, 35})
                elif entry["kind"] == "sub" and entry["id"] in {54, 70, 221, 222}:
                    self.assertEqual(entry["fixture_ids"], ["CH4-STOPWATCH-NOP-54-70-221-222"])
                    self.assertTrue(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertEqual(entry["boundary_case"], entry["id"] in {54, 70, 221, 222})
                    self.assertEqual(entry["error_case"], entry["id"] in {54, 221, 222})
                else:
                    self.assertEqual(entry["fixture_ids"], [])
                    self.assertFalse(entry["valid_case"])
                    self.assertFalse(entry["profile_case"])
                    self.assertFalse(entry["boundary_case"])
                has_manual_fixture = (entry["kind"] == "sub" and
                                      (entry["id"] in {42, 50, 51, 52, 53, 63, 19, 20, 21, 22}
                                       or 200 <= entry["id"] <= 220
                                       or 265 <= entry["id"] <= 276
                                       or 277 <= entry["id"] <= 292
                                       or 293 <= entry["id"] <= 312
                                       or 313 <= entry["id"] <= 318
                                       or entry["id"] in {43, 44, 45, 47}
                                       or 233 <= entry["id"] <= 264
                                       or 225 <= entry["id"] <= 232
                                       or entry["id"] in {59, 60, 61, 62}
                                       or entry["id"] in {57, 58}
                                       or entry["id"] in {11, 33}
                                       or entry["id"] in {36, 37, 38, 39}
                                       or entry["id"] == 224
                                       or entry["id"] in {23, 40}
                                       or entry["id"] in {8, 28}
                                       or entry["id"] in {3, 24, 77}
                                       or entry["id"] in {14, 25, 27, 31}
                                       or entry["id"] in {9, 10, 29, 30}
                                       or entry["id"] in {5, 55, 56, 223}
                                       or entry["id"] in {1, 2, 48, 64, 65, 66, 68, 69, 71, 72, 73, 74, 75, 76}
                                       or entry["id"] in {4, 7, 15, 16, 32}
                                       or entry["id"] in {6, 26}
                                       or entry["id"] in {17, 18, 34, 35}
                                       or entry["id"] in {54, 70, 221, 222}
                                       or 319 <= entry["id"] <= 345))
                if not has_manual_fixture:
                    self.assertFalse(entry["error_case"])
                if entry["status"] == "verified":
                    self.assertTrue(entry["fixture_ids"])
                    self.assertTrue(entry["schema_complete"])
                    self.assertTrue(entry["handler_complete"])
                    self.assertTrue(entry["valid_case"])
                    self.assertTrue(entry["boundary_case"])
                    self.assertTrue(entry["error_case"])
                if entry["kind"] == "basic":
                    self.assertEqual(entry["schema_complete"], entry["id"] in BASIC_INSTRUCTIONS)
                    self.assertEqual(entry["handler_complete"], entry["id"] in BASIC_INSTRUCTIONS)
                elif entry["classification"] == "active":
                    self.assertTrue(entry["test_references"], "active SUB needs a test reference")
                    self.assertTrue(entry["fixture_ids"], "active SUB needs an independent fixture link")
                    self.assertTrue(entry["valid_case"], "active SUB needs an asserted result case")
                    self.assertEqual(entry["schema_complete"],
                        entry["id"] in CNC_SCHEMAS or entry["id"] in HIEN_SUB_SCHEMAS
                        or entry["id"] in BASE_SUB_SCHEMAS or entry["id"] in EXTENDED_SUB_SCHEMAS)
                    self.assertEqual(entry["handler_complete"], entry["id"] in IMPLEMENTED_SUBS)

    def test_sub_test_references_do_not_match_prose_or_python_helper_substrings(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        entries = {entry["id"]: entry for entry in manifest["entries"]
                   if entry["kind"] == "sub"}
        self.assertIn("tests/conformance/test_arithmetic.py", entries[19]["test_references"])
        self.assertEqual(entries[273]["test_references"],
                         ["tests/conformance/test_bit_operations.py"])

    def test_manifest_keeps_sub_runtime_execution_distinct_from_fixture_conformance(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        coverage = manifest["sub_runtime_execution"]
        report = json.loads(Path(__file__).with_name("sub_runtime_execution.json").read_text(encoding="utf-8"))
        self.assertEqual(coverage["active_sub_count"], 218)
        self.assertEqual(coverage["covered_sub_count"], report["covered_sub_count"])
        self.assertEqual(coverage["covered_sub_count"],
                         sum(bool(row["runtime_test_evidence"]) for row in report["sub_ids"]))
        self.assertEqual(coverage["structural_marker_count"], 4)
        self.assertEqual(coverage["covered_with_structural_markers"], 218)
        for sub_id in (64, 71, 75, 76):
            row = next(item for item in report["sub_ids"] if item["sub_id"] == sub_id)
            self.assertTrue(row["structural_test_evidence"])
            self.assertTrue(all(item["evidence_kind"] == "structural-control-flow"
                                for item in row["structural_test_evidence"]))
        self.assertEqual(coverage["uncovered_sub_ids"],
                         [row["sub_id"] for row in report["sub_ids"]
                          if not row["runtime_test_evidence"]])
        self.assertIn("not independent", coverage["scope_note"])

    def test_bcd_fixture_is_linked_to_all_four_arithmetic_subs(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        entries = {row["id"]: row for row in manifest["entries"] if row["kind"] == "sub"}
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-bcd-arithmetic.json").read_text(encoding="utf-8"))
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {19, 20, 21, 22})
        for sub_id in (19, 20, 21, 22):
            with self.subTest(sub_id=sub_id):
                self.assertIn(fixture["fixture_id"], entries[sub_id]["fixture_ids"])
                self.assertTrue(entries[sub_id]["valid_case"])
                self.assertTrue(entries[sub_id]["boundary_case"])
                self.assertTrue(entries[sub_id]["error_case"])

    def test_signed_arithmetic_fixture_is_linked_to_all_width_variants(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        entries = {row["id"]: row for row in manifest["entries"] if row["kind"] == "sub"}
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-signed-arithmetic.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fixture["cases"]), 66)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(319, 346)))
        for sub_id in range(319, 346):
            with self.subTest(sub_id=sub_id):
                self.assertIn(fixture["fixture_id"], entries[sub_id]["fixture_ids"])
                self.assertTrue(entries[sub_id]["valid_case"])
                self.assertTrue(entries[sub_id]["boundary_case"])
                self.assertTrue(entries[sub_id]["error_case"])

    def test_signed_comparison_fixture_is_linked_to_all_relations_and_ranges(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        entries = {row["id"]: row for row in manifest["entries"] if row["kind"] == "sub"}
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-signed-comparisons.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fixture["cases"]), 60)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(200, 221)))
        for sub_id in range(200, 221):
            with self.subTest(sub_id=sub_id):
                self.assertIn(fixture["fixture_id"], entries[sub_id]["fixture_ids"])
                self.assertTrue(entries[sub_id]["valid_case"])
                self.assertTrue(entries[sub_id]["boundary_case"])
                self.assertFalse(entries[sub_id]["error_case"])

    def test_bitwise_fixture_is_linked_to_all_fixed_width_operations(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        entries = {row["id"]: row for row in manifest["entries"] if row["kind"] == "sub"}
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-fixed-bitwise.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fixture["cases"]), 24)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(265, 277)))
        for sub_id in range(265, 277):
            with self.subTest(sub_id=sub_id):
                self.assertIn(fixture["fixture_id"], entries[sub_id]["fixture_ids"])
                self.assertTrue(entries[sub_id]["valid_case"])
                self.assertTrue(entries[sub_id]["boundary_case"])
                self.assertFalse(entries[sub_id]["error_case"])

    def test_shift_rotate_fixture_is_linked_to_every_fixed_and_n_length_variant(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        entries = {row["id"]: row for row in manifest["entries"] if row["kind"] == "sub"}
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-bit-shift-rotate.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fixture["cases"]), 68)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(277, 293)))
        for sub_id in range(277, 293):
            with self.subTest(sub_id=sub_id):
                self.assertIn(fixture["fixture_id"], entries[sub_id]["fixture_ids"])
                self.assertTrue(entries[sub_id]["valid_case"])
                self.assertTrue(entries[sub_id]["boundary_case"])
                self.assertFalse(entries[sub_id]["error_case"])

    def test_bit_search_count_set_reset_fixture_is_linked_to_all_293_to_312_variants(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        entries = {row["id"]: row for row in manifest["entries"] if row["kind"] == "sub"}
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-bit-search-count-set-reset.json").read_text(encoding="utf-8"))
        self.assertEqual(len(fixture["cases"]), 39)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(293, 313)))
        for sub_id in range(293, 313):
            with self.subTest(sub_id=sub_id):
                self.assertIn(fixture["fixture_id"], entries[sub_id]["fixture_ids"])
                self.assertTrue(entries[sub_id]["valid_case"])
                self.assertTrue(entries[sub_id]["boundary_case"])
                self.assertEqual(entries[sub_id]["error_case"], sub_id in set(range(293, 305)))

    def test_independent_nume_numeb_fixture_is_linked_and_classified(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        entries = {row["id"]: row for row in manifest["entries"] if row["kind"] == "sub"}
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-constant-definition-23-40.json").read_text(encoding="utf-8"))
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {23, 40})
        for sub_id in (23, 40):
            with self.subTest(sub_id=sub_id):
                self.assertIn(fixture["fixture_id"], entries[sub_id]["fixture_ids"])
                self.assertTrue(entries[sub_id]["valid_case"])
                self.assertTrue(entries[sub_id]["boundary_case"])
                self.assertEqual(entries[sub_id]["error_case"], sub_id == 40)

    def test_manual_catalog_classifications_are_complete(self):
        self.assertEqual(len(BASIC_INSTRUCTIONS), 24)
        self.assertEqual(len(FUNCTIONAL_INSTRUCTIONS), 230)
        self.assertEqual(sum(x["classification"] == "Active" for x in FUNCTIONAL_INSTRUCTIONS.values()), 218)
        self.assertEqual(len(LEGACY_NOP_SUBS), 12)
        self.assertEqual(DEFERRED_SUBS, set())

    def test_every_active_sub_has_an_explicit_runtime_route(self):
        active = {sub_id for sub_id, item in FUNCTIONAL_INSTRUCTIONS.items()
                  if item["classification"] == "Active"}
        self.assertEqual(active, RUNTIME_DISPATCH_SUBS)

    def test_every_active_sub_has_a_typed_schema_or_instruction_specific_record(self):
        active = {sub_id for sub_id, item in FUNCTIONAL_INSTRUCTIONS.items()
                  if item["classification"] == "Active"}
        schema_ids = (set(CNC_SCHEMAS) | set(HIEN_SUB_SCHEMAS) | set(BASE_SUB_SCHEMAS)
                      | set(EXTENDED_SUB_SCHEMAS) | set(TRANSFER_SCHEMAS))
        self.assertEqual(active, schema_ids)
        for sub_id in active:
            with self.subTest(sub_id=sub_id):
                item = get_sub_help(sub_id)
                self.assertTrue(item["schema_complete"])
                self.assertTrue(item["manual_section"])
                self.assertTrue(item["manual_page"])

    def test_all_detailed_extended_sub_examples_compile(self):
        for sub_id, schema in EXTENDED_SUB_SCHEMAS.items():
            with self.subTest(sub_id=sub_id):
                self.assertTrue(schema.get("example"), "every extended SUB needs a runnable example")
                self.assertTrue(schema.get("expected"), "every extended SUB needs an expected result")
                result = compile_source(schema["example"])
                self.assertTrue(result.valid, result.diagnostics)

    def test_every_active_sub_help_form_has_a_runnable_example_and_expected_result(self):
        active = {sub_id for sub_id, item in FUNCTIONAL_INSTRUCTIONS.items()
                  if item["classification"] == "Active"}
        for sub_id in active:
            with self.subTest(sub_id=sub_id):
                schema = get_sub_help(sub_id)["schema"]
                self.assertTrue(schema and schema.get("example"))
                self.assertTrue(schema.get("expected"))
                result = compile_source(schema["example"])
                self.assertTrue(result.valid, result.diagnostics)

    def test_non_cnc_help_examples_execute_with_their_documented_seed_values(self):
        """Compilation alone misses bad seeds and invalid output/table layouts."""
        from fls.domain.addresses import Address
        from fls.domain.memory import MemoryStore
        from fls.domain.profile import memory_profile
        from fls.engine.session import RuntimeSession

        counter_ids = {5, 55, 223}
        rotation_ids = {6, 26}
        table_ids = {261, 264}
        active = {sub_id for sub_id, item in FUNCTIONAL_INSTRUCTIONS.items()
                  if item["classification"] == "Active"}
        for sub_id in sorted(active - set(CNC_SCHEMAS)):
            with self.subTest(sub_id=sub_id):
                schema = get_sub_help(sub_id)["schema"]
                source = schema["example"]
                compiled = compile_source(source)
                self.assertTrue(compiled.valid, compiled.diagnostics)
                memory = MemoryStore(memory_profile("B").areas)
                session = RuntimeSession(memory=memory)
                session.load(compiled.program, memory, profile_name="B")

                if sub_id in counter_ids:
                    preset = Address("C", 0) if sub_id == 5 else Address("D", 0)
                    current = Address("C", 2) if sub_id == 5 else Address("D", 2 if sub_id == 55 else 4)
                    preset_width = 2 if sub_id in {5, 55} else 4
                    current_width = 2 if sub_id in {5, 55} else 6
                    memory.write(preset, 2, preset_width)
                    memory.write(current, 0, current_width)
                    # CNO=0, up-count, RST=0; generate two rising ACT edges.
                    for bit, value in ((0, False), (1, False), (2, False), (3, False)):
                        session.set_input(Address("X", 0, bit), value)
                    for active_value in (True, False, True):
                        session.set_input(Address("X", 0, 3), active_value)
                        session.run(1)
                    self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
                    self.assertEqual(memory.read(current, 4 if sub_id == 223 else 2), 2)
                    continue

                if sub_id == 6:
                    memory.write(Address("R", 0), 2, 1)
                    memory.write(Address("R", 1), 0x11, 1)
                    controls = (True, False, True, False, True, True)
                    for bit, value in enumerate(controls):
                        session.set_input(Address("X", 0, bit), value)
                elif sub_id == 26:
                    for address, value in ((Address("R", 0), 8),
                                           (Address("R", 1), 1),
                                           (Address("R", 2), 7)):
                        memory.write(address, value, 1)
                    for bit, value in enumerate((False, True, False, True, True)):
                        session.set_input(Address("X", 0, bit), value)
                elif sub_id in table_ids:
                    for offset, value in ((0, -5), (4, 7), (8, 1)):
                        memory.write(Address("D", 100 + offset), value, 4, signed=True)
                    session.set_input(Address("X", 0, 0), True)
                else:
                    for address in sorted(set(re.findall(r"\bX\s*\d+\.\s*\d+\b", source))):
                        session.set_input(Address.parse(address, bit_required=True), True)

                session.run(1)
                if sub_id == 6:
                    self.assertEqual(memory.read(Address("R", 2)), 3)
                    self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
                elif sub_id == 26:
                    self.assertEqual(memory.read(Address("R", 10)), 2)
                    self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
                elif sub_id in table_ids:
                    is_max = sub_id == 261
                    self.assertEqual(memory.read(Address("D", 200), 4, signed=True),
                                     7 if is_max else -5)
                    self.assertEqual(memory.read(Address("D", 204), 2, signed=True),
                                     1 if is_max else 0)
                    self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_every_active_sub_help_schema_has_complete_instruction_fields(self):
        active = {sub_id for sub_id, item in FUNCTIONAL_INSTRUCTIONS.items()
                  if item["classification"] == "Active"}
        required = ("parameters", "condition", "effects", "w1",
                    "availability", "inactive_policy", "reset_policy", "manual",
                    "example", "expected")
        for sub_id in active:
            with self.subTest(sub_id=sub_id):
                schema = get_sub_help(sub_id)["schema"]
                self.assertIsNotNone(schema)
                catalog_entry = FUNCTIONAL_INSTRUCTIONS[sub_id]
                self.assertEqual(schema["mnemonic"], catalog_entry["name"])
                self.assertEqual(list(schema.get("aliases", [])),
                                 list(catalog_entry.get("aliases", [])))
                if isinstance(schema.get("arity"), int):
                    expected_parameters = schema["arity"] - (1 if schema.get("variable_rows") else 0)
                    self.assertEqual(len(schema["parameters"]), expected_parameters)
                for field in required:
                    self.assertIn(field, schema)
                    self.assertIsNotNone(schema[field])
                self.assertIsInstance(schema["parameters"], list)
                controls = schema.get("ordered_st", schema.get("control_pins_st3_to_st0"))
                self.assertIsInstance(controls, list)
                self.assertIsInstance(schema["w1"], dict)
                self.assertIn("section", schema["manual"])
                self.assertTrue(schema["manual"].get("pages"))

    def test_hien_direct_forms_have_complete_manual_help_contracts(self):
        from fls.instructions.registry import get_direct_form_help
        for mnemonic in ("TMR", "DEC"):
            with self.subTest(mnemonic=mnemonic):
                schema = get_direct_form_help(mnemonic)
                for field in ("parameters", "condition", "effects", "w1", "availability",
                              "inactive_policy", "reset_policy", "manual", "example", "expected"):
                    self.assertIn(field, schema)
                    self.assertIsNotNone(schema[field])
                self.assertTrue(compile_source(schema["example"]).valid)

    def test_remaining_timer_counter_search_transfer_and_binary_schemas_match_manual_forms(self):
        expected = {
            17: ("DSCH", ["BYT", "RST", "ACT"], 4, "4.5.14"),
            18: ("XMOV", ["BYT", "RW", "RST", "ACT"], 4, "4.5.8"),
            34: ("DSCHB", ["RST", "ACT"], 5, "4.5.13"),
            35: ("XMOVB", ["RW", "RST", "ACT"], 5, "4.5.7"),
            38: ("MULB", ["RST", "ACT"], 4, "4.10.3"),
            39: ("DIVB", ["RST", "ACT"], 4, "4.10.4"),
            54: ("TMRC", ["ACT"], 3, "4.3.4"),
            55: ("CTRC", ["CNO", "UPD", "RST", "ACT"], 2, "4.4.3"),
            56: ("CTRB", ["CNO", "UPD", "RST", "ACT"], 2, "4.4.2"),
            221: ("TMRST", ["RST", "ACT"], 3, "4.3.5"),
            222: ("TMRSS", ["RST", "ACT"], 3, "4.3.5"),
            223: ("CTRD", ["CNO", "UPDOWN", "RST", "ACT"], 2, "4.4.4"),
        }
        for sub_id, (name, pins, arity, section) in expected.items():
            with self.subTest(sub_id=sub_id):
                schema = EXTENDED_SUB_SCHEMAS[sub_id]
                self.assertEqual(schema["mnemonic"], name)
                self.assertEqual(schema["arity"], arity)
                self.assertEqual([control["pin"] for control in schema["ordered_st"]], pins)
                self.assertEqual(schema["manual"]["section"], section)
                self.assertTrue(schema["manual"]["pages"])
                self.assertIn(sub_id, IMPLEMENTED_SUBS)

    def test_manifest_records_help_example_runtime_smoke_as_non_conformance(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        coverage = manifest["help_example_smoke_coverage"]
        expected = sorted(sub_id for sub_id, item in FUNCTIONAL_INSTRUCTIONS.items()
                          if item["classification"] == "Active" and sub_id not in CNC_SCHEMAS)
        self.assertEqual(coverage["sub_ids"], expected)
        self.assertEqual(coverage["count"], 211)
        self.assertEqual(coverage["status"], "smoke-only")
        self.assertEqual(coverage["oracle_status"], "not-an-independent-conformance-oracle")
        self.assertTrue((Path(__file__).parents[2] / coverage["test_reference"].split("::")[0]).is_file())

    def test_manifest_reconciles_hien_characterization_without_claiming_conformance(self):
        manifest_path = Path(__file__).with_name("manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        hien = manifest["hien_characterization"]
        fixture_path = manifest_path.parents[1] / "fixtures" / "hien" / "manifest.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(hien["fixture"], "tests/fixtures/hien/manifest.json")
        self.assertEqual(hien["source_sha256"], fixture["sha256"])
        self.assertEqual(hien["networks"], fixture["networks"])
        self.assertEqual(hien["distinct_sub_ids"], len(fixture["sub_ids"]))
        self.assertEqual(hien["functional_forms"], len(fixture["sub_ids"]) + 2)
        self.assertEqual(hien["direct_tmr_lines"], fixture["direct_tmr_lines"])
        self.assertEqual(hien["direct_dec_lines"], fixture["direct_dec_lines"])
        self.assertEqual(hien["status"], "provisional-characterization")
        self.assertTrue((manifest_path.parents[2] / hien["expected_values"]).is_file())
        self.assertTrue((manifest_path.parents[2] / hien["runtime_test"]).is_file())
        self.assertIn("not constitute full Chapter 4 conformance", hien["evidence_note"])

    def test_cnc_manifest_indexes_all_123_function_codes_with_cross_profile_results(self):
        manifest_path = Path(__file__).with_name("manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        rows = manifest["cnc_function_codes"]
        catalog_path = manifest_path.parents[2] / "src/fls/resources/help/cnc_function_codes.json"
        catalog_by_code = {item["function_code"]: item for item in
            json.loads(catalog_path.read_text(encoding="utf-8"))["function_codes"]}
        self.assertEqual(len(rows), 123)
        self.assertEqual(len({row["function_code"] for row in rows}), 123)
        for row in rows:
            with self.subTest(function_code=row["function_code"]):
                self.assertTrue(row["manual_section"])
                self.assertTrue(row["manual_pages"])
                self.assertTrue(row["schema_complete"])
                self.assertTrue(row["test_references"])
                self.assertIsInstance(row["candidate_case_tags"], list)
                self.assertTrue(set(row["candidate_case_tags"]) <= {
                    "result-path", "negative-or-error-path", "timing-path",
                    "multi-axis-path", "signed-data-path", "layout-or-range-path",
                    "inactive-path", "profile-path"})
                for reference in row["test_references"]:
                    path, method = reference.split("::", 1)
                    test_source = (manifest_path.parents[2] / path).read_text(encoding="utf-8")
                    self.assertIn(f"def {method}(", test_source, reference)
                self.assertEqual(row["fixture_ids"],
                                 [f"CNC-WINDOW-{row['function_code']}-RESULT"] +
                                 [f"CNC-WINDOW-{row['function_code']}-CONTROL-HEADER-OVERRUN-{profile}"
                                  for profile in ("A", "B", "C", "D")])
                self.assertTrue(row["valid_case"])
                self.assertTrue(row["boundary_case"])
                mapped_errors = catalog_by_code[row["function_code"]]["completion_mapping"]
                mapped_errors = [item for item in mapped_errors if item["code"] != 0]
                self.assertEqual(row["error_case"], bool(mapped_errors))
                self.assertEqual(row["error_applicability"],
                    "manual-completion-mapping" if mapped_errors else "no-nonzero-completion-documented")
                self.assertTrue(row["error_applicability_rationale"])
                self.assertEqual(len(row["error_completion_fixture_evidence"]), len(mapped_errors))
                self.assertTrue(all(set(item["profiles"]) == {"A", "B", "C", "D"}
                                    and item["asserted_outcome"] and item["manual_provenance_required"]
                                    for item in row["error_completion_fixture_evidence"]))
                self.assertTrue(row["profile_case"])
                self.assertEqual(row["status"], "complete-by-applicability")
                self.assertEqual({item["profile"] for item in row["cross_profile_fixture_evidence"]},
                                 {"A", "B", "C", "D"})
                self.assertTrue(row["data_layout_case"])
                self.assertIsNotNone(row["data_layout_test_reference"])
                self.assertEqual(len(row["boundary_fixture_evidence"]), 4)
                self.assertTrue(all(case["assertion_backed"] and case["manual_provenance_literal"]
                                    for case in row["boundary_fixture_evidence"]))
                if row["timing_applicability"] == "low":
                    self.assertEqual(len(row["timing_fixture_evidence"]), 1)
                    self.assertEqual(set(row["timing_fixture_evidence"][0]["profiles"]),
                                     {"A", "B", "C", "D"})
                else:
                    self.assertEqual(row["timing_applicability"], "high")
                    self.assertEqual(row["timing_fixture_evidence"], [])
                self.assertEqual(row["option_error_completion_codes"],
                    [item["code"] for item in mapped_errors
                     if "option" in item["meaning"].casefold()])
                self.assertEqual(row["option_error_case"],
                    bool(row["option_error_completion_codes"]))
                if row["multi_axis_applicability"]:
                    self.assertTrue(row["multi_axis_case"])
                    self.assertTrue(row["multi_axis_fixture_evidence"])
                    self.assertTrue(all(item["assertion_backed"] and
                                        item["manual_provenance_literal"]
                                        for item in row["multi_axis_fixture_evidence"]))
                else:
                    self.assertIsNone(row["multi_axis_case"])
                    self.assertEqual(row["multi_axis_fixture_evidence"], [])
                if row["signedness_applicability"]:
                    self.assertTrue(row["signedness_case"])
                    self.assertTrue(row["signedness_fixture_evidence"])
                    self.assertTrue(all(item["assertion_backed"] and item["manual_provenance_literal"]
                                        and item["signed_value_asserted"]
                                        for item in row["signedness_fixture_evidence"]))
                else:
                    self.assertIsNone(row["signedness_case"])
                    self.assertEqual(row["signedness_fixture_evidence"], [])
                dynamic_evidence = [item for item in row["cross_profile_fixture_evidence"]
                                    if item["test_reference"].endswith(
                                        "test_all_123_window_codes_are_exercised_by_passing_runtime_tests")]
                self.assertEqual(len(dynamic_evidence), 4)
                self.assertTrue(all(item["completion_code"] == 0 and item["assertion_backed"]
                                    and item["manual_provenance_literal"]
                                    for item in dynamic_evidence))

    def test_every_cnc_code_links_to_an_asserted_response_fixture_method(self):
        manifest_path = Path(__file__).with_name("manifest.json")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for row in manifest["cnc_function_codes"]:
            with self.subTest(function_code=row["function_code"]):
                evidence = row["response_fixture_test_evidence"]
                self.assertTrue(evidence)
                self.assertTrue(any(0 in item["fixture_completion_codes"] for item in evidence))
                for item in evidence:
                    self.assertTrue(item["assertion_backed"])
                    path_text, method_name = item["test_reference"].split("::")
                    test_path = manifest_path.parents[2] / path_text
                    self.assertTrue(test_path.is_file())
                    tree = ast.parse(test_path.read_text(encoding="utf-8"))
                    method = next((node for node in ast.walk(tree)
                                   if isinstance(node, ast.FunctionDef)
                                   and node.name == method_name), None)
                    self.assertIsNotNone(method)
                    calls = [node for node in ast.walk(method) if isinstance(node, ast.Call)
                             and isinstance(node.func, ast.Attribute)
                             and node.func.attr.startswith("assert")]
                    self.assertTrue(calls)

    def test_all_basic_operations_have_help_examples_and_manual_pages(self):
        for name in BASIC_INSTRUCTIONS:
            help_item = get_help(name)
            self.assertIsNotNone(help_item)
            self.assertTrue(help_item["example"])
            self.assertTrue(help_item["expected"])
            self.assertIsNotNone(help_item["manual_page"])

    def test_fixed_on_and_off_delay_timer_subs_are_marked_supported(self):
        for sub_id in (24, 77):
            item = get_sub_help(sub_id)
            self.assertEqual(item["support_status"], "implemented")
            self.assertTrue(item["schema_complete"])

    def test_newly_verified_transfer_compare_bit_and_conversion_subs_are_reported_supported(self):
        ids = {7, 11, 17, 18, 27, 33, 34, 35, 43, 44, 45, 47, 50, 54, 55, 56, 57,
               58, 59, 60, 61, 62, 63, 223, 224, *range(200, 221), *range(233, 265), *range(265, 313),
               *range(313, 319)}
        for sub_id in ids:
            with self.subTest(sub_id=sub_id):
                item = get_sub_help(sub_id)
                self.assertEqual(item["support_status"], "implemented")
                self.assertTrue(item["schema_complete"])

    def test_direct_dec_sub_is_reported_as_implemented(self):
        item = get_sub_help(4)
        self.assertEqual(item["support_status"], "implemented")
        self.assertTrue(item["schema_complete"])

    def test_independently_verified_arithmetic_decode_counter_and_transfer_subs(self):
        ids = {3, 5, 6, 8, 9, 10, 14, 15, 16, 19, 20, 21, 22, 23, 25, 26, 28, 29, 30,
               31, 32, 36, 37, 38, 39, 40, 48, 65, 66, 68, 69, 71, 72, 73, 74, 75, 76,
               221, 222, *range(225, 233)}
        for sub_id in ids:
            with self.subTest(sub_id=sub_id):
                item = get_sub_help(sub_id)
                self.assertEqual(item["support_status"], "implemented")
                self.assertTrue(item["schema_complete"])


if __name__ == "__main__": unittest.main()
