"""HIEN search resolves metadata back to its source line and address."""
from pathlib import Path
import unittest

from fls.domain.fanuc_document import FanucDocument
from fls.ui.search import search_source


ROOT = Path(__file__).resolve().parents[2]


class HienNavigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.document = FanucDocument((ROOT / "HIEN.txt").read_bytes())

    def test_address_and_relay_comment_search_return_exact_line(self):
        source = self.document.editor_text
        address_hit = search_source(source, "X0.1", symbols=self.document.symbols,
                                    messages=self.document.messages)
        comment_hit = search_source(source, "MAG2 CCW SWITCH", symbols=self.document.symbols,
                                    messages=self.document.messages)
        self.assertIsNotNone(address_hit)
        self.assertIsNotNone(comment_hit)
        self.assertEqual(address_hit.address, "X0.1")
        self.assertEqual(comment_hit.address, "X0.1")
        self.assertEqual(comment_hit.category, "symbol")

    def test_message_and_network_comment_search_resolve_to_source(self):
        source = self.document.editor_text
        message_hit = search_source(source, "EMERGENCY STOP", symbols=self.document.symbols,
                                   messages=self.document.messages)
        self.assertIsNotNone(message_hit)
        self.assertEqual(message_hit.address, "A0.0")
        self.assertEqual(message_hit.category, "message")
        net_source = 'N00001: RD X0.0 ;[guard circuit]\nWRT Y0.0'
        net_hit = search_source(net_source, "guard circuit")
        self.assertEqual((net_hit.line, net_hit.category), (1, "source"))


if __name__ == "__main__":
    unittest.main()
