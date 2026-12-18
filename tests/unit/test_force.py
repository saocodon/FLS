import unittest
from fls.domain.addresses import Address
from fls.domain.memory import AreaSpec, MemoryStore
from fls.engine.force import ForceTable


class ForceTests(unittest.TestCase):
    def test_replace_overlay_and_release(self):
        memory = MemoryStore({"Y": AreaSpec(0, 3)})
        bit = Address("Y", 0, 1)
        memory.write_bit(bit, False)
        forces = ForceTable()
        forces.set(bit, True)
        forces.set(bit, False)
        self.assertFalse(forces.get(bit))
        self.assertFalse(memory.read_bit(bit))
        self.assertTrue(forces.release(bit))
        self.assertEqual(len(forces.items()), 0)

    def test_replacing_force_and_releasing_uses_current_unforced_value(self):
        memory = MemoryStore({"Y": AreaSpec(0, 1)})
        bit = Address("Y", 0, 2)
        forces = ForceTable()
        memory.write(Address("Y", 0), 0b10000000)
        forces.set(bit, True, command_id=1)
        forces.set(bit, False, command_id=2)
        self.assertEqual(forces.get(bit), False)
        self.assertEqual(forces.apply_byte("Y", 0, memory.read(Address("Y", 0))), 0b10000000)
        memory.write(Address("Y", 0), 0b00000100)
        self.assertEqual(forces.apply_byte("Y", 0, memory.read(Address("Y", 0))), 0)
        self.assertEqual(memory.read(Address("Y", 0)), 0b00000100)
        self.assertTrue(forces.release(bit))
        self.assertEqual(memory.read(Address("Y", 0)), 0b00000100)
        self.assertEqual(forces.apply_byte("Y", 0, memory.read(Address("Y", 0))), 0b00000100)

    def test_multiple_forces_share_byte_without_touching_neighbor_bits(self):
        memory = MemoryStore({"Y": AreaSpec(0, 1)})
        forces = ForceTable()
        forces.set(Address("Y", 0, 0), True)
        forces.set(Address("Y", 0, 7), False)
        raw = 0b01000010
        self.assertEqual(forces.apply_byte("Y", 0, raw), 0b01000011)
        self.assertEqual(raw, 0b01000010)

    def test_force_rejects_system_and_byte(self):
        with self.assertRaises(ValueError): ForceTable().set(Address("Y", 0), True)
        with self.assertRaises(ValueError): ForceTable().set(Address("S", 0, 0), True)
        with self.assertRaises(ValueError): ForceTable("R").set(Address("R", 9000, 0), True)
        with self.assertRaises(ValueError): ForceTable("Z").set(Address("Z", 0, 0), True)
        self.assertTrue(ForceTable("Z").set(Address("R", 9000, 0), True))
        with self.assertRaises(ValueError): ForceTable().set(Address("T", 9000, 0), True)


if __name__ == "__main__": unittest.main()
