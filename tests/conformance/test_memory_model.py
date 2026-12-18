"""Randomized byte/word/dword and bit-view checks against plain bytearrays."""
import random
import unittest

from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile


class MemoryModelCrossCheckTests(unittest.TestCase):
    def test_seeded_width_and_bit_views_match_reference_bytes(self):
        rng = random.Random(0xF15)
        store = MemoryStore(memory_profile("D").areas)
        spec = store.specs["R"]
        reference = bytearray(spec.end - spec.start + 1)
        widths = (1, 2, 4)

        for _ in range(1500):
            width = rng.choice(widths)
            byte = rng.randint(spec.start, spec.end - width + 1)
            offset = byte - spec.start
            if rng.randrange(3):
                value = rng.getrandbits(width * 8)
                store.write(Address("R", byte), value, width)
                reference[offset:offset + width] = value.to_bytes(width, "little")
            else:
                expected = int.from_bytes(reference[offset:offset + width], "little")
                self.assertEqual(store.read(Address("R", byte), width), expected)

        for byte, expected in enumerate(reference, spec.start):
            self.assertEqual(store.read(Address("R", byte)), expected)
            for bit in range(8):
                self.assertEqual(store.read_bit(Address("R", byte, bit)), (expected >> bit) & 1)

        for _ in range(500):
            byte, bit = rng.randint(spec.start, spec.end), rng.randrange(8)
            value = bool(rng.getrandbits(1))
            store.write_bit(Address("R", byte, bit), value)
            mask = 1 << bit
            reference[byte - spec.start] = (reference[byte - spec.start] | mask) if value else (
                reference[byte - spec.start] & ~mask)
            self.assertEqual(store.read(Address("R", byte)), reference[byte - spec.start])


if __name__ == "__main__":
    unittest.main()
