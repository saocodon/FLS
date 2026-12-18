"""Network-scoped, lossless serialization checks for the HIEN full-options file."""
from pathlib import Path
import re
import unittest

from fls.domain.fanuc_document import FanucDocument


ROOT = Path(__file__).resolve().parents[2]


class HienRoundTripTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = (ROOT / "HIEN.txt").read_bytes()
        cls.document = FanucDocument(cls.raw)

    def test_no_edit_round_trip_is_byte_identical_including_control_z(self):
        self.assertEqual(self.document.to_bytes(self.document.editor_text), self.raw)
        self.assertTrue(self.raw.endswith(b"\x1a"))

    def test_one_network_edit_preserves_all_other_model_and_network_bytes(self):
        marker = b"RD         X17.7"
        replacement = b"RD.NOT     X17.7"
        self.assertIn(marker, self.raw)
        edited = self.document.editor_text.replace(marker.decode(), replacement.decode(), 1)
        result = self.document.to_bytes(edited)
        self.assertEqual(result, self.raw.replace(marker, replacement, 1))
        self.assertEqual(FanucDocument(result).editor_text, edited)

    def test_network_numbering_cannot_be_reassigned_during_ladder_serialization(self):
        source = self.document.editor_text
        original_header = "N00010:"
        changed_header = "N99010:"
        self.assertIn(original_header, source)
        with self.assertRaisesRegex(ValueError, "Network IDs and order"):
            self.document.to_bytes(source.replace(original_header, changed_header, 1))

    def test_mixed_newline_and_control_z_sections_remain_byte_exact(self):
        raw = (b"%@A\n%@0\r\n4 0i-F PMC(MEM-B)\r\n%\n%@3\r\n"
               b"N00001: RD X0.0\n WRT Y0.0\r\n%\n%@E\r\n\x1a")
        document = FanucDocument(raw)
        edited = document.editor_text.replace("WRT Y0.0", "WRT Y0.1")
        expected = raw.replace(b"WRT Y0.0", b"WRT Y0.1")
        self.assertEqual(document.to_bytes(edited), expected)

    def test_contact_branch_and_function_block_edits_preserve_full_options(self):
        source = self.document.editor_text
        cases = (
            ("N00003", "OR.NOT     R506.1", "AND.NOT    R506.1"),
            ("N00010", "         AND        Y6.5", "         RD.STK     X0.0\n"
             "         AND        X0.1\n         OR.STK\n         AND        Y6.5"),
            ("N00141", "R700    ;(R700    )", "R702    ;(R702    )"),
        )
        section = self.document.ladder_section
        original_prefix = self.raw[:section.content_start]
        original_suffix = self.raw[section.content_end:]
        for network_id, old, new in cases:
            with self.subTest(network=network_id):
                lines = source.splitlines(keepends=True)
                starts = [index for index, line in enumerate(lines)
                          if re.match(r"^\s*N\d{5}:", line)]
                target = next(index for index in starts
                              if re.match(r"^\s*" + network_id + r":", lines[index]))
                end = next((index for index in starts if index > target), len(lines))
                block = "".join(lines[target:end])
                self.assertEqual(block.count(old), 1)
                lines[target:end] = [block.replace(old, new, 1)]
                edited = "".join(lines)
                changes = self.document.network_diff(edited)
                self.assertEqual([item["network_id"] for item in changes], [network_id])
                result = self.document.to_bytes(edited)
                exported = FanucDocument(result)
                self.assertEqual(result[:section.content_start], original_prefix)
                self.assertEqual(result[exported.ladder_section.content_end:], original_suffix)
                self.assertEqual(exported.editor_text, edited)
                self.assertTrue(result.endswith(b"\x1a"))


if __name__ == "__main__":
    unittest.main()
