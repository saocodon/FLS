"""Force/input worker journey reflected by live Ladder and raw/effective UI."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import queue
import threading
import time
import unittest
from types import SimpleNamespace

from PySide6.QtWidgets import QApplication, QMenu

from fls.compiler.validator import compile_source
from fls.engine.protocol import Command, CommandKind
from fls.engine.worker import worker_main
from fls.ui.ladder_scene import LadderView
from fls.application import should_release_momentary_input
from fls.ui.memory_model import byte_format


class ForceUiJourneyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_ten_scan_force_then_release_updates_raw_effective_and_ladder(self):
        source = "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64"
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        worker = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        worker.start()
        revision = 0
        command_id = 0

        def send(kind, payload=None):
            nonlocal command_id
            command_id += 1
            started = time.perf_counter()
            commands.put(Command(command_id, kind, payload or {}, revision))
            ack = acks.get(timeout=3)
            self.assertTrue(ack.accepted, ack.message)
            return (time.perf_counter() - started) * 1000

        view = LadderView()
        view.resize(1366, 768)
        view.set_program(compiled.program)
        view.show()
        self.app.processEvents()
        try:
            command_id = 1
            commands.put(Command(command_id, CommandKind.LOAD, {"source": source}, 0))
            loaded = acks.get(timeout=3)
            self.assertTrue(loaded.accepted, loaded.message)
            revision = loaded.session_revision
            self.assertLess(send(CommandKind.SET_FORCE, {"address": "Y0.0", "value": True}), 1000)
            self.assertLess(send(CommandKind.RUN, {"cycles": 10}), 1000)
            forced = frames.get(timeout=3)
            self.assertEqual(forced.cycle, 10)
            self.assertEqual(forced.values["Y0"][:2], (0, 1))
            view.set_frame(forced)
            view.show_context_menu_for_address("Y0.0")
            menu = QApplication.activePopupWidget()
            self.assertIsInstance(menu, QMenu)
            sections = [action.text() for action in menu.actions() if action.isSeparator()]
            self.assertTrue(any("Y0.0 · raw 0 · hiệu lực 1 · FORCE ON" in text
                                for text in (action.text() for action in menu.actions())))
            menu.close()

            send(CommandKind.RELEASE_FORCE, {"address": "Y0.0"})
            self.assertLess(send(CommandKind.RUN, {"cycles": 1}), 1000)
            released = frames.get(timeout=3)
            self.assertEqual(released.values["Y0"][:2], (0, 0))
            view.set_frame(released)
            self.assertEqual(view.contact_label("X0.0"), "I=0 · OPEN")

            send(CommandKind.PRESS_INPUT, {"address": "X0.0", "token": "journey"})
            self.assertLess(send(CommandKind.RUN, {"cycles": 1}), 1000)
            pressed = frames.get(timeout=3)
            self.assertEqual(pressed.values["X0"][2] & 1, 1)
            send(CommandKind.RELEASE_INPUT, {"token": "journey"})
            command_id += 1
            commands.put(Command(command_id, CommandKind.SHUTDOWN, {}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
        finally:
            view.close()
            self.app.processEvents()
            if worker.is_alive():
                command_id += 1
                commands.put(Command(command_id, CommandKind.SHUTDOWN, {}, revision))
            worker.join(timeout=3)
        self.assertFalse(worker.is_alive())

    def test_focus_loss_releases_hold_and_byte_format_is_stable(self):
        active, inactive = object(), object()
        self.assertFalse(should_release_momentary_input(None, inactive, active))
        self.assertFalse(should_release_momentary_input("held", active, active))
        self.assertTrue(should_release_momentary_input("held", inactive, active))
        self.assertEqual(byte_format(10, 16), "0A")
        self.assertEqual(byte_format(10, 10), "10")
        self.assertEqual(byte_format(10, 2), "00001010")


if __name__ == "__main__":
    unittest.main()
