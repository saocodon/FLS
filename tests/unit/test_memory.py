import unittest
from fls.domain.addresses import Address
from fls.domain.memory import AreaSpec, MemoryStore


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.mem = MemoryStore({"R": AreaSpec(10, 19)})

    def test_little_endian_and_signed(self):
        a = Address("R", 10)
        self.mem.write(a, 0x1234, 2)
        self.assertEqual(self.mem.data["R"][:2], b"\x34\x12")
        self.mem.write(a, -2, 2, signed=True)
        self.assertEqual(self.mem.read(a, 2, signed=True), -2)

    def test_bit_write_preserves_neighbor_bits(self):
        a = Address("R", 11)
        self.mem.write(a, 0b10100000)
        self.mem.write_bit(Address("R", 11, 2), True)
        self.assertEqual(self.mem.read(a), 0b10100100)

    def test_range_and_bcd_validation(self):
        with self.assertRaises(ValueError): self.mem.read(Address("R", 19), 2)
        self.mem.write(Address("R", 12), 0x1A)
        with self.assertRaises(ValueError): self.mem.read_bcd(Address("R", 12), 1)

    def test_multi_write_prevalidates_all_ranges_before_commit(self):
        self.mem.write(Address("R", 10), 0x11)
        with self.assertRaises(ValueError):
            self.mem.write_many(((Address("R", 10), b"\x22"),
                                 (Address("R", 19), b"\x33\x44")))
        self.assertEqual(self.mem.read(Address("R", 10)), 0x11)


if __name__ == "__main__": unittest.main()
