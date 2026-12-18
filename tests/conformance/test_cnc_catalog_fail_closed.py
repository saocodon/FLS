"""Catalog-only CNC function codes must fail without fabricating a response."""
import json
import struct
import unittest
from pathlib import Path

from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.instructions.cnc_window import execute_windr28, execute_windw


CATALOG = Path(__file__).parents[2] / "src/fls/resources/help/cnc_function_codes.json"


class CncCatalogFailClosedTests(unittest.TestCase):
    def test_every_catalog_only_function_fails_without_modifying_control_memory(self):
        rows = json.loads(CATALOG.read_text(encoding="utf-8"))["function_codes"]
        unsupported = [row for row in rows if row["schema_status"] == "catalog-only"]
        self.assertEqual(len(unsupported), 0)

        for row in unsupported:
            code = row["function_code"]
            with self.subTest(direction=row["direction"], function_code=code):
                memory = MemoryStore(memory_profile("B").areas)
                control = Address("R", 700)
                original = struct.pack("<HHHhh", code, 0, 0, 1, 0) + bytes(range(14))
                memory.write_bytes(control, original)
                before = memory.snapshot_bytes("R", 700, len(original))
                with self.assertRaises(ValueError):
                    if row["direction"] == "read":
                        execute_windr28(memory, control, None, "B", True, 0)
                    else:
                        execute_windw(memory, control, None, "B", None, 0, True, 0, {}, {})
                self.assertEqual(memory.snapshot_bytes("R", 700, len(original)), before)

    def test_every_base_function_code_has_an_explicit_runtime_dispatch(self):
        rows = json.loads(CATALOG.read_text(encoding="utf-8"))["function_codes"]
        for row in rows:
            code = row["function_code"]
            memory = MemoryStore(memory_profile("B").areas)
            control = Address("R", 700)
            original = struct.pack("<HHHhh", code, 0, 0, 0, 0) + bytes(32)
            memory.write_bytes(control, original)
            with self.subTest(direction=row["direction"], function_code=code):
                try:
                    if row["direction"] == "read":
                        execute_windr28(memory, control, None, "B", True, 0)
                    else:
                        execute_windw(memory, control, None, "B", None, 0, True, 0, {}, {})
                except ValueError as exc:
                    self.assertNotIn("has no handler", str(exc))
                else:
                    self.fail(f"function {code} unexpectedly completed without a fixture")
                self.assertEqual(memory.snapshot_bytes("R", 700, len(original)), original,
                                 "missing/invalid fixture must not partially update control or data memory")


if __name__ == "__main__":
    unittest.main()
