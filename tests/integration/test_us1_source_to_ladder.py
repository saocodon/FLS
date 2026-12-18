"""US1 source, compiled graph and single-scan worker journey."""
import queue
import threading
import unittest

from fls.compiler.ladder_graph import build_rungs
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.protocol import Command, CommandKind
from fls.engine.worker import worker_main


class SourceToLadderTests(unittest.TestCase):
    def test_branch_source_maps_contacts_and_coil_to_exact_source_lines(self):
        source = ("N00001: SUB 1\nN00002: RD X0.0\nAND.NOT X0.1\n"
                  "RD.STK X0.2\nOR.STK\nWRT Y0.0\nN00003: SUB 2\nN00004: SUB 64")
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        rung, = build_rungs(result.program)
        self.assertEqual(rung.line, 6)
        self.assertEqual(rung.coil_address, "Y0.0")
        self.assertEqual([contact.line for contact in rung.expression.children[0].children], [2, 3])
        self.assertEqual(rung.expression.children[1].line, 4)

    def test_one_scan_and_failed_load_leave_the_loaded_program_active(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        worker = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        worker.start()
        try:
            source = "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64"
            commands.put(Command(1, CommandKind.LOAD, {"source": source}, 0))
            loaded = acks.get(timeout=2)
            self.assertTrue(loaded.accepted, loaded.message)
            commands.put(Command(2, CommandKind.LOAD, {"source": "RD X0.8"}, loaded.session_revision))
            rejected = acks.get(timeout=2)
            self.assertFalse(rejected.accepted)
            self.assertEqual(rejected.session_revision, loaded.session_revision)
            commands.put(Command(3, CommandKind.SET_INPUT, {"address": "X0.0", "value": True}, loaded.session_revision))
            self.assertTrue(acks.get(timeout=2).accepted)
            commands.put(Command(4, CommandKind.RUN, {"cycles": 1}, loaded.session_revision))
            ran = acks.get(timeout=2)
            self.assertTrue(ran.accepted, ran.message)
            frame = frames.get(timeout=2)
            self.assertEqual(frame.virtual_time_ms, 8)
            self.assertEqual(frame.values["Y0"][:2], (1, 1))
            writer = next(index for index, instruction in enumerate(loaded.result.program.instructions)
                          if instruction.opcode == "WRT" and instruction.operands[0] == Address("Y", 0, 0))
            self.assertEqual(dict(frame.latest_writer)["Y0.0"], writer)
            self.assertIn((writer, True, True), frame.trace)
        finally:
            commands.put(Command(5, CommandKind.SHUTDOWN, {}, loaded.session_revision))
            acks.get(timeout=2)
            worker.join(timeout=2)
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
