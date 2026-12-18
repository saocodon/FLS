import hashlib
import json
from pathlib import Path
import re
import unittest

from fls.domain.fanuc_document import FanucDocument


ROOT = Path(__file__).resolve().parents[2]


class HienFixtureManifestTests(unittest.TestCase):
    def test_root_fixture_matches_reviewed_inventory(self):
        manifest = json.loads((ROOT / "tests/fixtures/hien/manifest.json").read_text(encoding="utf-8"))
        raw = (ROOT / manifest["fixture"]).read_bytes()
        document = FanucDocument(raw)
        ladder = document.editor_text
        self.assertEqual(len(raw), manifest["bytes"])
        self.assertEqual(hashlib.sha256(raw).hexdigest().upper(), manifest["sha256"])
        self.assertEqual([section.name for section in document.sections], manifest["sections"])
        self.assertEqual(len(document.symbols), manifest["symbol_entries"])
        self.assertEqual(sum(bool(x.comment1 or x.comment2) for x in document.symbols.values()),
                         manifest["symbol_comments"])
        self.assertEqual(len(re.findall(r"^\s*N\d{5}:", ladder, re.MULTILINE)), manifest["networks"])
        network_ids = re.findall(r"^\s*(N\d{5}):", ladder, re.MULTILINE)
        self.assertEqual(network_ids[0], manifest["first_network"])
        self.assertEqual(network_ids[-1], manifest["last_network"])
        sub_pattern = r"^\s*(?:N\d{5}:\s*)?SUB\s+(\d+)\b"
        self.assertEqual(sorted({int(x) for x in re.findall(sub_pattern, ladder, re.MULTILINE)}),
                         manifest["sub_ids"])
        self.assertEqual(len(re.findall(r"^\s*(?:N\d{5}:\s*)?SUB\s+\d+\b", ladder, re.MULTILINE)),
                         manifest["sub_lines"])
        self.assertEqual(len(re.findall(r"^\s*(?:N\d{5}:\s*)?TMR\s+\d+\b", ladder, re.MULTILINE)),
                         manifest["direct_tmr_lines"])
        self.assertEqual(len(re.findall(r"^\s*(?:N\d{5}:\s*)?DEC\s+[A-Z]\d+(?:\.\d+)?\b", ladder, re.MULTILINE)),
                         manifest["direct_dec_lines"])
        self.assertEqual(len(re.findall(r"^\s*;\[[^\r\n]*\]", ladder, re.MULTILINE)),
                         manifest["net_comments"])
        self.assertTrue(raw.endswith(b"\x1a"))


if __name__ == "__main__":
    unittest.main()
