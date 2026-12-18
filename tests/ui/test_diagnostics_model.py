"""Load diagnostic summaries retain network, source and manual references."""
import unittest

from fls.domain.diagnostics import Diagnostic, Severity, SourceSpan
from fls.ui.diagnostics_model import format_diagnostics


class DiagnosticsModelTests(unittest.TestCase):
    def test_error_summary_has_count_network_line_and_root_cause(self):
        diagnostics = (
            Diagnostic("INVALID_BIT_ADDRESS", Severity.ERROR, "X0.8 vượt giới hạn bit.",
                       SourceSpan(2, 8), "2.1.7", 57, "Dùng bit 0–7."),
            Diagnostic("UNKNOWN_SUB", Severity.ERROR, "SUB 9999 không tồn tại.",
                       SourceSpan(4, 1), "2.1.9", 64),
        )
        summary, detail = format_diagnostics(
            diagnostics, "N00001: SUB 1\nN00001: RD X0.8\nN00002: SUB 1\nN00002: SUB 9999")
        self.assertEqual(summary, "2 lỗi · 0 cảnh báo")
        self.assertIn("dòng 2 · N00001", detail)
        self.assertIn("INVALID_BIT_ADDRESS", detail)
        self.assertIn("§2.1.7 trang 57", detail)
        self.assertIn("Cách khắc phục: Dùng bit 0–7.", detail)
        self.assertIn("dòng 4 · N00002", detail)


if __name__ == "__main__":
    unittest.main()
