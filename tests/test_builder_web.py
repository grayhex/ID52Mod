import http.client
import json
from pathlib import Path
import re
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from id52mod.builder_web import make_server


class BuilderWebTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.server = make_server(Path(self.temp.name) / "outputs", 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.client = http.client.HTTPConnection("127.0.0.1", self.server.server_port)
        self.client.request("GET", "/")
        response = self.client.getresponse()
        self.cookie = response.getheader("Set-Cookie").split(";", 1)[0]
        html = response.read().decode()
        self.token = re.search("const token = '([a-f0-9]+)'", html)[1]
        self.assertIn("OFFLINE ONLY", html)

    def tearDown(self):
        self.client.close()
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.server.session.close()
        self.temp.cleanup()

    def post(self, path, body=b"{}", *, authorized=True, origin=None):
        headers = {"Cookie": self.cookie}
        if authorized:
            headers["X-ID52-Token"] = self.token
        if origin:
            headers["Origin"] = origin
        self.client.request("POST", path, body=body, headers=headers)
        response = self.client.getresponse()
        return response.status, json.loads(response.read())

    def test_upload_and_option_validation_share_local_session(self):
        status, source = self.post("/api/upload?kind=source", b"fixture source")
        self.assertEqual(status, 200)
        self.assertTrue(self.server.session.uploads[source["token"]][1].exists())
        status, result = self.post("/api/build", json.dumps({"profile": "invalid"}).encode())
        self.assertEqual(status, 400)
        self.assertIn("profile", result["error"])
        status, _ = self.post("/api/build", b'{"profile":["current"]}')
        self.assertEqual(status, 400)
        status, _ = self.post("/api/build", b'{"source":[],"font":{}}')
        self.assertEqual(status, 400)
        status, _ = self.post("/api/upload?kind=font", b"fixture", authorized=False)
        self.assertEqual(status, 403)
        status, _ = self.post("/api/upload?kind=font", b"fixture", origin="https://example.com")
        self.assertEqual(status, 403)

    def test_cancel_removes_pending_uploads_and_invalidates_inflight_generation(self):
        _, upload = self.post("/api/upload?kind=source", b"fixture")
        path = self.server.session.uploads[upload["token"]][1]
        generation = self.server.session.upload_generation
        status, _ = self.post("/api/cancel")
        self.assertEqual(status, 200)
        self.assertFalse(path.exists())
        with self.assertRaisesRegex(ValueError, "cancelled"):
            self.server.session.upload("source", b"late upload", generation)

    def test_browser_build_progress_and_uploaded_file_cleanup(self):
        def fixture_build(source, font, output, **options):
            options["progress"]("Verified fixture", release="1.27")
            output.mkdir(parents=True)
            (output / "build-report.json").write_text("{}")
        _, source = self.post("/api/upload?kind=source", b"fixture source")
        _, font = self.post("/api/upload?kind=font", b"fixture font")
        uploads = [entry[1] for entry in self.server.session.uploads.values()]
        with patch("id52mod.builder_web.build", side_effect=fixture_build):
            status, job = self.post("/api/build", json.dumps({"source": source["token"], "font": font["token"]}).encode())
            self.assertEqual(status, 200)
            self.server.session.thread.join(timeout=5)
        state = self.server.session.snapshot()["jobs"][job["id"]]
        self.assertEqual(state["status"], "complete")
        self.assertEqual(state["release"], "1.27")
        self.assertEqual(state["files"], ["build-report.json"])
        self.assertTrue(all(not path.exists() for path in uploads))

    def test_downloads_require_completed_build_and_reject_escape(self):
        session = self.server.session
        output = session.output_root / "fixture"
        output.mkdir(parents=True)
        (output / "review.html").write_text("review")
        session.jobs["fixture"] = {"status": "running"}
        with self.assertRaisesRegex(ValueError, "successful verification"):
            session.file("fixture", "review.html")
        session.jobs["fixture"]["status"] = "complete"
        self.assertTrue(session.file("fixture", "review.html").samefile(output / "review.html"))
        for relative in ("../../outside", "C:/Windows", "..\\outside", "/etc/passwd"):
            with self.assertRaisesRegex(ValueError, "Invalid output"):
                session.file("fixture", relative)
        self.client.request("GET", "/files/fixture/review.html", headers={"Cookie": self.cookie})
        response = self.client.getresponse()
        self.assertEqual(response.status, 200)
        self.assertEqual(response.read(), b"review")
        self.client.request("GET", "/api/status", headers={"Host": "evil.example"})
        response = self.client.getresponse()
        self.assertEqual(response.status, 403)
        response.read()
