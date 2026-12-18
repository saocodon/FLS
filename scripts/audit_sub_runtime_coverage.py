"""Collect assertion-bearing conformance tests that execute each numeric SUB.

This is runtime traceability evidence only; it does not replace an independently
reviewed manual oracle or a complete boundary/error/profile fixture matrix.
"""
from __future__ import annotations

import ast
import importlib
import json
import re
import sys
import unittest
from pathlib import Path

from fls.engine.session import RuntimeSession
from fls.instructions.registry import FUNCTIONAL_INSTRUCTIONS


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "tests" / "conformance" / "sub_runtime_execution.json"
sys.path.insert(0, str(ROOT))


STRUCTURAL_MARKERS = {64, 71, 75, 76}


def _test_functions(path: Path) -> dict[str, tuple[bool, bool, set[int]]]:
    source = path.read_text(encoding="utf-8-sig")
    tree = ast.parse(source)
    result = {}
    methods = []
    for parent in tree.body:
        if isinstance(parent, ast.ClassDef):
            methods.extend((f"{parent.name}.{node.name}", node) for node in parent.body
                           if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                           and node.name.startswith("test_"))
        elif isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)) and parent.name.startswith("test_"):
            methods.append((parent.name, parent))
    for key, node in methods:
        assertion = any(isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute)
                        and item.func.attr.startswith("assert") for item in ast.walk(node))
        snippet = ast.get_source_segment(source, node) or ""
        manual = bool(re.search(r"B-64513EN|manual\s+(?:§|section|4\.)|§4\.", snippet, re.I))
        literal_source = "\n".join(item.value for item in ast.walk(node)
                                     if isinstance(item, ast.Constant)
                                     and isinstance(item.value, str))
        sub_ids = {int(value) for value in re.findall(
            r"\bSUB\s+(\d+)\b", snippet + "\n" + literal_source, re.I)}
        result[key] = assertion, manual, sub_ids
    return result


class _TrackingResult(unittest.TextTestResult):
    def __init__(self, *args, executions: dict, **kwargs):
        super().__init__(*args, **kwargs)
        self.executions = executions
        self.current = None

    def startTest(self, test):
        self.current = test
        super().startTest(test)

    def stopTest(self, test):
        self.current = None
        super().stopTest(test)


def build() -> dict:
    active_ids = {sub_id for sub_id, item in FUNCTIONAL_INSTRUCTIONS.items()
                  if item["classification"] == "Active"}
    executions: dict[str, set[int]] = {}
    original = RuntimeSession._execute
    original_run = RuntimeSession.run
    result_holder = {}

    def instrument(session, index, instruction):
        result = original(session, index, instruction)
        current = result_holder.get("runner_result")
        test = current.current if current is not None else None
        sub_id = getattr(instruction, "sub_id", None)
        if sub_id is None:
            sub_id = {"TMR": 3, "DEC": 4}.get(getattr(instruction, "opcode", None))
        if test is not None and sub_id in active_ids:
            executions.setdefault(test.id(), set()).add(sub_id)
        return result

    def instrument_run(session, cycles=1):
        result = original_run(session, cycles)
        current = result_holder.get("runner_result")
        test = current.current if current is not None else None
        if test is not None and session.program is not None:
            executed = executions.setdefault(test.id(), set())
            for index, instruction in enumerate(session.program.instructions):
                if session.marks.get(index) != "executed":
                    continue
                sub_id = getattr(instruction, "sub_id", None)
                if sub_id is None:
                    sub_id = {"TMR": 3, "DEC": 4}.get(getattr(instruction, "opcode", None))
                if sub_id in active_ids:
                    executed.add(sub_id)
        return result

    def result_factory(*args, **kwargs):
        result = _TrackingResult(*args, executions=executions, **kwargs)
        result_holder["runner_result"] = result
        return result

    paths = sorted((ROOT / "tests" / "conformance").glob("test_*.py"))
    paths = [path for path in paths if path.stem != "test_registry_coverage"]
    paths += [ROOT / "tests" / "integration" / "test_hien_runtime.py",
              ROOT / "tests" / "unit" / "test_scheduler.py"]
    module_names = {path: ".".join(path.relative_to(ROOT).with_suffix("").parts)
                    for path in paths}
    modules = [importlib.import_module(module_names[path]) for path in paths]
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(module)
                               for module in modules)
    RuntimeSession._execute = instrument
    RuntimeSession.run = instrument_run
    try:
        output = __import__("io").StringIO()
        runner = unittest.TextTestRunner(stream=output, verbosity=0, resultclass=result_factory)
        result = runner.run(suite)
    finally:
        RuntimeSession._execute = original
        RuntimeSession.run = original_run

    failed_ids = {test.id() for test, _ in result.failures + result.errors}
    test_index: dict[str, tuple[str, bool, bool, set[int]]] = {}
    for path in paths:
        if path.stem == "test_registry_coverage":
            continue
        for name, (assertion, manual, sub_ids) in _test_functions(path).items():
            test_id = f"{module_names[path]}.{name}"
            test_index[test_id] = path.relative_to(ROOT).as_posix(), assertion, manual, sub_ids

    rows = []
    for sub_id in sorted(active_ids):
        references = []
        for test_id, codes in executions.items():
            if sub_id not in codes or test_id in failed_ids:
                continue
            reference = test_index.get(test_id)
            if reference and reference[1]:
                references.append({"test_reference": reference[0] + "::" + ".".join(test_id.rsplit(".", 2)[-2:]),
                                   "assertion_bearing": True,
                                   "manual_reference_in_test": reference[2]})
        structural_references = []
        if sub_id in STRUCTURAL_MARKERS:
            for test_id, reference in test_index.items():
                if (test_id not in failed_ids and reference[1] and reference[2]
                        and sub_id in reference[3]):
                    structural_references.append({
                        "test_reference": reference[0] + "::" + ".".join(test_id.rsplit(".", 2)[-2:]),
                        "assertion_bearing": True,
                        "manual_reference_in_test": True,
                        "evidence_kind": "structural-control-flow"})
        rows.append({"sub_id": sub_id, "runtime_test_evidence": references,
                     "structural_test_evidence": structural_references,
                     "status": "assertion-backed-runtime-execution" if references else "missing"})
    return {"source": "runtime instrumentation of passing tests/conformance modules",
            "test_count": result.testsRun, "passing_test_count": result.testsRun - len(failed_ids),
            "failure_or_error_test_ids": sorted(failed_ids), "active_sub_count": len(active_ids),
            "covered_sub_count": sum(bool(row["runtime_test_evidence"]) for row in rows),
            "structural_marker_count": sum(bool(row["structural_test_evidence"]) for row in rows),
            "covered_with_structural_markers": sum(bool(row["runtime_test_evidence"]
                                                         or row["structural_test_evidence"])
                                                     for row in rows),
            "runtime_test_ids": len(executions),
            "runtime_sub_ids": sorted({sub_id for codes in executions.values() for sub_id in codes}),
            "status": "runtime traceability only; independent oracle incomplete",
            "sub_ids": rows}


def main() -> None:
    report = build()
    OUTPUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in
                      ("test_count", "passing_test_count", "active_sub_count", "covered_sub_count",
                       "runtime_test_ids", "runtime_sub_ids", "status")}))
    if report["failure_or_error_test_ids"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
