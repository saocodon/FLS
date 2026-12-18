import unittest

from fls.compiler.validator import compile_source
from fls.domain.program import NetworkEditHistory


SOURCE = "N1:\nSUB 1\nRD X0.0\nWRT Y0.0\nN2:\nRD X0.1\nWRT Y0.1\nN3:\nSUB 2\nSUB 64\n"


def valid(source):
    return compile_source(source).valid


class NetworkEditHistoryTests(unittest.TestCase):
    def test_replace_is_network_scoped_and_undo_redo_preserves_other_network(self):
        history = NetworkEditHistory(SOURCE)
        replacement = "N1:\nSUB 1\nRD X0.0\nAND X0.1\nWRT Y0.0\n"
        result = history.replace("n1", replacement, valid)
        self.assertIn("AND X0.1", result)
        self.assertIn("RD X0.1", result)
        self.assertEqual(history.undo(), SOURCE)
        self.assertEqual(history.redo(), result)

    def test_invalid_edit_does_not_change_source_or_history(self):
        history = NetworkEditHistory(SOURCE)
        with self.assertRaisesRegex(ValueError, "compile validation"):
            history.replace("N1", "N1:\nSUB 1\nUNKNOWN X0.0\n", valid)
        self.assertEqual(history.source, SOURCE)
        self.assertFalse(history.can_undo)

    def test_editor_commit_accepts_one_changed_network_and_rejects_multi_network_changes(self):
        history = NetworkEditHistory(SOURCE)
        edited = SOURCE.replace("RD X0.1", "RD.NOT X0.1", 1)
        self.assertTrue(history.commit_source(edited, valid))
        self.assertEqual(history.source, edited)
        other = NetworkEditHistory(SOURCE)
        two_networks = SOURCE.replace("RD X0.0", "RD.NOT X0.0", 1).replace("RD X0.1", "RD.NOT X0.1", 1)
        self.assertFalse(other.commit_source(two_networks, valid))

    def test_network_copy_paste_assigns_unique_identity_and_can_undo_redo(self):
        history = NetworkEditHistory(SOURCE)
        copied = history.copy_network("N2")
        pasted = history.paste_copy("N1", "N4", copied, valid)
        self.assertLess(pasted.index("N1:"), pasted.index("N4:"))
        self.assertLess(pasted.index("N4:"), pasted.index("N2:"))
        self.assertEqual(pasted.count("N4:"), 1)
        self.assertEqual(history.undo(), SOURCE)
        redone = history.redo()
        self.assertLess(redone.index("N4:"), redone.index("N2:"))

    def test_network_identity_cannot_be_changed_or_duplicated(self):
        history = NetworkEditHistory(SOURCE)
        with self.assertRaisesRegex(ValueError, "retain exactly"):
            history.replace("N1", "N9:\nSUB 1\nSUB 64\n", valid)
        with self.assertRaisesRegex(ValueError, "unique"):
            history.paste_copy("N1", "N2", history.copy_network("N1"), valid)


if __name__ == "__main__":
    unittest.main()
