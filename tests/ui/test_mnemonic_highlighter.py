import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import unittest

from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QApplication

from fls.ui.mnemonic_highlighter import MnemonicHighlighter, manual_pdf_page


class MnemonicHighlighterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_highlights_instructions_addresses_comments_and_keeps_source(self):
        source = "SUB 1\nRD X0.0\nAND.NOT X0.1\nWRT Y0.0\n$1 'Vacuum active'"
        document = QTextDocument(source)
        highlighter = MnemonicHighlighter(document)
        highlighter.rehighlight()
        self.app.processEvents()
        formatted = [item for block in iter_blocks(document) for item in block.layout().formats()]
        colors = {item.format.foreground().color().name() for item in formatted}
        self.assertIn("#f0c674", colors)
        self.assertIn("#8bd49c", colors)
        self.assertIn("#91a7a0", colors)
        self.assertEqual(document.toPlainText(), source)

    def test_manual_printed_pages_map_to_the_correct_pdf_pages(self):
        self.assertEqual(manual_pdf_page(210), 232)
        self.assertEqual(manual_pdf_page(499), 521)
        with self.assertRaises(ValueError):
            manual_pdf_page(0)


def iter_blocks(document):
    block = document.begin()
    while block.isValid():
        yield block
        block = block.next()


if __name__ == "__main__":
    unittest.main()
