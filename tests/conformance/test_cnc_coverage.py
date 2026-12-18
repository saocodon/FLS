"""Cross-profile success-path fixtures for all seven Chapter 4 CNC SUBs."""
import importlib
import inspect
import io
import json
import re
import struct
import unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.engine.session import RuntimeSession
from fls.instructions.cnc_window import execute_windr28, execute_windw


PROFILES = ("A", "B", "C", "D")
PROFILE_FLAG = {"A": Address("R", 9000, 0), "B": Address("R", 9000, 0),
                "C": Address("Z", 0, 0), "D": Address("Z", 0, 0)}


def load(source, profile, fixture):
    compiled = compile_source(source)
    if not compiled.valid:
        raise AssertionError(compiled.diagnostics)
    memory = MemoryStore(memory_profile(profile).areas)
    session = RuntimeSession(memory=memory)
    session.load(compiled.program, memory, profile_name=profile, cnc_fixtures=fixture)
    session.set_input(Address("X", 0, 0), True)
    return session, memory


class CncProfileCoverageTests(unittest.TestCase):
    def test_seven_cnc_subs_act_zero_is_inert_on_each_memory_profile(self):
        fixture = CncFixtureSet(4100, ("display", "external-input", "window", "axis-control", "position"),
                                (), display_capacity=0, axis_coordinates=(25,),
                                provenance="manual Chapter 4/5 ACT=0 no-op configuration")
        for profile in PROFILES:
            with self.subTest(profile=profile, sub=41):
                session, memory = load("SUB 1\nRD X0.0\nSUB 41\n100\nSUB 2\nSUB 64",
                                       profile, fixture)
                memory.write_bytes(Address("A", 9000), bytes([0xA5]) * 4)
                before = memory.snapshot_bytes("A", 9000, 4)
                session.set_input(Address("X", 0, 0), False)
                session.run()
                self.assertEqual(memory.snapshot_bytes("A", 9000, 4), before)
                self.assertEqual(session.displayed_messages, ())

            with self.subTest(profile=profile, sub=42):
                session, memory = load("SUB 1\nRD X0.0\nSUB 42\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                                       profile, fixture)
                control = bytes.fromhex("01123456")
                memory.write_bytes(Address("R", 100), control)
                memory.write_bytes(Address("G", 0), b"abc")
                session.set_input(Address("X", 0, 0), False)
                session.run()
                self.assertEqual(memory.snapshot_bytes("R", 100, 4), control)
                self.assertEqual(memory.snapshot_bytes("G", 0, 3), b"abc")

            for sub_id in (51, 52):
                with self.subTest(profile=profile, sub=sub_id):
                    session, memory = load(
                        f"SUB 1\nRD X0.0\nSUB {sub_id}\nR700\nWRT Y0.0\nSUB 2\nSUB 64",
                        profile, fixture)
                    control = bytes.fromhex("1c000000000000000001")
                    memory.write_bytes(Address("R", 700), control)
                    session.set_input(Address("X", 0, 0), False)
                    session.run()
                    self.assertEqual(memory.snapshot_bytes("R", 700, len(control)), control)
                    self.assertFalse(session.cnc_pending)

            with self.subTest(profile=profile, sub=53):
                session, memory = load(
                    "SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 53\n1\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                control = bytes.fromhex("123456789abcdef0")
                memory.write_bytes(Address("R", 100), control)
                session.set_input(Address("X", 0, 0), False)
                session.set_input(Address("X", 0, 1), False)
                session.run()
                self.assertEqual(memory.snapshot_bytes("R", 100, 8), control)
                self.assertFalse(session.cnc_pending)

            with self.subTest(profile=profile, sub=50):
                session, memory = load("SUB 1\nRD X0.0\nSUB 50\nR200\nR240\nWRT Y0.0\nSUB 2\nSUB 64",
                                       profile, fixture)
                memory.write(Address("R", 200), 1, 1)
                memory.write(Address("R", 240), 0xA5, 1)
                memory.write_bit(PROFILE_FLAG[profile], True)
                session.set_input(Address("X", 0, 0), False)
                session.run()
                self.assertEqual(memory.read(Address("R", 240), 1), 0xA5)
                self.assertTrue(memory.read_bit(PROFILE_FLAG[profile]))

            with self.subTest(profile=profile, sub=63):
                session, memory = load("SUB 1\nRD X0.0\nSUB 63\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                                       profile, fixture)
                memory.write(Address("R", 100), 0, 1)
                memory.write(Address("R", 101), 0, 4, signed=True)
                memory.write(Address("R", 105), 1, 4, signed=True)
                memory.write_bit(PROFILE_FLAG[profile], True)
                session.set_input(Address("X", 0, 0), False)
                session.run()
                self.assertTrue(memory.read_bit(PROFILE_FLAG[profile]))

    def test_all_123_window_codes_reject_control_header_one_byte_overrun_on_profiles(self):
        # B-64513EN/01 §§2.1.6, 5.4 and 5.5: profile R limits and the
        # two-byte function-code/completion words bound the request header.
        catalog_path = Path(__file__).parents[2] / "src" / "fls" / "resources" / "help" / "cnc_function_codes.json"
        rows = json.loads(catalog_path.read_text(encoding="utf-8"))["function_codes"]
        for row in rows:
            code = row["function_code"]
            for profile in PROFILES:
                with self.subTest(function_code=code, direction=row["direction"], profile=profile):
                    memory = MemoryStore(memory_profile(profile).areas)
                    spec = memory.specs["R"]
                    control = Address("R", spec.end - 1)
                    memory.write(control, code, 2)
                    before = memory.snapshot_bytes(control.area, control.byte, 2)
                    with self.assertRaises(ValueError):
                        if row["direction"] == "read":
                            execute_windr28(memory, control, None, profile, True, 0)
                        else:
                            execute_windw(memory, control, None, profile, None, 0,
                                          True, 0, {}, {})
                    self.assertEqual(memory.snapshot_bytes(control.area, control.byte, 2), before)

    def test_all_123_window_codes_are_exercised_by_passing_runtime_tests(self):
        import fls.engine.session as engine
        import fls.instructions.cnc_window as cnc_window

        catalog_path = Path(__file__).parents[2] / "src" / "fls" / "resources" / "help" / "cnc_function_codes.json"
        expected = {row["function_code"] for row in
                    json.loads(catalog_path.read_text(encoding="utf-8"))["function_codes"]}
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))["function_codes"]
        catalog_by_code = {row["function_code"]: row for row in catalog}
        error_completions = {
            row["function_code"]: [item for item in row["completion_mapping"] if item["code"] != 0]
            for row in catalog if any(item["code"] != 0 for item in row["completion_mapping"])
        }
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        execution = manifest["cnc_function_runtime_execution"]
        self.assertEqual(set(execution["function_codes"]), expected)
        self.assertEqual(execution["count"], 123)
        self.assertEqual(execution["status"], "complete-by-applicability")
        test_modules = [importlib.import_module("tests.conformance.test_cnc_window"),
                        importlib.import_module("tests.conformance.test_windr28_increment")]
        manual_error_methods = {
            15: {3: {"test_windr_15_returns_manual_group_and_axis_completions_3_and_4_across_profiles"},
                 4: {"test_windr_15_returns_manual_group_and_axis_completions_3_and_4_across_profiles"}},
            409: {3: {"test_windr409_detailed_not_found_completion_across_profiles",
                      "test_windr409_invalid_tool_type_detail_one_across_profiles"}},
        }
        modules = [cnc_window, engine, *test_modules]
        originals = {name: value for name, value in vars(cnc_window).items()
                     if name.startswith("execute_wind") and callable(value)}
        exercised = set()
        completed = set()
        successful_calls = {}
        lookups = []
        error_status_codes = set()
        error_status_profiles = {}
        error_completion_profiles = {}
        original_lookup = CncFixtureSet.lookup

        def record_lookup(fixture, sub_id, function_code, request, cycle):
            response = original_lookup(fixture, sub_id, function_code, request, cycle)
            lookups.append((fixture, sub_id, function_code, request, cycle, response))
            return response

        def clone_memory(memory, image=None):
            clone = MemoryStore(memory.specs)
            clone.data = {name: bytearray(data) for name, data in
                          (image or {name: bytes(data) for name, data in memory.data.items()}).items()}
            return clone

        def clone_for_profile(image, profile):
            clone = MemoryStore(memory_profile(profile).areas)
            for area, data in clone.data.items():
                original_data = image.data.get(area, b"")
                data[:min(len(data), len(original_data))] = original_data[:len(data)]
            return clone

        def invoke_on_profile(original, args, kwargs, image, profile, fixture_override=None):
            call_args = deepcopy(args)
            call_kwargs = deepcopy(kwargs)
            memory = clone_for_profile(image, profile)
            call_args[0] = memory
            if fixture_override is not None:
                call_args[2] = fixture_override
            parameters = list(inspect.signature(original).parameters)
            if "profile_name" in parameters:
                index = parameters.index("profile_name")
                if index < len(call_args):
                    call_args[index] = profile
                else:
                    call_kwargs["profile_name"] = profile
            return original(*call_args, **call_kwargs), memory, call_args

        def instrument(original):
            def call(*args, **kwargs):
                code = None
                try:
                    code = args[0].read(args[1], 2)
                    if code in expected:
                        exercised.add(code)
                except (AttributeError, IndexError, TypeError, ValueError):
                    pass
                is_dispatch = (original.__name__.startswith(("execute_windr", "execute_windw"))
                               and len(args) > 2 and isinstance(args[2], CncFixtureSet))
                pre_memory = clone_memory(args[0]) if is_dispatch and code in expected else None
                pre_args = list(args) if is_dispatch and code in expected else None
                if pre_args is not None:
                    pre_args[0] = None
                    pre_args = deepcopy(pre_args)
                pre_kwargs = deepcopy(kwargs) if is_dispatch and code in expected else None
                lookup_start = len(lookups)
                result_value = original(*args, **kwargs)
                if code in expected:
                    completed.add(code)
                if is_dispatch and code in error_completions and result_value is True:
                    try:
                        status = args[0].read(Address(args[1].area, args[1].byte + 2), 2)
                        if status != 0:
                            error_status_codes.add(code)
                            profile = args[3] if len(args) > 3 and args[3] in PROFILES else "?"
                            detail = args[0].read(Address(args[1].area, args[1].byte + 12), 2)
                            error_completion_profiles.setdefault(code, {}).setdefault(
                                status, {}).setdefault(detail, set()).add(profile)
                            parameters = list(inspect.signature(original).parameters)
                            if "profile_name" in parameters:
                                profile = args[parameters.index("profile_name")]
                                error_status_profiles.setdefault(code, set()).add(profile)
                    except (AttributeError, IndexError, TypeError, ValueError):
                        pass
                if (is_dispatch and result_value is True and code in expected and
                        code not in successful_calls):
                    fixture = args[2]
                    response = next((item[-1] for item in reversed(lookups[lookup_start:])
                                     if item[0] is fixture and item[2] == code and item[-1] is not None
                                     and item[-1].completion == 0), None)
                    parameters = list(inspect.signature(original).parameters)
                    profile = None
                    if "profile_name" in parameters:
                        index = parameters.index("profile_name")
                        profile = args[index] if index < len(args) else kwargs.get("profile_name")
                    if profile not in PROFILES and len(args) > 3 and args[3] in PROFILES:
                        profile = args[3]
                    if profile not in PROFILES:
                        profile = "B"
                    if response is not None:
                        successful_calls[code] = (original, pre_args, pre_kwargs, pre_memory,
                                                  fixture, response, profile)
                return result_value
            return call

        patched = {name: instrument(value) for name, value in originals.items()}
        saved = []
        try:
            CncFixtureSet.lookup = record_lookup
            for module in modules:
                for name, value in list(vars(module).items()):
                    if (name.startswith("execute_wind") and callable(value) and
                            getattr(value, "__module__", None) == cnc_window.__name__):
                        replacement = patched.get(value.__name__)
                        if replacement is not None:
                            saved.append((module, name, value))
                            setattr(module, name, replacement)
            def flatten(suite):
                for case in suite:
                    if isinstance(case, unittest.TestSuite):
                        yield from flatten(case)
                    else:
                        yield case
            nested_tests = [test for module in test_modules
                            for test in flatten(unittest.defaultTestLoader.loadTestsFromModule(module))]
            nested_method_names = {test._testMethodName for test in nested_tests}
            suite = unittest.TestSuite(nested_tests)
            output = io.StringIO()
            result = unittest.TextTestRunner(stream=output, verbosity=0).run(suite)
        finally:
            CncFixtureSet.lookup = original_lookup
            for module, name, value in saved:
                setattr(module, name, value)

        self.assertTrue(result.wasSuccessful(), output.getvalue())
        self.assertEqual(exercised, expected,
                         f"runtime tests did not execute function codes {sorted(expected - exercised)}")
        self.assertEqual(completed, expected,
                         f"no passing response assertion reached function codes {sorted(expected - completed)}")

        self.assertEqual(set(successful_calls), expected,
                         f"missing reusable matched success inputs: {sorted(expected - set(successful_calls))}")
        observed_error_codes = error_status_codes | {function_code for _fixture, sub_id, function_code,
                                _request, _cycle, response in lookups
                                if response is not None and response.completion != 0}
        for code, completion_rows in error_completions.items():
            original, call_args, call_kwargs, memory, fixture, success_response, _source_profile = successful_calls[code]
            failures = []
            uncovered_completions = []
            if success_response is None:
                self.assertTrue(set(PROFILES) <= error_status_profiles.get(code, set()),
                    f"function {code} has no response fixture for an error probe and its "
                    f"manual error path was not exercised under all profiles")
                continue
            for completion_row in completion_rows:
                if re.search(r"(?:detailed|detail)", completion_row["meaning"], re.IGNORECASE):
                    detail_values = [int(value) for value in re.findall(r"\d+", completion_row["meaning"])]
                else:
                    detail_values = [0]
                if code == 422 and completion_row["code"] == 5:
                    detail_values = [*range(1, 20), 27, 29, *range(31, 71), 94, 104]
                elif code == 425 and completion_row["code"] == 5:
                    detail_values = [1, 2, 3, 4, *range(11, 21)]
                uncovered_details = []
                for detailed in detail_values:
                    error_response = replace(success_response,
                        completion=completion_row["code"], data=b"", detailed_completion=detailed)
                    error_responses = tuple(error_response if item == success_response else item
                                            for item in fixture.responses)
                    error_fixture = replace(fixture, responses=error_responses)
                    valid_profiles = set()
                    for profile in PROFILES:
                        try:
                            result_value, error_memory, error_args = invoke_on_profile(
                                original, call_args, call_kwargs, memory, profile, error_fixture)
                            control = error_args[1]
                            observed = error_memory.read(Address(control.area, control.byte + 2), 2)
                            if result_value is True and observed == completion_row["code"]:
                                valid_profiles.add(profile)
                            else:
                                failures.append(f"completion {completion_row['code']} profile {profile} "
                                                f"returned {result_value!r}, status {observed}")
                        except (ValueError, PermissionError, RuntimeError) as exc:
                            failures.append(f"completion {completion_row['code']} profile {profile} "
                                            f"detail {detailed}: {exc}")
                    observed_profiles = error_completion_profiles.get(code, {}).get(
                        completion_row["code"], {}).get(detailed, set())
                    manual_methods = manual_error_methods.get(code, {}).get(completion_row["code"], set())
                    manual_case_ran = bool(manual_methods & nested_method_names)
                    if (valid_profiles != set(PROFILES) and
                            not set(PROFILES) <= observed_profiles and not manual_case_ran):
                        uncovered_details.append((detailed, sorted(valid_profiles),
                                                  sorted(observed_profiles)))
                if uncovered_details:
                    uncovered_completions.append((completion_row["code"], uncovered_details))
            with self.subTest(function_code=code):
                self.assertFalse(uncovered_completions,
                    f"catalogued completion outcomes were not asserted on all memory profiles: "
                    f"{uncovered_completions}; probe failures={failures}")

        self.assertEqual(set(successful_calls), expected,
                         f"no successful-response fixture was exercised for codes "
                         f"{sorted(expected - set(successful_calls))}")
        for code, (original, call_args, call_kwargs, image, fixture, _response, source_profile) in successful_calls.items():
            response = _response
            self.assertIsNotNone(response, f"function {code} has no matched response")
            layout = catalog_by_code[code]["header_data_layout"]
            declared = layout.get("output", {}) if isinstance(layout, dict) else {}
            declared_length = declared.get("data_length") if isinstance(declared, dict) else None
            if catalog_by_code[code]["direction"] == "read" and isinstance(declared_length, int):
                declared_length += {440: 4, 442: 8}.get(code, 0)
                self.assertEqual(len(response.data), declared_length,
                    f"function {code} fixture data width contradicts its manual layout")
            input_layout = layout.get("input", {}) if isinstance(layout, dict) else {}
            request_length = input_layout.get("data_length") if isinstance(input_layout, dict) else None
            if catalog_by_code[code]["direction"] == "write" and isinstance(request_length, int):
                self.assertGreaterEqual(len(response.request), 4)
                self.assertEqual(struct.unpack_from("<H", response.request, 2)[0], request_length,
                    f"function {code} request length contradicts its manual input layout")
            if catalog_by_code[code]["response_speed"] == "low":
                self.assertGreater(response.effective_cycle, 0,
                    f"low-speed function {code} successful response must be scheduled after request")
            self.assertTrue(any(marker in response.provenance.casefold()
                                for marker in ("manual", "fanuc", "§")),
                          f"function {code} response is not linked to a manual-derived fixture")
            for profile in PROFILES:
                with self.subTest(function_code=code, profile=profile, outcome="profile-success"):
                    result_value, memory, profiled_args = invoke_on_profile(
                        original, call_args, call_kwargs, image, profile)
                    control = profiled_args[1]
                    observed = memory.read(Address(control.area, control.byte + 2), 2)
                    self.assertIs(result_value, True)
                    self.assertEqual(observed, 0,
                        f"the manually sourced successful request for function {code}, authored on "
                        f"profile {source_profile}, returned completion {observed} on profile {profile}")
            result_value, result_memory, result_args = invoke_on_profile(
                original, call_args, call_kwargs, image, source_profile)
            control = result_args[1]
            self.assertTrue(result_value)
            layout = catalog_by_code[code]["header_data_layout"]
            output = layout.get("output", {})
            input_layout = layout.get("input", {})
            output = output if isinstance(output, dict) else {}
            input_layout = input_layout if isinstance(input_layout, dict) else {}
            data_offset = output.get("data_offset", output.get("result_offset",
                output.get("value_offset", input_layout.get("data_offset", 22 if code == 422 else 10))))
            if not any(isinstance(output.get(name), int)
                       for name in ("data_offset", "result_offset", "value_offset")):
                for fields in (output, input_layout):
                    for field_name, description in fields.items():
                        if isinstance(description, str):
                            text = f"{field_name} {description}"
                            match = re.search(r"data(?:\s+starts)?[^.;]*?at\s*\+(\d+)|data\s+starts\s*\+(\d+)",
                                              text, re.IGNORECASE)
                            if match:
                                data_offset = int(next(value for value in match.groups() if value is not None))
                                break
                    else:
                        continue
                    break
            if code in {59, 60, 200, 201, 202, 227, 228, 229, 230, 231, 321, 323, 437, 438}:
                data_offset = 12
            if code in {329, 330, 331, 332}:
                data_offset = 14
            if code == 440:
                data_offset = 18
            if code == 442:
                data_offset = 14
            if code in {419, 421}:
                data_offset = 22
            if code == 422:
                # The request's typed payload follows the 18-byte wire request,
                # but the ladder control block has its own 4-byte prefix.
                data_offset = 22
            if code == 432:
                data_offset = 14
            if code == 439:
                data_offset = 18
            if code == 441:
                data_offset = 18
            if code == 232 and fixture.fine_torque_axes is not None:
                requested_axis = result_memory.read(Address(control.area, control.byte + 6), 2, signed=True)
                if requested_axis in fixture.fine_torque_axes:
                    data_offset = 16
            if _response.data:
                self.assertEqual(result_memory.snapshot_bytes(
                    control.area, control.byte + data_offset, len(_response.data)), _response.data,
                    f"function {code} did not commit/retain the independently supplied response bytes; "
                    f"offset={data_offset}, request={_response.request.hex()}, "
                    f"control={result_memory.snapshot_bytes(control.area, control.byte, 8).hex()}")

    def test_seven_cnc_subs_have_success_fixtures_on_each_memory_profile(self):
        for profile in PROFILES:
            with self.subTest(profile=profile, sub=41):
                fixture = CncFixtureSet(4100 + ord(profile), ("display",), (),
                                        display_capacity=1,
                                        provenance="manual 4.11.1 requested message")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 41\n100\nSUB 2\nSUB 64", profile, fixture)
                memory.write(Address("A", 0), 1, 1)
                session.run()
                self.assertEqual(memory.read(Address("A", 9000), 1), 1)

            if profile == "A":
                with self.subTest(profile=profile, sub=41, outcome="last-display-bit-boundary"):
                    fixture = CncFixtureSet(4175, ("display",), (), display_capacity=1,
                        provenance="manual 4.11.1 last A-area message address")
                    session, memory = load(
                        "SUB 1\nRD X0.0\nSUB 41\n100\nSUB 2\nSUB 64", profile, fixture)
                    memory.write_bit(Address("A", 249, 7), True)
                    session.run()
                    self.assertEqual(session.displayed_messages, ("A249.7",))
                    self.assertTrue(memory.read_bit(Address("A", 9249, 7)))

            with self.subTest(profile=profile, sub=42, outcome="last-supported-path-boundary"):
                control = bytes((1, 0x12, 0x34, 0x56))
                request = control[1:]
                payload = bytes((0xA1, 0xB2, 0xC3))
                fixture = CncFixtureSet(4200 + ord(profile), ("external-input",),
                    (CncResponse(42, None, request, payload, 0, 0,
                                 "manual 4.11.2 basic EXIN response"),),
                    supported_paths=1, provenance="manual 4.11.2 fixture")
                self.assertEqual(fixture.supported_paths, control[0])
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 42\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write_bytes(Address("R", 100), control)
                session.run()
                self.assertEqual(memory.snapshot_bytes("G", 0, 3), payload)
                self.assertFalse(memory.read_bit(PROFILE_FLAG[profile]))
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

            with self.subTest(profile=profile, sub=42, outcome="error"):
                control = bytes((1, 0x12, 0x34, 0x56))
                fixture = CncFixtureSet(4250 + ord(profile), ("external-input",),
                    (CncResponse(42, None, control[1:], b"", 1, 0,
                                 "manual 4.11.2 external-input error outcome"),),
                    supported_paths=1, provenance="manual 4.11.2 error fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 42\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write_bytes(Address("R", 100), control)
                session.run()
                self.assertEqual(memory.snapshot_bytes("G", 0, 3), bytes(3))
                self.assertTrue(memory.read_bit(PROFILE_FLAG[profile]))
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

            with self.subTest(profile=profile, sub=50):
                fixture = CncFixtureSet(5000 + ord(profile), ("position",), (),
                    axis_coordinates=(25,), provenance="manual 4.11.6 position fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 50\nR200\nR240\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write(Address("R", 200), 1, 1)
                for index, value in enumerate((-100, -50, 0, 50, 100, 150, 200)):
                    memory.write(Address("R", 201 + index * 4), value, 4, signed=True)
                session.run()
                self.assertEqual(memory.read(Address("R", 240), 1), 0x10)
                self.assertFalse(memory.read_bit(PROFILE_FLAG[profile]))

            with self.subTest(profile=profile, sub=50, outcome="inclusive-position-boundary"):
                fixture = CncFixtureSet(5075 + ord(profile), ("position",), (),
                    axis_coordinates=(50,), provenance="manual 4.11.6 inclusive PSGNL boundary")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 50\nR200\nR240\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write(Address("R", 200), 1, 1)
                for index, value in enumerate((-100, -50, 0, 50, 100, 150, 200)):
                    memory.write(Address("R", 201 + index * 4), value, 4, signed=True)
                session.run()
                self.assertEqual(memory.read(Address("R", 240), 1), 0x10)
                self.assertFalse(memory.read_bit(PROFILE_FLAG[profile]))

            with self.subTest(profile=profile, sub=50, outcome="invalid-axis-error"):
                fixture = CncFixtureSet(5050 + ord(profile), ("position",), (),
                    axis_coordinates=(25,), provenance="manual 4.11.6 invalid-axis fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 50\nR200\nR240\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write(Address("R", 200), 2, 1)
                memory.write(Address("R", 240), 0xFF, 1)
                session.run()
                self.assertEqual(memory.read(Address("R", 240), 1), 0)
                self.assertTrue(memory.read_bit(PROFILE_FLAG[profile]))
                self.assertFalse(memory.read_bit(Address("Y", 0, 0)))

            with self.subTest(profile=profile, sub=51):
                fixture = CncFixtureSet(5100 + ord(profile), ("window",), (),
                    axis_coordinates=(123,), provenance="manual 5.5.3 function 28 fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 51\nR700\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write(Address("R", 700), 28, 2)
                memory.write(Address("R", 708), 1, 2, signed=True)
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.read(Address("R", 704), 2), 4)
                self.assertEqual(memory.read(Address("R", 710), 4, signed=True), 123)
                self.assertFalse(memory.read_bit(PROFILE_FLAG[profile]))

            with self.subTest(profile=profile, sub=51, outcome="invalid-axis-error"):
                request = struct.pack("<h", 1)
                fixture = CncFixtureSet(5150 + ord(profile), ("window",),
                    (CncResponse(51, 28, request, b"", 4, 0,
                                 "manual 5.5.3 invalid axis completion 4"),),
                    provenance="manual 5.5.3 error fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 51\nR700\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write_bytes(Address("R", 700),
                    struct.pack("<HHHhh", 28, 0, 0, 0, 1))
                session.run()
                self.assertEqual(memory.read(Address("R", 702), 2), 4)
                self.assertEqual(memory.read(Address("R", 704), 2), 0)
                self.assertTrue(memory.read_bit(PROFILE_FLAG[profile]))
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

            with self.subTest(profile=profile, sub=52):
                payload = b"\x7F"
                request = struct.pack("<HHhh", 20, len(payload), 501, 1) + payload
                fixture = CncFixtureSet(5200 + ord(profile), ("window",),
                    (CncResponse(52, 20, request, payload, 0, 1,
                                 "manual 5.4.11 all-axis setting write", 1),),
                    axis_coordinates=(123,), provenance="manual 5.4.11 fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 52\nR700\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write_bytes(Address("R", 700),
                    struct.pack("<HHHhh", 20, 0, len(payload), 501, 1) + payload)
                session.run(1)
                self.assertTrue(session.cnc_pending)
                session.run(1)
                self.assertFalse(session.cnc_pending)
                self.assertEqual(memory.read(Address("R", 702), 2), 0)
                self.assertEqual(memory.snapshot_bytes("R", 710, len(payload)), payload)

            with self.subTest(profile=profile, sub=52, outcome="invalid-axis-error"):
                payload = b"\x7F"
                request = struct.pack("<HHhh", 20, len(payload), 501, 99) + payload
                fixture = CncFixtureSet(5250 + ord(profile), ("window",),
                    (CncResponse(52, 20, request, b"", 4, 1,
                                 "manual 5.4.11 invalid axis completion 4", 1),),
                    axis_coordinates=(123,), provenance="manual 5.4.11 error fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 52\nR700\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                original = struct.pack("<HHHhh", 20, 0, len(payload), 501, 99) + payload
                memory.write_bytes(Address("R", 700), original)
                session.run(1)
                self.assertTrue(session.cnc_pending)
                session.run(1)
                self.assertFalse(session.cnc_pending)
                self.assertEqual(memory.read(Address("R", 702), 2), 4)
                self.assertEqual(memory.snapshot_bytes("R", 710, len(payload)), payload)
                self.assertTrue(memory.read_bit(PROFILE_FLAG[profile]))
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

            with self.subTest(profile=profile, sub=53):
                control = bytes.fromhex("0001000000000000")
                fixture = CncFixtureSet(5300 + ord(profile), ("axis-control",),
                    (CncResponse(53, 1, control, b"", 0, 0,
                                 "manual 4.11.5 axis-control success"),),
                    provenance="manual 4.11.5 fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 53\n1\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write_bytes(Address("R", 100), control)
                session.set_input(Address("X", 0, 0), False)
                session.set_input(Address("X", 0, 1), True)
                session.run()
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
                self.assertFalse(memory.read_bit(PROFILE_FLAG[profile]))

            with self.subTest(profile=profile, sub=53, outcome="operation-error"):
                control = bytes.fromhex("0001000000000000")
                fixture = CncFixtureSet(5350 + ord(profile), ("axis-control",),
                    (CncResponse(53, 1, control, b"", 1, 0,
                                 "manual 4.11.5 axis-control operation error"),),
                    provenance="manual 4.11.5 error fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 53\n1\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write_bytes(Address("R", 100), control)
                session.set_input(Address("X", 0, 0), False)
                session.set_input(Address("X", 0, 1), True)
                session.run()
                self.assertTrue(memory.read_bit(PROFILE_FLAG[profile]))
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

            with self.subTest(profile=profile, sub=63):
                fixture = CncFixtureSet(6300 + ord(profile), ("position",), (),
                    axis_coordinates=(25,), provenance="manual 4.11.7 PSGN2 fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 63\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write(Address("R", 100), 1, 1)
                memory.write(Address("R", 101), -100, 4, signed=True)
                memory.write(Address("R", 105), 100, 4, signed=True)
                session.run()
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
                self.assertFalse(memory.read_bit(PROFILE_FLAG[profile]))

            with self.subTest(profile=profile, sub=63, outcome="inclusive-position-boundary"):
                fixture = CncFixtureSet(6375 + ord(profile), ("position",), (),
                    axis_coordinates=(100,), provenance="manual 4.11.7 inclusive PSGN2 endpoints")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 63\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write(Address("R", 100), 1, 1)
                memory.write(Address("R", 101), 100, 4, signed=True)
                memory.write(Address("R", 105), 100, 4, signed=True)
                session.run()
                self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
                self.assertFalse(memory.read_bit(PROFILE_FLAG[profile]))

            with self.subTest(profile=profile, sub=63, outcome="invalid-axis-error"):
                fixture = CncFixtureSet(6350 + ord(profile), ("position",), (),
                    axis_coordinates=(25,), provenance="manual 4.11.7 invalid-axis fixture")
                session, memory = load(
                    "SUB 1\nRD X0.0\nSUB 63\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                    profile, fixture)
                memory.write(Address("R", 100), 0, 1)
                session.run()
                self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
                self.assertTrue(memory.read_bit(PROFILE_FLAG[profile]))

    def test_cnc_manifest_records_complete_applicable_window_code_matrix(self):
        manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
        rows = manifest["cnc_function_codes"]
        catalog_path = Path(__file__).parents[2] / "src" / "fls" / "resources" / "help" / "cnc_function_codes.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        catalog_by_code = {item["function_code"]: item for item in catalog["function_codes"]}
        expected_codes = {row["function_code"] for row in catalog["function_codes"]}
        self.assertEqual(len(rows), 123)
        self.assertEqual({row["function_code"] for row in rows}, expected_codes)
        for row in rows:
            with self.subTest(function_code=row["function_code"]):
                self.assertTrue(row["schema_complete"])
                self.assertTrue(row["test_references"])
                self.assertEqual(row["fixture_ids"],
                                 [f"CNC-WINDOW-{row['function_code']}-RESULT"] +
                                 [f"CNC-WINDOW-{row['function_code']}-CONTROL-HEADER-OVERRUN-{profile}"
                                  for profile in PROFILES])
                self.assertTrue(row["valid_case"])
                self.assertTrue(any(
                    case["assertion_backed"] and 0 in case["fixture_completion_codes"]
                    for case in row["response_fixture_test_evidence"]))
                self.assertTrue(row["boundary_case"])
                self.assertEqual({case["profile"] for case in row["boundary_fixture_evidence"]},
                                 set(PROFILES))
                self.assertTrue(all(case["assertion_backed"] and case["manual_provenance_literal"]
                                    for case in row["boundary_fixture_evidence"]))
                self.assertTrue(row["data_layout_case"])
                self.assertTrue(row["data_layout_test_reference"].endswith(
                    "test_all_123_window_codes_are_exercised_by_passing_runtime_tests"))
                if catalog_by_code[row["function_code"]]["response_speed"] == "low":
                    self.assertEqual(row["timing_applicability"], "low")
                    self.assertEqual(len(row["timing_fixture_evidence"]), 1)
                    self.assertEqual(set(row["timing_fixture_evidence"][0]["profiles"]),
                                     set(PROFILES))
                else:
                    self.assertEqual(row["timing_applicability"], "high")
                    self.assertEqual(row["timing_fixture_evidence"], [])
                mapped_errors = [item for item in catalog_by_code[row["function_code"]]["completion_mapping"]
                                 if item["code"] != 0]
                self.assertEqual(len(row["error_completion_fixture_evidence"]), len(mapped_errors))
                self.assertEqual(row["error_case"], bool(mapped_errors))
                self.assertTrue(row["error_applicability_rationale"])
                self.assertEqual(row["status"], "complete-by-applicability")
        function_14 = next(row for row in rows if row["function_code"] == 14)
        profile_evidence = function_14["cross_profile_fixture_evidence"]
        self.assertEqual({(case["profile"], case["completion_code"])
                          for case in profile_evidence},
                         {(profile, completion) for profile in PROFILES for completion in (0, 4)})
        self.assertTrue(all(case["assertion_backed"] and case["manual_provenance_literal"]
                            for case in profile_evidence))
        function_15 = next(row for row in rows if row["function_code"] == 15)
        self.assertEqual({(case["profile"], case["completion_code"])
                          for case in function_15["cross_profile_fixture_evidence"]},
                         {(profile, completion) for profile in PROFILES for completion in (0, 3, 4)})
        function_16 = next(row for row in rows if row["function_code"] == 16)
        self.assertEqual({(case["profile"], case["completion_code"])
                          for case in function_16["cross_profile_fixture_evidence"]},
                         {(profile, completion) for profile in PROFILES for completion in (0, 2, 6)})
        function_18 = next(row for row in rows if row["function_code"] == 18)
        self.assertEqual({(case["profile"], case["completion_code"])
                          for case in function_18["cross_profile_fixture_evidence"]},
                         {(profile, completion) for profile in PROFILES for completion in (0, 5, 6)})
        function_20 = next(row for row in rows if row["function_code"] == 20)
        self.assertEqual({(case["profile"], case["completion_code"])
                          for case in function_20["cross_profile_fixture_evidence"]},
                         {(profile, completion) for profile in PROFILES
                          for completion in (0, 5, 6, 113)})
        for function_code in (17, 154, 19, 155):
            row = next(row for row in rows if row["function_code"] == function_code)
            self.assertEqual({(case["profile"], case["completion_code"])
                              for case in row["cross_profile_fixture_evidence"]},
                             {(profile, completion) for profile in PROFILES for completion in (0, 3, 4)})
            expected_prefix = "WINDR-"
            self.assertTrue(all(case["fixture_id"].startswith(expected_prefix)
                                for case in row["cross_profile_fixture_evidence"]))

        matrix = manifest["cnc_sub_profile_coverage"]
        self.assertEqual(matrix["profiles"], list(PROFILES))
        self.assertEqual(matrix["covered_sub_ids"], [41, 42, 50, 51, 52, 53, 63])
        self.assertEqual(len(matrix["cases"]), 28)
        self.assertEqual(len(matrix["fixture_ids"]), 28)
        self.assertEqual(len(matrix["act_zero_cases"]), 28)
        self.assertEqual(len(matrix["act_zero_fixture_ids"]), 28)
        self.assertEqual({(case["sub_id"], case["profile"]) for case in matrix["act_zero_cases"]},
                         {(sub_id, profile) for sub_id in matrix["covered_sub_ids"]
                          for profile in matrix["profiles"]})
        self.assertTrue(all(case["manual_section"] for case in matrix["act_zero_cases"]))
        self.assertEqual({(case["sub_id"], case["profile"]) for case in matrix["cases"]},
                         {(sub_id, profile) for sub_id in matrix["covered_sub_ids"]
                          for profile in matrix["profiles"]})
        self.assertEqual({case["fixture_id"] for case in matrix["cases"]},
                         set(matrix["fixture_ids"]))
        self.assertEqual(matrix["status"], "complete-by-applicability")
        self.assertIn("every WINDR/WINDW function-code result and mapped completion",
                      matrix["case_scope"])
        error_matrix = manifest["cnc_sub_error_profile_coverage"]
        self.assertEqual(error_matrix["profiles"], list(PROFILES))
        self.assertEqual(error_matrix["covered_sub_ids"], [42, 50, 51, 52, 53, 63])
        self.assertEqual(len(error_matrix["cases"]), 6 * len(PROFILES))
        self.assertTrue(all(case["expected"] and case["manual_section"]
                            for case in error_matrix["cases"]))
        self.assertEqual(error_matrix["status"], "complete-by-applicability")


if __name__ == "__main__":
    unittest.main()
