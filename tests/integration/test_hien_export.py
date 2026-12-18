import unittest

from fls.compiler.validator import compile_source
from fls.domain.fanuc_document import FanucDocument


LADDER = ("N1:\nSUB 1\nRD X0.0\nWRT Y0.0\n"
          "N2:\nRD X0.1\nWRT Y0.1\n"
          "N3:\nSUB 2\nSUB 64\n")
RAW = (b"%@A\r\n%@0\r\n4 0i-F PMC(MEM-B)\r\nprotected-profile\r\n%\r\n"
       b"%@X-CUSTOM\r\nopaque-unknown-section\r\n%\r\n%@3\r\n" +
       LADDER.replace("\n", "\r\n").encode("ascii") +
       b"%\r\n%@E\r\n\x1a")


class HienExportTests(unittest.TestCase):
    def test_valid_changed_network_diff_and_save_preserve_protected_sections(self):
        document = FanucDocument(RAW)
        edited = LADDER.replace("RD X0.1", "RD.NOT X0.1", 1)
        compiled = compile_source(edited, profile_context=document.profile,
                                  message_context=document.messages)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        changes = document.network_diff(edited)
        self.assertEqual([item["network_id"] for item in changes], ["N2"])
        self.assertGreater(changes[0]["before_bytes"], 0)
        self.assertGreater(changes[0]["after_bytes"], 0)
        self.assertTrue(any("RD.NOT X0.1" in line for line in changes[0]["diff"]))
        output = document.to_bytes(edited)
        self.assertIn(b"opaque-unknown-section", output)
        self.assertIn(b"protected-profile", output)
        self.assertTrue(output.endswith(b"%@E\r\n\x1a"))
        self.assertEqual(FanucDocument(output).editor_text, edited)

    def test_invalid_stack_or_changed_network_identity_blocks_export(self):
        document = FanucDocument(RAW)
        invalid = LADDER.replace("RD X0.0", "PUSH\nRD X0.0", 1)
        compiled = compile_source(invalid, profile_context=document.profile)
        self.assertFalse(compiled.valid)
        with self.assertRaisesRegex(ValueError, "IDs and order"):
            document.network_diff(LADDER.replace("N2:", "N9:", 1))
        with self.assertRaisesRegex(ValueError, "IDs and order"):
            document.to_bytes(LADDER.replace("N2:", "N9:", 1))


if __name__ == "__main__":
    unittest.main()
