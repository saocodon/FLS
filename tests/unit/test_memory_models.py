import unittest

from fls.ui.memory_model import MemoryTableModel, byte_format, format_numeric, parse_numeric
from fls.ui.io_model import IoTableModel
from fls.ui.force_model import ForceTableModel


class MemoryTableModelTests(unittest.TestCase):
    def test_page_bounds_and_byte_views(self):
        model = MemoryTableModel("R", 10, 14, page_size=3)
        self.assertEqual(model.page_count, 2)
        self.assertEqual(model.page_start, 10)
        model.set_page(1)
        model.set_page_bytes(13, bytes((255, 128)))
        self.assertEqual([(row.address, row.raw_hex, row.unsigned, row.signed)
                          for row in model.rows()],
                         [("R13", "FF", 255, -1), ("R14", "80", 128, -128)])
        with self.assertRaises(ValueError):
            model.set_page_bytes(12, b"\x00\x00")

    def test_signed_and_unsigned_widths_reject_overflow(self):
        self.assertEqual(parse_numeric("-32768", width=2, signed=True), b"\x00\x80")
        self.assertEqual(format_numeric(b"\x00\x80", signed=True), "-32768")
        self.assertEqual(parse_numeric("0xFFFF", width=2, base=16), b"\xff\xff")
        with self.assertRaises(ValueError):
            parse_numeric("256", width=1)
        with self.assertRaises(ValueError):
            parse_numeric("-1", width=1)
        with self.assertRaises(ValueError):
            parse_numeric("128", width=1, signed=True)
        self.assertEqual(byte_format(10, 2), "00001010")

    def test_io_pages_preserve_raw_effective_and_sampled_bytes(self):
        model = IoTableModel("X", 0, 70, page_size=32)
        self.assertEqual(model.page_count, 3)
        model.update({"X0": (0, 1, 0), "Y0": (1, 1, None), "R0": (9, 9, None)})
        self.assertEqual(model.rows()[0].raw, 0)
        self.assertEqual(model.rows()[0].effective, 1)
        self.assertEqual(model.rows()[0].sampled, 0)
        self.assertEqual(model.rows()[0].bits, "00000001")
        self.assertEqual(model.rows()[1].bits, "????????")

    def test_force_table_tracks_actual_values_and_pages(self):
        model = ForceTableModel(page_size=1)
        model.update((("Y0.2", True), ("Y0.0", False)),
                     {"Y0": (0, 4, None)})
        self.assertEqual(model.page_count, 2)
        self.assertEqual(model.rows()[0].address, "Y0.0")
        self.assertFalse(model.rows()[0].value)
        self.assertFalse(model.rows()[0].raw)
        self.assertFalse(model.rows()[0].effective)
        model.set_page(1)
        self.assertEqual(model.rows()[0].address, "Y0.2")
        self.assertTrue(model.rows()[0].effective)


if __name__ == "__main__":
    unittest.main()
