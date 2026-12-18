import unittest
import json
from importlib.resources import files
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import EXTENDED_PMC_LADDER_SUBS, memory_profile


class ProfileTests(unittest.TestCase):
    def test_compiler_checks_full_options_addresses_against_selected_profile(self):
        from fls.compiler.validator import compile_source
        from fls.domain.fanuc_document import ProfileMetadata

        memory_a = ProfileMetadata("30i-B PMC(MEM-A)", "binary", {}, "certain")
        valid = compile_source("SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64", profile_context=memory_a)
        self.assertTrue(valid.valid, valid.diagnostics)
        invalid = compile_source("SUB 1\nRD R1500.0\nWRT Y0.0\nSUB 2\nSUB 64", profile_context=memory_a)
        self.assertIn("PROFILE_ADDRESS_RANGE", {item.code for item in invalid.diagnostics})
        unknown = ProfileMetadata("other PMC", "binary", {}, "certain")
        rejected = compile_source("SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64", profile_context=unknown)
        self.assertIn("PROFILE_UNRECOGNIZED", {item.code for item in rejected.diagnostics})

    def test_exact_extended_ladder_opcode_availability_is_independent_of_memory_profile(self):
        self.assertEqual(EXTENDED_PMC_LADDER_SUBS, frozenset(range(221, 346)))
        for name in "ABCD":
            with self.subTest(profile=name):
                normal = memory_profile(name, extended=False)
                optioned = memory_profile(name, extended=True)
                for sub_id in EXTENDED_PMC_LADDER_SUBS:
                    self.assertFalse(normal.supports_sub(sub_id), (name, sub_id))
                    self.assertTrue(optioned.supports_sub(sub_id), (name, sub_id))
                for sub_id in (1, 220, 346, 41, 70):
                    self.assertTrue(normal.supports_sub(sub_id), (name, sub_id))
        self.assertFalse(memory_profile("D", extended=False,
                                        nonvolatile_expansion_40kb=True).supports_sub(221))

    def test_memory_sizes_follow_manual_table_216(self):
        expected = {"A": (1499, 2999), "B": (7999, 9999), "C": (15999, 19999), "D": (59999, 59999)}
        for name, (r_end, d_end) in expected.items():
            p = memory_profile(name)
            self.assertTrue(p.areas["R"].contains(r_end))
            self.assertTrue(p.areas["D"].contains(d_end))
            self.assertFalse(p.areas["D"].contains(d_end + 1))

    def test_io_holes_reserved_ranges_and_profile_system_flags(self):
        p = memory_profile("D")
        memory = MemoryStore(p.areas)
        self.assertTrue(p.areas["X"].contains(727))
        self.assertFalse(p.areas["X"].contains(128))
        self.assertFalse(p.areas["X"].contains(1000))
        self.assertIn("Z", p.areas)
        with self.assertRaises(ValueError): memory.read(Address("X", 1000))

    def test_0i_f_machine_managed_io_passthrough_is_opt_in_and_unforceable(self):
        from fls.engine.force import ForceTable
        ordinary = memory_profile("B")
        self.assertFalse(ordinary.areas["X"].contains(1000))
        profile = memory_profile("B", machine_managed_io_passthrough=True)
        self.assertTrue(profile.machine_managed_io_passthrough)
        memory = MemoryStore(profile.areas)
        memory.write_bit(Address("X", 1000, 0), True)
        memory.write_bit(Address("Y", 1127, 7), True)
        self.assertEqual(memory.read_bit(Address("X", 1000, 0)), 1)
        self.assertEqual(memory.read_bit(Address("Y", 1127, 7)), 1)
        for address in (Address("X", 1000, 0), Address("Y", 1127, 7)):
            with self.assertRaises(ValueError): ForceTable("R").set(address, True)

    def test_result_register_and_profile_area_metadata_are_stable(self):
        self.assertEqual(memory_profile("A").result_register_base, "R9000")
        self.assertEqual(memory_profile("B").result_register_base, "R9000")
        self.assertEqual(memory_profile("C").result_register_base, "Z0")
        self.assertEqual(memory_profile("D").result_register_base, "Z0")
        profile = memory_profile("D")
        with self.assertRaises(TypeError):
            profile.areas["NEW"] = profile.areas["D"]

    def test_alarm_display_range_follows_each_memory_type(self):
        for name, last in (("A", 9249), ("B", 9249), ("C", 9499), ("D", 9749)):
            with self.subTest(profile=name):
                area = memory_profile(name).areas["A"]
                self.assertTrue(area.contains(last))
                self.assertFalse(area.contains(last + 1))

    def test_memory_a_timer_precision_stops_at_9079(self):
        area = memory_profile("A").areas["T"]
        self.assertTrue(area.contains(9079))
        self.assertFalse(area.contains(9080))
        counter = memory_profile("A").areas["C"]
        self.assertTrue(counter.contains(5039))
        self.assertFalse(counter.contains(5040))

    def test_profile_protects_reserved_management_window(self):
        from fls.domain.memory import AreaSpec
        from fls.domain.addresses import Address
        from fls.domain.memory import MemoryStore

        memory = MemoryStore({"R": AreaSpec(0, 1200, True, ((0, 1200),), ((1000, 1127),))})
        memory.write(Address("R", 999), 1)
        with self.assertRaises(PermissionError):
            memory.write(Address("R", 1000), 1)
        with self.assertRaises(PermissionError):
            memory.write(Address("R", 999), 0x1234, 2)
        self.assertEqual(memory.read(Address("R", 999)), 1)

    def test_nonvolatile_option_does_not_change_runtime_d10000_validity(self):
        for name in ("C", "D"):
            default = memory_profile(name)
            expanded = memory_profile(name, nonvolatile_expansion_40kb=True)
            self.assertFalse(default.nonvolatile_expansion_40kb)
            self.assertTrue(expanded.nonvolatile_expansion_40kb)
            for profile in (default, expanded):
                self.assertTrue(profile.areas["D"].contains(10000))
                memory = MemoryStore(profile.areas)
                memory.write(Address("D", 10000), 0xA5)
                self.assertEqual(memory.read(Address("D", 10000)), 0xA5)
        with self.assertRaises(ValueError):
            memory_profile("B", nonvolatile_expansion_40kb=True)

    def test_audited_profile_resource_matches_runtime_profile_limits(self):
        resource = json.loads(files("fls.resources.profiles").joinpath("profiles.json").read_text(encoding="utf-8"))
        self.assertIn("table 2.1.6", resource["source"])
        option_data = resource["common"]["profile_notes"]["instruction_availability"][
            "extended_pmc_ladder_instruction_function"]
        self.assertEqual(option_data["sub_ids"], [221, 345])
        self.assertTrue(option_data["requires_option"])
        for name, profile_data in resource["profiles"].items():
            profile = memory_profile(name)
            for area in ("R", "D", "A", "T", "C", "K", "P"):
                self.assertTrue(profile.areas[area].contains(profile_data[area]), (name, area))
                self.assertFalse(profile.areas[area].contains(profile_data[area] + 1), (name, area))
            self.assertEqual(profile.areas["C"].intervals[-1][1], profile_data["fixed_C_end"])
            self.assertEqual(profile.result_register_base, profile_data["system"].split("-")[0])

    def test_every_declared_io_hole_and_reserved_window_is_rejected_by_default(self):
        resource = json.loads(files("fls.resources.profiles").joinpath("profiles.json").read_text(encoding="utf-8"))
        for name in "ABCD":
            profile = memory_profile(name)
            memory = MemoryStore(profile.areas)
            for first, last in resource["common"]["X_Y"]:
                self.assertTrue(profile.areas["X"].contains(first), (name, first))
                self.assertTrue(profile.areas["Y"].contains(last), (name, last))
            for address in (128, 199, 328, 399, 528, 599, 728, 999, 1000, 1127):
                with self.subTest(profile=name, address=address):
                    self.assertFalse(profile.areas["X"].contains(address))
                    self.assertFalse(profile.areas["Y"].contains(address))
                    with self.assertRaises(ValueError): memory.read(Address("X", address))

    def test_profile_specific_area_limits_and_protected_write_access(self):
        limits = {
            "A": {"R": 1499, "D": 2999, "A": 249, "T": 79, "C": 79, "K": 19, "P": 512},
            "B": {"R": 7999, "D": 9999, "A": 249, "T": 499, "C": 399, "K": 99, "P": 5000},
            "C": {"R": 15999, "D": 19999, "A": 499, "T": 999, "C": 799, "K": 199, "P": 5000},
            "D": {"R": 59999, "D": 59999, "A": 749, "T": 999, "C": 1199, "K": 299, "P": 5000},
        }
        for name, areas in limits.items():
            profile = memory_profile(name)
            store = MemoryStore(profile.areas)
            for area, last in areas.items():
                with self.subTest(profile=name, area=area):
                    self.assertTrue(profile.areas[area].contains(last))
                    self.assertFalse(profile.areas[area].contains(last + 1))
                    if area == "P":
                        with self.assertRaises(PermissionError): store.write(Address(area, last), 1)
                    else:
                        store.write(Address(area, last), 1)
                    with self.assertRaises(ValueError): store.read(Address(area, last + 1))
        self.assertNotIn("S", memory_profile("A").areas)
        for name in "BCD":
            self.assertTrue(memory_profile(name).areas["S"].contains(1))

    def test_expansion_option_is_persistence_metadata_not_a_range_option(self):
        for name in "CD":
            baseline = memory_profile(name)
            expanded = memory_profile(name, nonvolatile_expansion_40kb=True)
            self.assertEqual(baseline.areas["D"], expanded.areas["D"])
            self.assertFalse(baseline.nonvolatile_expansion_40kb)
            self.assertTrue(expanded.nonvolatile_expansion_40kb)

    def test_0if_memory_b_resource_matches_runtime_permissions_and_shared_flags(self):
        resource = json.loads(files("fls.resources.profiles").joinpath("0if_mem_b.json").read_text(encoding="utf-8"))
        profile = memory_profile("B", machine_managed_io_passthrough=True)
        self.assertEqual(resource["controller_type"], "0i-F PMC(MEM-B)")
        self.assertEqual(resource["areas"]["R"]["working_range"], [0, profile.areas["R"].intervals[0][1]])
        self.assertEqual(resource["areas"]["R"]["system_range"], list(profile.areas["R"].intervals[1]))
        self.assertEqual(resource["areas"]["T"]["ranges"], [list(value) for value in profile.areas["T"].intervals])
        self.assertEqual(resource["areas"]["C"]["ranges"], [list(value) for value in profile.areas["C"].intervals])
        self.assertEqual(resource["arithmetic_compare_result"]["area"], profile.result_register_base[0])
        self.assertEqual(resource["arithmetic_compare_result"]["range"], [9000, 9499])
        self.assertEqual(resource["nonvolatile_expansion_40kb"]["runtime_range_effect"], "none")
        self.assertTrue(profile.areas["X"].contains(1000))
        self.assertTrue(profile.areas["Y"].contains(1127))
        self.assertFalse(memory_profile("B").areas["X"].contains(1000))
        self.assertEqual(resource["instruction_options"]["extended_pmc_ladder_instruction_function_sub_ids"],
                         [221, 345])


if __name__ == "__main__": unittest.main()
