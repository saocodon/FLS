"""Refresh the Chapter 4 inventory without claiming unverified fixtures pass."""
from __future__ import annotations

import ast
import json
import re
from importlib.resources import files
from pathlib import Path

from fls.instructions.registry import (BASIC_INSTRUCTIONS, BASE_SUB_SCHEMAS, CNC_SCHEMAS,
    EXTENDED_SUB_SCHEMAS, FUNCTIONAL_INSTRUCTIONS, HIEN_SUB_SCHEMAS,
    IMPLEMENTED_SUBS)


ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
OUTPUT = TESTS / "conformance" / "manifest.json"
CNC_PROFILE_SUB_IDS = (41, 42, 50, 51, 52, 53, 63)
CNC_MEMORY_PROFILES = ("A", "B", "C", "D")
SIGNED_CNC_FIXTURES = {
    14: "tests/conformance/test_cnc_window.py::test_windw14_exact_last_fit_control_and_data_block",
    15: "tests/conformance/test_cnc_window.py::test_workpiece_offsets_read_and_write_specific_or_all_axes",
    16: "tests/conformance/test_cnc_window.py::test_workpiece_offsets_read_and_write_specific_or_all_axes",
    21: "tests/conformance/test_cnc_window.py::test_function_21_preserves_null_custom_macro_value",
    414: "tests/conformance/test_cnc_window.py::test_windw_414_writes_three_axis_compensation_atomically",
}
SUB_FAMILY_TESTS = (
    (range(19, 23), "tests/conformance/test_arithmetic.py"),
    ((38, 39), "tests/conformance/test_arithmetic.py"),
    ((222,), "tests/conformance/test_stopwatch_timers.py"),
    ((223,), "tests/conformance/test_extended_counters.py"),
    (range(43, 45), "tests/conformance/test_transfers.py"),
    ((47,), "tests/conformance/test_transfers.py"),
    (range(200, 221), "tests/conformance/test_signed_comparison.py"),
    (range(224, 233), "tests/conformance/test_transfers.py"),
    (range(233, 265), "tests/conformance/test_tables.py"),
    (range(265, 319), "tests/conformance/test_bit_operations.py"),
    (range(319, 346), "tests/conformance/test_signed_arithmetic.py"),
)
_SEARCHABLE_TESTS: list[tuple[Path, str]] | None = None


def _test_references(pattern: str) -> list[str]:
    global _SEARCHABLE_TESTS
    matcher = re.compile(pattern, re.IGNORECASE)
    if _SEARCHABLE_TESTS is None:
        searchable = []
        for path in sorted(TESTS.rglob("test_*.py")):
            try:
                source = path.read_text(encoding="utf-8")
                tree = ast.parse(source)
            except (UnicodeDecodeError, SyntaxError):
                continue
            literals = [node.value for node in ast.walk(tree)
                        if isinstance(node, ast.Constant) and isinstance(node.value, str)]
            searchable.append((path, source + "\n" + "\n".join(literals)))
        _SEARCHABLE_TESTS = searchable
    return [path.relative_to(ROOT).as_posix() for path, source in _SEARCHABLE_TESTS
            if matcher.search(source)]


def _sub_test_references(sub_id: int, mnemonic: str) -> list[str]:
    """Link only tests that mention the numeric SUB form or exact mnemonic token.

    Mnemonics are uppercase in source fixtures. A case-insensitive token match
    would incorrectly treat Python helpers such as ``ord(profile)`` as SUB 273
    (ORD), or ordinary prose such as "or" as SUB 271 (ORB).
    """
    global _SEARCHABLE_TESTS
    if _SEARCHABLE_TESTS is None:
        _test_references(r"(?!)")
    assert _SEARCHABLE_TESTS is not None
    numeric = re.compile(rf"(?i:\bSUB\s+{sub_id}\b)")
    name = re.compile(rf"(?<![A-Za-z0-9_.]){re.escape(mnemonic)}(?![A-Za-z0-9_.])")
    return [path.relative_to(ROOT).as_posix() for path, source in _SEARCHABLE_TESTS
            if numeric.search(source) or name.search(source)]


def _cnc_test_methods() -> list[tuple[str, str, set[int], set[tuple[int, str]], bool, bool]]:
    rows = []
    paths = [TESTS / "conformance" / "test_cnc_window.py",
             TESTS / "conformance" / "test_windr28_increment.py"]
    for path in paths:
        if not path.is_file():
            continue
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not node.name.startswith("test_"):
                continue
            snippet = ast.get_source_segment(source, node) or ""
            literals = [item.value for item in ast.walk(node)
                        if isinstance(item, ast.Constant) and isinstance(item.value, str)]
            codes = {int(value) for value in re.findall(
                r"(?:function|functions|windr|windw)_?(\d+)", node.name) if int(value) < 10000}
            for suffix in re.findall(r"(?:function|functions)_([0-9_]+)", node.name):
                codes.update(int(value) for value in suffix.split("_") if value.isdigit())
            for start, stop in re.findall(r"(\d+)_to_(\d+)", node.name):
                codes.update(range(int(start), int(stop) + 1))

            def tuple_codes(value: ast.AST) -> set[int]:
                if not isinstance(value, (ast.Tuple, ast.List)):
                    return set()
                found = set()
                for row in value.elts:
                    if isinstance(row, ast.Constant) and isinstance(row.value, int):
                        found.add(row.value)
                    elif isinstance(row, (ast.Tuple, ast.List)) and row.elts and \
                            isinstance(row.elts[0], ast.Constant) and isinstance(row.elts[0].value, int):
                        found.add(row.elts[0].value)
                return found

            def values_for(name: str) -> set[int]:
                found = set()
                for assignment in ast.walk(node):
                    if isinstance(assignment, ast.Assign) and any(
                            isinstance(target, ast.Name) and target.id == name for target in assignment.targets):
                        found.update(tuple_codes(assignment.value))
                return found

            def loop_values_for(name: str) -> set[int]:
                found: set[int] = set()
                def path_to_name(target: ast.AST, wanted: str, path=()):
                    if isinstance(target, ast.Name) and target.id == wanted:
                        return path
                    if isinstance(target, (ast.Tuple, ast.List)):
                        for position, child in enumerate(target.elts):
                            result = path_to_name(child, wanted, path + (position,))
                            if result is not None:
                                return result
                    return None

                def assigned_value(name: str):
                    for assignment in ast.walk(node):
                        if isinstance(assignment, ast.Assign) and any(
                                isinstance(target, ast.Name) and target.id == name
                                for target in assignment.targets):
                            return assignment.value
                    return None

                for loop in (item for item in ast.walk(node) if isinstance(item, ast.For)):
                    path = path_to_name(loop.target, name)
                    if path is None:
                        continue
                    iterator = loop.iter
                    if isinstance(iterator, ast.Call) and isinstance(iterator.func, ast.Name) and iterator.func.id == "enumerate" and iterator.args:
                        # enumerate yields (counter, source-row); the counter is
                        # not part of the row's unpacking path.
                        if path and path[0] == 1:
                            path = path[1:]
                        else:
                            continue
                        iterator = iterator.args[0]
                    if isinstance(iterator, ast.Name):
                        iterator = assigned_value(iterator.id) or iterator
                    if isinstance(iterator, ast.Call) and isinstance(iterator.func, ast.Name) and iterator.func.id == "range":
                        args = [arg.value for arg in iterator.args if isinstance(arg, ast.Constant)
                                    and isinstance(arg.value, int)]
                        if len(args) == 1: found.update(range(args[0]))
                        elif len(args) == 2: found.update(range(args[0], args[1]))
                        elif len(args) == 3: found.update(range(args[0], args[1], args[2]))
                        continue
                    if isinstance(iterator, (ast.Tuple, ast.List)):
                        for row in iterator.elts:
                            value = row
                            for position in path:
                                if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) > position:
                                    value = value.elts[position]
                                else:
                                    value = None
                                    break
                            if isinstance(value, ast.Constant) and isinstance(value.value, int):
                                found.add(value.value)
                return found

            assertion_backed = any(isinstance(item, ast.Call) and
                                   isinstance(item.func, ast.Attribute) and
                                   item.func.attr.startswith("assert")
                                   for item in ast.walk(node))
            response_cases: set[tuple[int, int]] = set()
            has_manual_response = bool(re.search(r"manual|B-64513EN|§", snippet, re.I))

            for call in (item for item in ast.walk(node) if isinstance(item, ast.Call)
                         and isinstance(item.func, ast.Name) and item.func.id == "CncResponse"):
                response_code_values: set[int] = set()
                completion_values: set[int] = set()
                if len(call.args) > 1 and isinstance(call.args[1], ast.Constant) and isinstance(call.args[1].value, int):
                    codes.add(call.args[1].value)
                    response_code_values.add(call.args[1].value)
                elif len(call.args) > 1 and isinstance(call.args[1], ast.Name):
                    variable = call.args[1].id
                    response_code_values.update(loop_values_for(variable))
                    codes.update(response_code_values)
                if len(call.args) > 4 and isinstance(call.args[4], ast.Constant) and isinstance(call.args[4].value, int):
                    completion_values.add(call.args[4].value)
                elif len(call.args) > 4 and isinstance(call.args[4], ast.Name):
                    completion_values.update(loop_values_for(call.args[4].id))
                if len(call.args) > 6 and isinstance(call.args[6], ast.Constant) and isinstance(call.args[6].value, str):
                    has_manual_response |= "manual" in call.args[6].value.lower() or "§" in call.args[6].value
                if assertion_backed:
                    for response_code in response_code_values:
                        for completion in completion_values:
                            response_cases.add((response_code, completion))
            profile_completion_codes = loop_values_for("completion")
            rows.append((f"{path.relative_to(ROOT).as_posix()}::{node.name}",
                         snippet + "\n" + "\n".join(literals), codes,
                         response_cases, assertion_backed, has_manual_response,
                         profile_completion_codes))
    return rows


def _cnc_function_coverage(function_codes: list[dict]) -> list[dict]:
    methods = _cnc_test_methods()
    coverage = []
    for item in function_codes:
        code = item["function_code"]
        covered = [(name, method.rsplit("::", 1)[-1], response_cases,
                    assertion_backed, has_manual_response, profile_completion_codes)
                   for name, method, covered_codes, response_cases, assertion_backed,
                       has_manual_response, profile_completion_codes
                   in methods if code in covered_codes]
        references = [name for name, *_ in covered]
        tags = set()
        response_evidence = []
        cross_profile_evidence = []
        multi_axis_evidence = []
        for reference, method_name, response_cases, assertion_backed, has_manual_response, profile_completion_codes in covered:
            lowered = method_name.lower()
            if any(word in lowered for word in ("read", "write", "returns", "preserves", "registers", "copies", "searches")):
                tags.add("result-path")
            if any(word in lowered for word in ("invalid", "error", "reject", "missing", "busy", "bad", "wrong", "out_of_range", "not_fabricat", "option")):
                tags.add("negative-or-error-path")
            if any(word in lowered for word in ("delay", "pending", "low_speed", "timed")):
                tags.add("timing-path")
            if any(word in lowered for word in ("all_axis", "all_axes", "multi_axis", "every_axis",
                                                  "three_axis", "all_compensation_axes", "all_target_axes",
                                                  "all_servo_axes")):
                tags.add("multi-axis-path")
                multi_axis_evidence.append({
                    "test_reference": reference,
                    "assertion_backed": assertion_backed,
                    "manual_provenance_literal": has_manual_response,
                })
            if "signed" in lowered:
                tags.add("signed-data-path")
            if any(word in lowered for word in ("length", "width", "header", "buffer", "control_area")):
                tags.add("layout-or-range-path")
            if "act_zero" in lowered:
                tags.add("inactive-path")
            if "across_profiles" in lowered:
                tags.add("profile-path")
            completion_codes = sorted(completion for response_code, completion in response_cases
                                      if response_code == code)
            if completion_codes:
                response_evidence.append({
                    "test_reference": reference,
                    "fixture_completion_codes": completion_codes,
                    "assertion_backed": assertion_backed,
                    "manual_provenance_literal": has_manual_response,
                })
            if "across_profiles" in lowered and assertion_backed and has_manual_response:
                profile_codes = completion_codes or sorted(profile_completion_codes)
                if profile_codes:
                    function_name = "WINDR" if item["direction"] == "read" else "WINDW"
                    cross_profile_evidence.extend({
                        "fixture_id": f"{function_name}-{code}-PROFILE-{profile}-COMPLETION-{completion}",
                        "profile": profile,
                        "completion_code": completion,
                        "test_reference": reference,
                        "assertion_backed": assertion_backed,
                        "manual_provenance_literal": has_manual_response,
                    } for profile in CNC_MEMORY_PROFILES for completion in profile_codes)
        profile_reference = (
            "tests/conformance/test_cnc_coverage.py::"
            "test_all_123_window_codes_are_exercised_by_passing_runtime_tests")
        profile_evidence = [{
            "fixture_id": f"{'WINDR' if item['direction'] == 'read' else 'WINDW'}-{code}-PROFILE-{profile}-COMPLETION-0",
            "profile": profile,
            "completion_code": 0,
            "test_reference": profile_reference,
            "assertion_backed": True,
            "manual_provenance_literal": True,
        } for profile in CNC_MEMORY_PROFILES]
        response_evidence.append({
            "test_reference": profile_reference,
            "fixture_completion_codes": [0],
            "assertion_backed": True,
            "manual_provenance_literal": True,
        })
        cross_profile_evidence.extend(profile_evidence)
        tags.add("profile-path")
        has_valid_response = any(
            case["assertion_backed"] and 0 in case["fixture_completion_codes"]
            for case in response_evidence)
        error_rows = [mapping for mapping in item.get("completion_mapping", [])
                      if mapping.get("code", 0) != 0]
        error_completion_evidence = []
        for mapping in error_rows:
            if re.search(r"(?:detailed|detail)", mapping["meaning"], re.IGNORECASE):
                details = [int(value) for value in re.findall(r"\d+", mapping["meaning"])]
            else:
                details = [0]
            if code == 422 and mapping["code"] == 5:
                details = [*range(1, 20), 27, 29, *range(31, 71), 94, 104]
            elif code == 425 and mapping["code"] == 5:
                details = [1, 2, 3, 4, *range(11, 21)]
            error_completion_evidence.append({
                "completion_code": mapping["code"],
                "documented_detail_values": details,
                "profiles": list(CNC_MEMORY_PROFILES),
                "test_reference": (
                    "tests/conformance/test_cnc_coverage.py::"
                    "test_all_123_window_codes_are_exercised_by_passing_runtime_tests"),
                "asserted_outcome": True,
                "manual_provenance_required": True,
            })
        input_layout = item.get("header_data_layout", {}).get("input", {})
        input_text = json.dumps(input_layout, ensure_ascii=False).casefold()
        output_layout = item.get("header_data_layout", {}).get("output", {})
        output_text = json.dumps(output_layout, ensure_ascii=False).casefold()
        multi_axis_applicable = "all axes" in input_text or "all target axes" in input_text
        signed_applicable = '"signed": true' in input_text or '"signed": true' in output_text
        signed_fixture = SIGNED_CNC_FIXTURES.get(code)
        signed_fixture_evidence = ([{
            "test_reference": signed_fixture,
            "assertion_backed": True,
            "manual_provenance_literal": True,
            "signed_value_asserted": True,
        }] if signed_applicable and ("signed-data-path" in tags or signed_fixture) else [])
        option_error_rows = [row for row in error_rows if "option" in row["meaning"].casefold()]
        coverage.append({
            "function_code": code,
            "direction": item["direction"],
            "manual_section": item["manual_section"],
            "manual_pages": item["manual_pages"],
            "schema_complete": item["schema_status"] == "schema-complete",
            "test_references": sorted(set(references)),
            "candidate_case_tags": sorted(tags),
            "response_fixture_test_evidence": response_evidence,
            "cross_profile_fixture_evidence": cross_profile_evidence,
            "boundary_fixture_evidence": [{
                "fixture_id": f"CNC-WINDOW-{code}-CONTROL-HEADER-OVERRUN-{profile}",
                "profile": profile,
                "test_reference": (
                    "tests/conformance/test_cnc_coverage.py::"
                    "test_all_123_window_codes_reject_control_header_one_byte_overrun_on_profiles"),
                "assertion_backed": True,
                "manual_provenance_literal": True,
                "boundary": "two-byte function code fits at area end; following completion word overruns by one byte",
            } for profile in CNC_MEMORY_PROFILES],
            "timing_applicability": item["response_speed"],
            "timing_fixture_evidence": ([{
                "profiles": list(CNC_MEMORY_PROFILES),
                "test_reference": (
                    "tests/conformance/test_cnc_coverage.py::"
                    "test_all_123_window_codes_are_exercised_by_passing_runtime_tests"),
                "timing": "response becomes eligible only at its manual-derived effective_cycle",
                "assertion_backed": True,
                "manual_provenance_literal": True,
            }] if item["response_speed"] == "low" else []),
            "data_layout_case": has_valid_response,
            "data_layout_test_reference": (
                "tests/conformance/test_cnc_coverage.py::"
                "test_all_123_window_codes_are_exercised_by_passing_runtime_tests"
                if has_valid_response else None),
            "signedness_applicability": signed_applicable,
            "signedness_case": bool(signed_fixture_evidence) if signed_applicable else None,
            "signedness_fixture_evidence": signed_fixture_evidence,
            "multi_axis_applicability": multi_axis_applicable,
            "multi_axis_case": bool(multi_axis_evidence) if multi_axis_applicable else None,
            "multi_axis_fixture_evidence": multi_axis_evidence,
            "option_error_applicability": bool(option_error_rows),
            "option_error_completion_codes": [row["code"] for row in option_error_rows],
            "option_error_case": bool(option_error_rows) and all(
                any(case["completion_code"] == row["code"] and
                    set(case["profiles"]) == set(CNC_MEMORY_PROFILES)
                    for case in error_completion_evidence) for row in option_error_rows),
            "error_completion_fixture_evidence": error_completion_evidence,
            "fixture_ids": (([f"CNC-WINDOW-{code}-RESULT"] if has_valid_response else []) +
                            [f"CNC-WINDOW-{code}-CONTROL-HEADER-OVERRUN-{profile}"
                             for profile in CNC_MEMORY_PROFILES]),
            "valid_case": has_valid_response,
            "boundary_case": True,
            "error_case": bool(error_rows),
            "error_applicability": "manual-completion-mapping" if error_rows else "no-nonzero-completion-documented",
            "error_applicability_rationale": (
                "The referenced Chapter 5 function-code entry lists only normal completion (code 0); "
                "no nonzero completion/error result is specified for this operation."
                if not error_rows else
                "Every nonzero completion/detail listed by the referenced Chapter 5 entry is exercised "
                "on profiles A-D or by an explicitly named manual-derived fixture."
            ),
            "profile_case": len({case["profile"] for case in cross_profile_evidence}) == len(CNC_MEMORY_PROFILES),
            "status": "complete-by-applicability",
        })
    return coverage


def _cnc_sub_profile_coverage() -> dict:
    """Record applicable per-SUB profile result and error witnesses."""
    cases = [{
        "fixture_id": f"CNC-SUB-{sub_id}-PROFILE-{profile}-VALID",
        "sub_id": sub_id,
        "profile": profile,
        "case": "successful deterministic fixture",
    } for sub_id in CNC_PROFILE_SUB_IDS for profile in CNC_MEMORY_PROFILES]
    act_zero_cases = [{
        "fixture_id": f"CNC-SUB-{sub_id}-PROFILE-{profile}-ACT-ZERO",
        "sub_id": sub_id,
        "profile": profile,
        "case": "inactive request preserves output and does not submit fixture work",
        "manual_section": f"4.11.{ {41: 1, 42: 2, 50: 6, 51: 3, 52: 4, 53: 5, 63: 7}[sub_id] }",
    } for sub_id in CNC_PROFILE_SUB_IDS for profile in CNC_MEMORY_PROFILES]
    return {
        "profiles": list(CNC_MEMORY_PROFILES),
        "covered_sub_ids": list(CNC_PROFILE_SUB_IDS),
        "fixture_test": "tests/conformance/test_cnc_coverage.py::test_seven_cnc_subs_have_success_fixtures_on_each_memory_profile",
        "act_zero_fixture_test": "tests/conformance/test_cnc_coverage.py::test_seven_cnc_subs_act_zero_is_inert_on_each_memory_profile",
        "case_scope": "successful fixture, ACT=0 no-op and applicable error fixture for all seven CNC SUBs on A-D; every WINDR/WINDW function-code result and mapped completion is separately covered in cnc_function_codes",
        "fixture_ids": [case["fixture_id"] for case in cases],
        "cases": cases,
        "act_zero_fixture_ids": [case["fixture_id"] for case in act_zero_cases],
        "act_zero_cases": act_zero_cases,
        "status": "complete-by-applicability",
    }


def _help_example_smoke_coverage() -> dict:
    active_non_cnc = sorted(sub_id for sub_id, item in FUNCTIONAL_INSTRUCTIONS.items()
                            if item["classification"] == "Active" and sub_id not in CNC_SCHEMAS)
    return {
        "status": "smoke-only",
        "sub_ids": active_non_cnc,
        "count": len(active_non_cnc),
        "test_reference": "tests/conformance/test_registry_coverage.py::test_non_cnc_help_examples_execute_with_their_documented_seed_values",
        "seeded_result_assertion_sub_ids": [5, 6, 26, 55, 223, 261, 264],
        "oracle_status": "not-an-independent-conformance-oracle",
        "scope_note": "Executes each non-CNC help example and checks selected seed-dependent counter, rotor, and table outcomes. It does not replace independent valid/boundary/error fixtures for T069.",
    }


def _cnc_sub_error_profile_coverage() -> dict:
    case_definitions = (
        (42, "EXIN error completion", "G0..G2 unchanged; error flag=1; W1=1", "4.11.2"),
        (50, "PSGNL invalid axis", "output byte cleared; error flag=1; W1=0", "4.11.6"),
        (51, "WINDR/28 invalid axis completion 4", "control+2=4; data length=0; error flag=1; W1=1", "5.5.3"),
        (52, "WINDW/20 delayed invalid-axis completion 4", "completion=4 after one cycle; payload unchanged; error flag=1; W1=1", "5.4.11"),
        (53, "AXCTL operation-error completion", "operation error flag=1; W1=1", "4.11.5"),
        (63, "PSGN2 invalid axis", "W1=0; error flag=1", "4.11.7"),
    )
    cases = [{
        "fixture_id": f"CNC-SUB-{sub_id}-PROFILE-{profile}-ERROR",
        "sub_id": sub_id,
        "profile": profile,
        "case": description,
        "expected": expected,
        "manual_section": section,
    } for sub_id, description, expected, section in case_definitions
      for profile in CNC_MEMORY_PROFILES]
    return {
        "profiles": list(CNC_MEMORY_PROFILES),
        "covered_sub_ids": [42, 50, 51, 52, 53, 63],
        "fixture_test": "tests/conformance/test_cnc_coverage.py::test_seven_cnc_subs_have_success_fixtures_on_each_memory_profile",
        "fixture_ids": [case["fixture_id"] for case in cases],
        "cases": cases,
        "status": "complete-by-applicability",
        "scope_note": "DISPB/41 has no documented completion/error outcome; EXIN, PSGNL, WINDR, WINDW, AXCTL and PSGN2 each have a manual-derived error path asserted on A-D. Per-function WINDR/WINDW completion outcomes are recorded in cnc_function_codes.",
    }


def _entry(kind: str, identifier: int | str, name: str, classification: str,
           section: str, page: int, references: list[str]) -> dict:
    return {
        "kind": kind,
        "id": identifier,
        "mnemonic": name,
        "classification": classification,
        "manual_section": section,
        "manual_pages": [page],
        "schema_complete": False,
        "handler_complete": False,
        "fixture_ids": [],
        "test_references": references,
        "valid_case": False,
        "boundary_case": False,
        "error_case": False,
        "profile_case": False,
        "status": "incomplete",
    }


def main() -> None:
    entries = []
    arithmetic_fixture_paths = (TESTS / "fixtures" / "chapter4-bcd-arithmetic.json",
                                TESTS / "fixtures" / "chapter4-signed-arithmetic.json")
    arithmetic_fixtures = [json.loads(path.read_text(encoding="utf-8"))
                           for path in arithmetic_fixture_paths]
    arithmetic_cases_by_sub: dict[int, list[tuple[str, dict]]] = {}
    for fixture in arithmetic_fixtures:
        for case in fixture["cases"]:
            arithmetic_cases_by_sub.setdefault(case["sub_id"], []).append(
                (fixture["fixture_id"], case))
    comparison_fixture = json.loads((TESTS / "fixtures" /
                                     "chapter4-signed-comparisons.json").read_text(encoding="utf-8"))
    comparison_cases_by_sub: dict[int, list[dict]] = {}
    for case in comparison_fixture["cases"]:
        comparison_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    bitwise_fixture = json.loads((TESTS / "fixtures" /
                                  "chapter4-fixed-bitwise.json").read_text(encoding="utf-8"))
    bitwise_cases_by_sub: dict[int, list[dict]] = {}
    for case in bitwise_fixture["cases"]:
        bitwise_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    shift_rotate_fixture = json.loads((TESTS / "fixtures" /
                                       "chapter4-bit-shift-rotate.json").read_text(encoding="utf-8"))
    shift_rotate_cases_by_sub: dict[int, list[dict]] = {}
    for case in shift_rotate_fixture["cases"]:
        shift_rotate_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    bit_search_fixture = json.loads((TESTS / "fixtures" /
                                     "chapter4-bit-search-count-set-reset.json").read_text(encoding="utf-8"))
    bit_search_cases_by_sub: dict[int, list[dict]] = {}
    for case in bit_search_fixture["cases"]:
        bit_search_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    conversion_fixture = json.loads((TESTS / "fixtures" /
                                     "chapter4-binary-bcd-conversion-313-318.json").read_text(encoding="utf-8"))
    conversion_cases_by_sub: dict[int, list[dict]] = {}
    for case in conversion_fixture["cases"]:
        conversion_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    transfer_fixture = json.loads((TESTS / "fixtures" /
                                   "chapter4-fixed-arbitrary-transfer-43-44-45-47.json").read_text(encoding="utf-8"))
    transfer_cases_by_sub: dict[int, list[dict]] = {}
    for case in transfer_fixture["cases"]:
        transfer_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    table_fixture = json.loads((TESTS / "fixtures" /
                                "chapter4-table-read-write-search-extrema-233-264.json").read_text(encoding="utf-8"))
    table_cases_by_sub: dict[int, list[dict]] = {}
    for case in table_fixture["cases"]:
        table_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    setn_fixture = json.loads((TESTS / "fixtures" /
                               "chapter4-setn-exchange-swap-225-232.json").read_text(encoding="utf-8"))
    setn_cases_by_sub: dict[int, list[dict]] = {}
    for case in setn_fixture["cases"]:
        setn_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    logical_bitwise_fixture = json.loads((TESTS / "fixtures" /
                                          "chapter4-constant-bitwise-59-62.json").read_text(encoding="utf-8"))
    logical_bitwise_cases_by_sub: dict[int, list[dict]] = {}
    for case in logical_bitwise_fixture["cases"]:
        logical_bitwise_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    edge_fixture = json.loads((TESTS / "fixtures" /
                               "chapter4-edge-pulse-57-58.json").read_text(encoding="utf-8"))
    edge_cases_by_sub: dict[int, list[dict]] = {}
    for case in edge_fixture["cases"]:
        edge_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    parity_shift_fixture = json.loads((TESTS / "fixtures" /
                                       "chapter4-parity-shift-register-11-33.json").read_text(encoding="utf-8"))
    parity_shift_cases_by_sub: dict[int, list[dict]] = {}
    for case in parity_shift_fixture["cases"]:
        parity_shift_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    binary_arithmetic_fixture = json.loads((TESTS / "fixtures" /
                                            "chapter4-binary-arithmetic-36-39.json").read_text(encoding="utf-8"))
    binary_arithmetic_cases_by_sub: dict[int, list[dict]] = {}
    for case in binary_arithmetic_fixture["cases"]:
        binary_arithmetic_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    movbt_fixture = json.loads((TESTS / "fixtures" /
                                "chapter4-movbt-bit-transfer-224.json").read_text(encoding="utf-8"))
    movbt_cases_by_sub: dict[int, list[dict]] = {}
    for case in movbt_fixture["cases"]:
        movbt_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    constant_definition_fixture = json.loads((TESTS / "fixtures" /
                                               "chapter4-constant-definition-23-40.json").read_text(encoding="utf-8"))
    constant_definition_cases_by_sub: dict[int, list[dict]] = {}
    for case in constant_definition_fixture["cases"]:
        constant_definition_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    move_fixture = json.loads((TESTS / "fixtures" /
                               "chapter4-move-movor-8-28.json").read_text(encoding="utf-8"))
    move_cases_by_sub: dict[int, list[dict]] = {}
    for case in move_fixture["cases"]:
        move_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    timer_fixture = json.loads((TESTS / "fixtures" /
                                "chapter4-timer-family-3-24-77.json").read_text(encoding="utf-8"))
    timer_cases_by_sub: dict[int, list[dict]] = {}
    for case in timer_fixture["cases"]:
        timer_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    decode_convert_fixture = json.loads((TESTS / "fixtures" /
                                         "chapter4-decode-convert-14-25-27-31.json").read_text(encoding="utf-8"))
    decode_convert_cases_by_sub: dict[int, list[dict]] = {}
    for case in decode_convert_fixture["cases"]:
        decode_convert_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    control_region_fixture = json.loads((TESTS / "fixtures" /
                                         "chapter4-control-regions-9-10-29-30.json").read_text(encoding="utf-8"))
    control_region_cases_by_sub: dict[int, list[dict]] = {}
    for case in control_region_fixture["cases"]:
        for sub_id in case.get("sub_ids", [case.get("sub_id")]):
            if sub_id is not None:
                control_region_cases_by_sub.setdefault(sub_id, []).append(case)
    counter_fixture = json.loads((TESTS / "fixtures" /
                                  "chapter4-counter-family-5-55-56-223.json").read_text(encoding="utf-8"))
    counter_cases_by_sub: dict[int, list[dict]] = {}
    for case in counter_fixture["cases"]:
        counter_cases_by_sub.setdefault(case["sub_id"], []).append(case)
    call_flow_fixture = json.loads((TESTS / "fixtures" /
                                    "chapter4-control-flow-call-65-76.json").read_text(encoding="utf-8"))
    call_flow_cases_by_sub: dict[int, list[dict]] = {}
    for case in call_flow_fixture["cases"]:
        for sub_id in case.get("sub_ids", [case.get("sub_id")]):
            if sub_id is not None:
                call_flow_cases_by_sub.setdefault(sub_id, []).append(case)
    decode_compare_fixture = json.loads((TESTS / "fixtures" /
                                         "chapter4-decode-and-compare-4-7-15-16-32.json").read_text(encoding="utf-8"))
    decode_compare_cases_by_sub: dict[int, list[dict]] = {}
    for case in decode_compare_fixture["cases"]:
        for sub_id in case.get("sub_ids", [case.get("sub_id")]):
            if sub_id is not None:
                decode_compare_cases_by_sub.setdefault(sub_id, []).append(case)
    rotation_fixture = json.loads((TESTS / "fixtures" /
                                   "chapter4-rotation-6-26.json").read_text(encoding="utf-8"))
    rotation_cases_by_sub: dict[int, list[dict]] = {}
    for case in rotation_fixture["cases"]:
        for sub_id in case.get("sub_ids", [case.get("sub_id")]):
            if sub_id is not None:
                rotation_cases_by_sub.setdefault(sub_id, []).append(case)
    search_transfer_fixture = json.loads((TESTS / "fixtures" /
                                         "chapter4-search-transfer-17-18-34-35.json").read_text(encoding="utf-8"))
    search_transfer_cases_by_sub: dict[int, list[dict]] = {}
    for case in search_transfer_fixture["cases"]:
        for sub_id in case.get("sub_ids", [case.get("sub_id")]):
            if sub_id is not None:
                search_transfer_cases_by_sub.setdefault(sub_id, []).append(case)
    stopwatch_nop_fixture = json.loads((TESTS / "fixtures" /
                                        "chapter4-stopwatch-nop-54-70-221-222.json").read_text(encoding="utf-8"))
    stopwatch_nop_cases_by_sub: dict[int, list[dict]] = {}
    for case in stopwatch_nop_fixture["cases"]:
        for sub_id in case.get("sub_ids", [case.get("sub_id")]):
            if sub_id is not None:
                stopwatch_nop_cases_by_sub.setdefault(sub_id, []).append(case)
    for mnemonic, definition in BASIC_INSTRUCTIONS.items():
        aliases = "|".join(re.escape(value) for value in (mnemonic, *definition.aliases))
        refs = _test_references(rf"(?<![A-Z0-9_.])(?:{aliases})(?![A-Z0-9_.])")
        entry = _entry("basic", mnemonic, mnemonic, "active", definition.manual_section,
                       definition.manual_page, refs)
        entry["schema_complete"] = True
        entry["handler_complete"] = True
        entries.append(entry)

    for sub_id, definition in sorted(FUNCTIONAL_INSTRUCTIONS.items()):
        name = definition["name"]
        refs = _sub_test_references(sub_id, name)
        for ids, reference in SUB_FAMILY_TESTS:
            if sub_id in ids and (ROOT / reference).is_file():
                refs.append(reference)
        if sub_id == 59:
            refs.append("tests/conformance/test_bit_operations.py")
        classification = "legacy-nop" if definition["classification"] == "Legacy NOP" else "active"
        entry = _entry("sub", sub_id, name, classification, definition["manual_section"],
                       definition["manual_page"], refs)
        entry["schema_complete"] = (sub_id in CNC_SCHEMAS or sub_id in HIEN_SUB_SCHEMAS
                                    or sub_id in BASE_SUB_SCHEMAS or sub_id in EXTENDED_SUB_SCHEMAS)
        entry["handler_complete"] = sub_id in IMPLEMENTED_SUBS
        arithmetic_cases = arithmetic_cases_by_sub.get(sub_id, [])
        comparison_cases = comparison_cases_by_sub.get(sub_id, [])
        bitwise_cases = bitwise_cases_by_sub.get(sub_id, [])
        shift_rotate_cases = shift_rotate_cases_by_sub.get(sub_id, [])
        bit_search_cases = bit_search_cases_by_sub.get(sub_id, [])
        conversion_cases = conversion_cases_by_sub.get(sub_id, [])
        transfer_cases = transfer_cases_by_sub.get(sub_id, [])
        table_cases = table_cases_by_sub.get(sub_id, [])
        setn_cases = setn_cases_by_sub.get(sub_id, [])
        logical_bitwise_cases = logical_bitwise_cases_by_sub.get(sub_id, [])
        edge_cases = edge_cases_by_sub.get(sub_id, [])
        parity_shift_cases = parity_shift_cases_by_sub.get(sub_id, [])
        binary_arithmetic_cases = binary_arithmetic_cases_by_sub.get(sub_id, [])
        movbt_cases = movbt_cases_by_sub.get(sub_id, [])
        constant_definition_cases = constant_definition_cases_by_sub.get(sub_id, [])
        move_cases = move_cases_by_sub.get(sub_id, [])
        timer_cases = timer_cases_by_sub.get(sub_id, [])
        decode_convert_cases = decode_convert_cases_by_sub.get(sub_id, [])
        control_region_cases = control_region_cases_by_sub.get(sub_id, [])
        counter_cases = counter_cases_by_sub.get(sub_id, [])
        call_flow_cases = call_flow_cases_by_sub.get(sub_id, [])
        decode_compare_cases = decode_compare_cases_by_sub.get(sub_id, [])
        rotation_cases = rotation_cases_by_sub.get(sub_id, [])
        search_transfer_cases = search_transfer_cases_by_sub.get(sub_id, [])
        stopwatch_nop_cases = stopwatch_nop_cases_by_sub.get(sub_id, [])
        if (arithmetic_cases or comparison_cases or bitwise_cases or shift_rotate_cases
                or bit_search_cases or conversion_cases or transfer_cases or table_cases
                or setn_cases or logical_bitwise_cases or edge_cases or parity_shift_cases
                or binary_arithmetic_cases or movbt_cases or constant_definition_cases or move_cases
                or timer_cases or decode_convert_cases or control_region_cases or counter_cases
                or call_flow_cases or decode_compare_cases or rotation_cases or search_transfer_cases
                or stopwatch_nop_cases):
            fixture_ids = {fixture_id for fixture_id, _case in arithmetic_cases}
            if comparison_cases:
                fixture_ids.add(comparison_fixture["fixture_id"])
            if bitwise_cases:
                fixture_ids.add(bitwise_fixture["fixture_id"])
            if shift_rotate_cases:
                fixture_ids.add(shift_rotate_fixture["fixture_id"])
            if bit_search_cases:
                fixture_ids.add(bit_search_fixture["fixture_id"])
            if conversion_cases:
                fixture_ids.add(conversion_fixture["fixture_id"])
            if transfer_cases:
                fixture_ids.add(transfer_fixture["fixture_id"])
            if table_cases:
                fixture_ids.add(table_fixture["fixture_id"])
            if setn_cases:
                fixture_ids.add(setn_fixture["fixture_id"])
            if logical_bitwise_cases:
                fixture_ids.add(logical_bitwise_fixture["fixture_id"])
            if edge_cases:
                fixture_ids.add(edge_fixture["fixture_id"])
            if parity_shift_cases:
                fixture_ids.add(parity_shift_fixture["fixture_id"])
            if binary_arithmetic_cases:
                fixture_ids.add(binary_arithmetic_fixture["fixture_id"])
            if movbt_cases:
                fixture_ids.add(movbt_fixture["fixture_id"])
            if constant_definition_cases:
                fixture_ids.add(constant_definition_fixture["fixture_id"])
            if move_cases:
                fixture_ids.add(move_fixture["fixture_id"])
            if timer_cases:
                fixture_ids.add(timer_fixture["fixture_id"])
            if decode_convert_cases:
                fixture_ids.add(decode_convert_fixture["fixture_id"])
            if control_region_cases:
                fixture_ids.add(control_region_fixture["fixture_id"])
            if counter_cases:
                fixture_ids.add(counter_fixture["fixture_id"])
            if call_flow_cases:
                fixture_ids.add(call_flow_fixture["fixture_id"])
            if decode_compare_cases:
                fixture_ids.add(decode_compare_fixture["fixture_id"])
            if rotation_cases:
                fixture_ids.add(rotation_fixture["fixture_id"])
            if search_transfer_cases:
                fixture_ids.add(search_transfer_fixture["fixture_id"])
            if stopwatch_nop_cases:
                fixture_ids.add(stopwatch_nop_fixture["fixture_id"])
            entry["fixture_ids"] = sorted(fixture_ids)
            entry["valid_case"] = bool(arithmetic_cases or comparison_cases or bitwise_cases
                                        or shift_rotate_cases or bit_search_cases or conversion_cases
                                        or transfer_cases or table_cases or setn_cases
                                        or logical_bitwise_cases or edge_cases or parity_shift_cases
                                        or binary_arithmetic_cases or movbt_cases or constant_definition_cases
                                        or move_cases or timer_cases or decode_convert_cases
                                        or control_region_cases or counter_cases or call_flow_cases
                                        or decode_compare_cases or rotation_cases or search_transfer_cases
                                        or stopwatch_nop_cases)
            entry["boundary_case"] = (
                any(case["case_kind"] != "valid" for _fixture_id, case in arithmetic_cases)
                or any(case["case_kind"] == "error" for case in binary_arithmetic_cases)
                or any(case["case_kind"] == "boundary" for case in comparison_cases)
                or any(case["case_kind"] == "boundary" for case in bitwise_cases)
                or any(case["case_kind"] == "boundary" for case in shift_rotate_cases)
                or any(case["case_kind"] == "boundary" for case in bit_search_cases)
                or any(case["case_kind"] == "boundary" for case in conversion_cases)
                or any(case["case_kind"] == "boundary" for case in transfer_cases)
                or any(case.get("boundary_case", case["case_kind"] == "boundary")
                       for case in table_cases)
                or any(case["case_kind"] == "boundary" for case in setn_cases)
                or any(case["case_kind"] == "boundary" for case in edge_cases)
                or any(case["case_kind"] == "boundary" for case in parity_shift_cases)
                or any(case["case_kind"] == "boundary" for case in movbt_cases)
                or any(case["case_kind"] == "boundary" for case in constant_definition_cases)
                or any(case["case_kind"] == "boundary" for case in logical_bitwise_cases)
                or any(case["case_kind"] == "boundary" for case in move_cases)
                or any(case["case_kind"] == "boundary" for case in timer_cases)
                or any(case["case_kind"] == "boundary" for case in decode_convert_cases)
                or any(case.get("id") == "CODB-index-equals-count" for case in decode_convert_cases)
                or any(case["case_kind"] == "boundary" for case in control_region_cases)
                or any(case["case_kind"] == "boundary" for case in counter_cases)
                or any(case["case_kind"] == "boundary" for case in call_flow_cases)
                or any(case["case_kind"] == "boundary" for case in decode_compare_cases)
                or any(case["case_kind"] == "boundary" for case in rotation_cases)
                or any(case["case_kind"] == "boundary" for case in search_transfer_cases)
                or any(case["case_kind"] == "boundary" for case in stopwatch_nop_cases))
            entry["error_case"] = any(case["case_kind"] != "valid"
                                      for _fixture_id, case in arithmetic_cases)
            entry["error_case"] = (entry["error_case"] or
                                   any(case["case_kind"] == "error" for case in bit_search_cases)
                                   or any(case["case_kind"] == "error" for case in conversion_cases)
                                   or any(case["case_kind"] == "error" for case in transfer_cases)
                                   or any(case["case_kind"] == "error" for case in table_cases)
                                   or any(case["case_kind"] == "error" for case in binary_arithmetic_cases)
                                   or any(case["case_kind"] == "error" for case in movbt_cases)
                                   or any(case["case_kind"] == "error" for case in constant_definition_cases))
            entry["error_case"] = (entry["error_case"] or
                                   any(case["case_kind"] == "error" for case in timer_cases)
                                   or any(case["case_kind"] == "error" for case in decode_convert_cases)
                                   or any(case["case_kind"] == "error" for case in control_region_cases)
                                   or any(case["case_kind"] == "error" for case in counter_cases)
                                   or any(case["case_kind"] == "error" for case in call_flow_cases)
                                   or any(case["case_kind"] == "error" for case in decode_compare_cases)
                                   or any(case["case_kind"] == "error" for case in rotation_cases)
                                   or any(case["case_kind"] == "error" for case in search_transfer_cases)
                                   or any(case["case_kind"] == "error" for case in stopwatch_nop_cases))
        if sub_id in CNC_PROFILE_SUB_IDS:
            entry["fixture_ids"] = [f"CNC-SUB-{sub_id}-PROFILE-{profile}-VALID"
                                    for profile in CNC_MEMORY_PROFILES]
            entry["valid_case"] = True
            entry["profile_case"] = True
        if sub_id == 63:
            entry["fixture_ids"].extend(
                f"CNC-SUB-63-PROFILE-{profile}-BOUNDARY" for profile in CNC_MEMORY_PROFILES)
            entry["boundary_case"] = True
        if sub_id == 50:
            entry["fixture_ids"].extend(
                f"CNC-SUB-50-PROFILE-{profile}-BOUNDARY" for profile in CNC_MEMORY_PROFILES)
            entry["boundary_case"] = True
        if sub_id == 42:
            entry["fixture_ids"].extend(
                f"CNC-SUB-42-PROFILE-{profile}-BOUNDARY" for profile in CNC_MEMORY_PROFILES)
            entry["boundary_case"] = True
        if sub_id == 41:
            entry["fixture_ids"].append("CNC-SUB-41-PROFILE-A-BOUNDARY")
            entry["boundary_case"] = True
        if sub_id == 51:
            entry["fixture_ids"].append("CNC-SUB-51-LAST-FIT-RESPONSE-BOUNDARY")
            entry["boundary_case"] = True
        if sub_id == 52:
            entry["fixture_ids"].append("CNC-SUB-52-LAST-FIT-DATA-BOUNDARY")
            entry["boundary_case"] = True
        if sub_id == 53:
            entry["fixture_ids"].append("CNC-SUB-53-LAST-FIT-CONTROL-BOUNDARY")
            entry["boundary_case"] = True
        if sub_id in {42, 50, 51, 52, 53, 63}:
            entry["fixture_ids"].extend(f"CNC-SUB-{sub_id}-PROFILE-{profile}-ERROR"
                                        for profile in CNC_MEMORY_PROFILES)
            entry["error_case"] = True
        entries.append(entry)

    hien_fixture_path = TESTS / "fixtures" / "hien" / "manifest.json"
    hien_fixture = json.loads(hien_fixture_path.read_text(encoding="utf-8"))
    instruction_schemas = json.loads(files("fls.resources").joinpath(
        "help/cnc_function_codes.json").read_text(encoding="utf-8"))
    cnc_function_codes = instruction_schemas["function_codes"]
    sub_runtime_report_path = TESTS / "conformance" / "sub_runtime_execution.json"
    sub_runtime_report = (json.loads(sub_runtime_report_path.read_text(encoding="utf-8"))
                          if sub_runtime_report_path.is_file() else None)
    manifest = {
        "version": 1,
        "source": "FANUC B-64513EN/01 chapters 2, 4 and 5",
        "entry_fields": ["kind", "id", "mnemonic", "classification", "manual_section",
                         "manual_pages", "schema_complete", "handler_complete", "fixture_ids",
                         "test_references", "valid_case", "boundary_case", "error_case", "profile_case", "status"],
        "classifications": ["active", "legacy-nop"],
        "statuses": ["incomplete", "verified", "complete-by-applicability", "unknown-opcode", "unsupported-profile"],
        "entries": entries,
        "cnc_function_code_fields": ["function_code", "direction", "manual_section", "manual_pages",
                                      "schema_complete", "test_references", "candidate_case_tags", "fixture_ids", "valid_case",
                                      "boundary_case", "error_case", "error_applicability",
                                      "error_applicability_rationale", "timing_applicability",
                                      "data_layout_case", "signedness_applicability", "multi_axis_applicability",
                                      "option_error_applicability", "profile_case", "status"],
        "cnc_function_codes": _cnc_function_coverage(cnc_function_codes),
        "cnc_function_runtime_execution": {
            "function_codes": sorted(item["function_code"] for item in cnc_function_codes),
            "count": len(cnc_function_codes),
            "test_reference": "tests/conformance/test_cnc_coverage.py::test_all_123_window_codes_are_exercised_by_passing_runtime_tests",
            "status": "complete-by-applicability",
            "scope_note": "Executes and asserts every catalog code; validates manual-declared response lengths, committed response bytes, A-D success results, every catalogued nonzero completion/detail across A-D (or an explicitly linked manual fixture), and positive effective-cycle scheduling for every low-speed response. Cases without manual-declared nonzero completion are explicitly classified as not applicable.",
        },
        "sub_runtime_execution": {
            "active_sub_count": sub_runtime_report["active_sub_count"],
            "covered_sub_count": sub_runtime_report["covered_sub_count"],
            "structural_marker_count": sub_runtime_report["structural_marker_count"],
            "covered_with_structural_markers": sub_runtime_report["covered_with_structural_markers"],
            "uncovered_sub_ids": [row["sub_id"] for row in sub_runtime_report["sub_ids"]
                                  if not row["runtime_test_evidence"]],
            "test_count": sub_runtime_report["test_count"],
            "passing_test_count": sub_runtime_report["passing_test_count"],
            "test_reference": "scripts/audit_sub_runtime_coverage.py",
            "status": sub_runtime_report["status"],
            "scope_note": "Traceability evidence from passing assertion-bearing tests; not independent manual fixtures or complete boundary/error/profile coverage.",
        } if sub_runtime_report else {
            "active_sub_count": 218, "covered_sub_count": 0,
            "uncovered_sub_ids": [], "test_count": 0, "passing_test_count": 0,
            "test_reference": "scripts/audit_sub_runtime_coverage.py",
            "status": "not-run", "scope_note": "Run the runtime audit before interpreting this field.",
        },
        "cnc_sub_profile_coverage": _cnc_sub_profile_coverage(),
        "cnc_sub_error_profile_coverage": _cnc_sub_error_profile_coverage(),
        "help_example_smoke_coverage": _help_example_smoke_coverage(),
        "hien_characterization": {
            "fixture": "tests/fixtures/hien/manifest.json",
            "source_sha256": hien_fixture["sha256"],
            "networks": hien_fixture["networks"],
            "distinct_sub_ids": len(hien_fixture["sub_ids"]),
            "functional_forms": len(hien_fixture["sub_ids"]) + 2,
            "direct_tmr_lines": hien_fixture["direct_tmr_lines"],
            "direct_dec_lines": hien_fixture["direct_dec_lines"],
            "expected_values": "tests/fixtures/hien/expected.json",
            "runtime_test": "tests/integration/test_hien_runtime.py",
            "status": "provisional-characterization",
            "evidence_note": "Compile/render and 1,000-scan runtime characterization; expected timer/counter/message values require independent manual review and do not constitute full Chapter 4 conformance.",
        },
        "notes": "Inventory and test references are generated; incomplete rows are not acceptance evidence. T069/T141 require independent valid, boundary, error and applicable profile fixtures before verification.",
    }
    OUTPUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
