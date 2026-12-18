import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import unittest

from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication, QPlainTextEdit

from fls.ui.source_scroll import highlight_current_line, scroll_editor_to_line


class SourceScrollTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_scrolls_to_canvas_line_and_preserves_editor_caret_and_selection(self):
        editor = QPlainTextEdit("\n".join(f"mnemonic line {line}" for line in range(800)))
        editor.resize(420, 280)
        editor.show()
        self.app.processEvents()
        cursor = QTextCursor(editor.document().findBlockByNumber(4))
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock,
                            QTextCursor.MoveMode.KeepAnchor)
        editor.setTextCursor(cursor)
        before = (editor.textCursor().position(), editor.textCursor().anchor())

        self.assertTrue(scroll_editor_to_line(editor, 500))
        self.app.processEvents()
        visible_line = editor.cursorForPosition(editor.viewport().rect().center()).blockNumber() + 1
        self.assertLessEqual(abs(visible_line - 500), 8)
        self.assertEqual((editor.textCursor().position(), editor.textCursor().anchor()), before)
        self.assertFalse(scroll_editor_to_line(editor, 0))
        self.assertFalse(scroll_editor_to_line(editor, 801))
        editor.close()

    def test_current_line_highlight_tracks_caret_without_selecting_text(self):
        editor = QPlainTextEdit("first line\ncurrent line\nthird line")
        cursor = QTextCursor(editor.document().findBlockByNumber(1))
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        editor.setTextCursor(cursor)
        highlight_current_line(editor)
        selections = editor.extraSelections()
        self.assertEqual(len(selections), 1)
        self.assertEqual(selections[0].cursor.blockNumber(), 1)
        self.assertFalse(selections[0].cursor.hasSelection())
        self.assertEqual(selections[0].format.background().color().name(), "#203640")
        editor.close()


if __name__ == "__main__":
    unittest.main()
