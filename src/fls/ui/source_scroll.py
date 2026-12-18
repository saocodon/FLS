"""Keep the mnemonic editor positioned at a source line without moving its caret."""


def scroll_editor_to_line(editor, line: int) -> bool:
    """Center a 1-based source line in a QPlainTextEdit, preserving cursor/selection."""
    if line < 1:
        return False
    block = editor.document().findBlockByNumber(line - 1)
    if not block.isValid():
        return False

    previous_cursor = editor.textCursor()
    from PySide6.QtGui import QTextCursor

    editor.setTextCursor(QTextCursor(block))
    editor.centerCursor()
    target_scroll = editor.verticalScrollBar().value()
    editor.setTextCursor(previous_cursor)
    editor.verticalScrollBar().setValue(target_scroll)
    return True


def highlight_current_line(editor, color="#203640"):
    """Shade the editor's current line while leaving token foreground colors intact."""
    from PySide6.QtGui import QColor, QTextFormat
    from PySide6.QtWidgets import QTextEdit

    selection = QTextEdit.ExtraSelection()
    selection.cursor = editor.textCursor()
    selection.cursor.clearSelection()
    selection.format.setBackground(QColor(color))
    selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
    editor.setExtraSelections([selection])
    return selection
