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

    def test_pr41_regressions_quick_menu_return_active_sd_abort_and_fingerprint(self):
        # 1. Launching Instant Replay via Quick Menu -> BACK returns to operating screen (not closed menu).
        lab = ID52VirtualLab()
        lab.apply_event(LabEvent(1000, "key", {"key": "QUICK"}))
        # Move to voice_player in DEFAULT_PRO_ORDER (index 3 in memory mode: backlight, band_scope, voice_rec, voice_player)
        for t in (1100, 1200, 1300):
            lab.apply_event(LabEvent(t, "quick_menu", {"op": "move", "delta": 1}))
        self.assertEqual(lab.quick_menu_nav.current().action_id, "voice_player")
        lab.apply_event(LabEvent(1400, "quick_menu", {"op": "select"}))
        self.assertEqual(lab.active_screen, "instant-replay")
        lab.apply_event(LabEvent(1500, "key", {"key": "BACK"}))
        self.assertEqual(lab.active_screen, "dual-watch")

        # 2. Removing SD or starting recording mid-playback aborts active replay immediately.
        lab.apply_event(LabEvent(2000, "key", {"key": "MIC_B", "duration_ms": 1200}))
        self.assertEqual(lab.active_screen, "instant-replay")
        s_abort = lab.apply_event(LabEvent(2500, "sd", {"present": False}))
        self.assertIn("replay-aborted:no-sd", s_abort.summary)
        self.assertEqual(lab.active_screen, "dual-watch")
        s_adv = lab.apply_event(LabEvent(3000, "replay_advance", {"delta_ms": 1000}))
        self.assertEqual(s_adv.summary, "replay idle")

        # Same for recording_active during live playback
        lab.apply_event(LabEvent(3500, "sd", {"present": True, "recording_active": False}))
        lab.apply_event(LabEvent(3600, "key", {"key": "MIC_B", "duration_ms": 1200}))
        s_rec = lab.apply_event(LabEvent(3700, "sd", {"recording_active": True}))
        self.assertIn("replay-aborted:conflict-recording", s_rec.summary)
        self.assertEqual(lab.active_screen, "dual-watch")

        # 3. Replay fingerprint MUST change when Quick Menu cursor moves by 1 vs 2 items.
        t_move1 = replay_scenario([LabEvent(1000, "key", {"key": "QUICK"}), LabEvent(2000, "quick_menu", {"op": "move", "delta": 1})])
        t_move2 = replay_scenario([LabEvent(1000, "key", {"key": "QUICK"}), LabEvent(2000, "quick_menu", {"op": "move", "delta": 2})])
        self.assertNotEqual(t_move1.state_sha256, t_move2.state_sha256)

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

    @unittest.skipUnless(find_spec("PIL"), "requires Pillow")
    def test_audit44_replay_pause_status_quick_menu_live_refresh_and_cyrillic_fonts(self):
        from id52mod.preview_fonts import load_preview_font, supports_cyrillic

        # 1. Audit #14: Cyrillic letters stay distinct even when font_path is None or missing.
        f_none = load_preview_font(None, 14, require_cyrillic=True)
        f_bad = load_preview_font(Path("/nonexistent/missing-font.otf"), 14, require_cyrillic=True)
        self.assertTrue(supports_cyrillic(f_none))
        self.assertTrue(supports_cyrillic(f_bad))
        self.assertNotEqual(bytes(f_none.getmask("А")), bytes(f_none.getmask("Я")))

        # 2. Audit #11: Instant Replay playing -> paused-for-rx -> playing updates BOTH API status & frame bytes.
        lab = ID52VirtualLab()
        lab.apply_event(LabEvent(1000, "screen", {"screen": "instant-replay"}))
        st_play = lab.snapshot_state()["replay"]
        self.assertEqual(st_play["status"], "playing")
        self.assertFalse(st_play["paused"])
        png_play = lab.render_current_frame().tobytes()

        lab.apply_event(LabEvent(1500, "rx", {"vfo": "A", "level": 11, "squelch_open": True}))
        st_paused = lab.snapshot_state()["replay"]
        self.assertEqual(st_paused["status"], "paused-for-rx")
        self.assertTrue(st_paused["paused"])
        png_paused = lab.render_current_frame().tobytes()
        self.assertNotEqual(png_play, png_paused)

        # Clear live RX and resume -> status returns to "playing" and advances position.
        lab.apply_event(LabEvent(2000, "rx", {"vfo": "A", "level": 0, "squelch_open": False}))
        lab.apply_event(LabEvent(2500, "replay_advance", {"delta_ms": 2000, "resume": True}))
        st_resumed = lab.snapshot_state()["replay"]
        self.assertEqual(st_resumed["status"], "playing")
        self.assertFalse(st_resumed["paused"])
        self.assertEqual(st_resumed["position_ms"], 2000)
        png_resumed = lab.render_current_frame().tobytes()
        self.assertNotEqual(png_paused, png_resumed)

        # 3. Audit #13: Open Quick Menu reacts immediately to language switch and SD removal.
        lab2 = ID52VirtualLab()
        lab2.apply_event(LabEvent(100, "language", {"language": "en"}))
        lab2.apply_event(LabEvent(200, "key", {"key": "QUICK"}))
        lab2.apply_event(LabEvent(300, "quick_menu", {"op": "move", "delta": 1}))  # select band_scope
        self.assertEqual(lab2.snapshot_state()["quick_menu"]["selected_action"], "band_scope")
        self.assertEqual(lab2.snapshot_state()["quick_menu"]["language"], "en")
        qm_en_bytes = lab2.render_current_frame().tobytes()

        lab2.apply_event(LabEvent(400, "language", {"language": "ru"}))
        self.assertEqual(lab2.snapshot_state()["quick_menu"]["language"], "ru")
        self.assertEqual(lab2.snapshot_state()["quick_menu"]["selected_action"], "band_scope")
        qm_ru_bytes = lab2.render_current_frame().tobytes()
        self.assertNotEqual(qm_en_bytes, qm_ru_bytes)

        # Removing SD while Quick Menu is open hides voice_rec and voice_player immediately.
        self.assertIn("voice_rec", lab2.snapshot_state()["quick_menu"]["visible_actions"])
        self.assertIn("voice_player", lab2.snapshot_state()["quick_menu"]["visible_actions"])
        lab2.apply_event(LabEvent(500, "sd", {"present": False}))
        visible_no_sd = lab2.snapshot_state()["quick_menu"]["visible_actions"]
        self.assertNotIn("voice_rec", visible_no_sd)
        self.assertNotIn("voice_player", visible_no_sd)
        self.assertEqual(lab2.snapshot_state()["quick_menu"]["selected_action"], "band_scope")


if __name__ == "__main__":
    unittest.main()
