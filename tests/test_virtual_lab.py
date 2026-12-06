from importlib.util import find_spec
import json
from pathlib import Path
import sys
import threading
import unittest
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from id52mod.virtual_lab import (
    FRAME_SIZE,
    ID52VirtualLab,
    LabEvent,
    SIMULATION_NOTICE,
    default_demo_scenario,
    replay_scenario,
)
from id52_virtual_lab import make_lab_server


class VirtualLabTests(unittest.TestCase):
    def test_deterministic_cross_feature_replay_and_tx_protection(self):
        events = default_demo_scenario()
        t1 = replay_scenario(events)
        t2 = replay_scenario(events)
        self.assertEqual(t1.state_sha256, t2.state_sha256)
        self.assertEqual(t1.final_state, t2.final_state)
        self.assertFalse(t1.is_cpu_emulation)
        self.assertEqual(t1.notice, SIMULATION_NOTICE)
        self.assertEqual(t1.final_state["active_screen"], "quick-menu")
        self.assertEqual(t1.final_state["profile"], "Outdoor")
        self.assertEqual(t1.final_state["theme_bank"], 0)  # Outdoor sets White -> Daylight/Teal
        self.assertEqual(t1.final_state["battery"]["state"], "low")
        self.assertEqual(t1.final_state["rf_events_logged"], 2)  # VFO A + VFO B RX captured by SC-02
        self.assertEqual(t1.final_state["protected_tx_power"], "HIGH")

        # Verify live RX paused Instant Replay during step 5
        rx_yield_steps = [s for s in t1.steps if "replay:paused-for-rx" in s.summary]
        self.assertEqual(len(rx_yield_steps), 1)

    def test_key_lock_and_sd_removal_propagate_across_subsystems(self):
        lab = ID52VirtualLab()
        lab.apply_event(LabEvent(1000, "lock", {"key_locked": True, "lock_mode": "Normal"}))
        step_locked = lab.apply_event(LabEvent(1100, "key", {"key": "MIC_B", "duration_ms": 1200}))
        self.assertIn("blocked-lock", step_locked.summary)
        self.assertEqual(lab.active_screen, "dual-watch")

        # Removing SD hides SD-dependent items in Quick Menu and blocks Instant Replay safely.
        lab.apply_event(LabEvent(2000, "lock", {"key_locked": False}))
        lab.apply_event(LabEvent(2100, "sd", {"present": False}))
        step_rep = lab.apply_event(LabEvent(2200, "key", {"key": "MIC_B", "duration_ms": 1200}))
        self.assertIn("no-sd", step_rep.summary)

        # Profile rollback restores exact pre-profile theme bank and settings.
        lab.apply_event(LabEvent(3000, "profile", {"name": "Outdoor"}))
        self.assertEqual(lab.theme_bank, 0)
        lab.apply_event(LabEvent(3100, "profile", {"rollback": True}))
        self.assertEqual(lab.theme_bank, 1)

    @unittest.skipUnless(find_spec("PIL"), "requires Pillow")
    def test_renders_all_screens_and_loopback_http_api(self):
        lab = ID52VirtualLab()
        for screen in ("dual-watch", "quick-menu", "instant-replay", "battery", "smart-scan"):
            lab.apply_event(LabEvent(lab.clock_ms + 500, "screen", {"screen": screen}))
            img = lab.render_current_frame()
            self.assertEqual(img.size, FRAME_SIZE)

        # Loopback HTTP API smoke test (strictly 127.0.0.1)
        srv = make_lab_server("127.0.0.1", 0)
        port = srv.server_address[1]
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            with urlopen(f"http://127.0.0.1:{port}/api/state", timeout=5) as resp:
                state = json.loads(resp.read().decode("utf-8"))
                self.assertFalse(state["is_cpu_emulation"])
                self.assertEqual(state["active_screen"], "dual-watch")

            req = Request(
                f"http://127.0.0.1:{port}/api/event",
                data=json.dumps({"timestamp_ms": 1500, "kind": "profile", "payload": {"name": "Outdoor"}}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(req, timeout=5) as resp:
                res = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(res["state"]["theme_bank"], 0)

            with urlopen(f"http://127.0.0.1:{port}/api/frame.png", timeout=5) as resp:
                png = resp.read()
                self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        finally:
            srv.shutdown()
            srv.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
