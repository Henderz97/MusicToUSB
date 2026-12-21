"""Local integration tests. Uses only generated audio and a loopback server."""
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import wave

import audio_core as core
import MusicToUSB
import consent
from MusicToUSB import save, preferences


class Tests(unittest.TestCase):
    def test_consent(self):
        pages = consent.documents(consent.ROOT)
        self.assertIn("# Disclaimer", pages[0])
        self.assertIn("# הבהרת אחריות", pages[1])
        self.assertIsNone(consent.confirm(consent.ROOT, None, lambda _: False))
        revision = consent.confirm(consent.ROOT, None, lambda _: True)
        self.assertTrue(revision)
        self.assertEqual(consent.confirm(consent.ROOT, revision, self.fail), revision)
        with patch.object(consent, "documents", return_value=(pages[0], pages[1] + " edit")):
            self.assertIsNone(consent.confirm(consent.ROOT, revision, lambda _: False))

    def test_documented_version(self):
        self.assertTrue(MusicToUSB.__doc__.startswith(f"MusicToUSB {MusicToUSB.VERSION} "))

    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.stop = threading.Event()

    def test_audio(self):
        with wave.open(str(self.root / "track.wav"), "wb") as w:
            w.setparams((1, 2, 44100, 0, "NONE", ""))
            w.writeframes(b"\0\0" * 44100)
        handler = functools.partial(SimpleHTTPRequestHandler, directory=str(self.root))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}/track.wav"
        out = self.root / "מוזיקה"
        events = []

        def fetch(address, fmt, rate):
            try:
                return core.download(address, out, fmt, rate, self.stop,
                                     lambda p, s: events.append(p))
            except Exception as error:
                if getattr(error, "unexpected_errors", None):
                    raise error.unexpected_errors[0] from error
                raise

        for fmt, rate in [("MP3", "192"), ("M4A", "128"), ("WAV", "PCM")]:
            path, new = fetch(url, fmt, rate)
            self.assertTrue(new and path.stat().st_size > 500)
            self.assertEqual(fetch(url, fmt, rate), (path, False))
        self.assertIn(100, events)
        self.assertTrue(fetch(url + "?second", "MP3", "192")[1])
        self.assertTrue(fetch(url, "MP3", "320")[1])
        self.assertEqual(len(list(out.iterdir())), 5)

    def test_copy(self):
        usb = self.root / "usb"
        usb.mkdir()
        files = [self.root / n for n in ("a.mp3", "b.wav")]
        for f in files:
            f.write_bytes(b"new")
        (usb / "a.mp3").write_bytes(b"old")
        for _ in range(2):
            self.assertEqual(core.copy_all(files, usb, self.stop, lambda *a: None), (1, 1))
        self.assertEqual((usb / "a.mp3").read_bytes(), b"old")
        self.assertEqual((usb / "b.wav").read_bytes(), b"new")

    def test_list(self):
        url = "https://example.org/list"
        with patch.object(core.yt_dlp, "YoutubeDL") as mock:
            ydl = mock.return_value.__enter__.return_value
            ydl.extract_info.return_value = {"entries": [{"url": url + "/1"}, None,
                                                         {"webpage_url": url + "/2"}]}
            self.assertEqual(list(core.expand(url, False, self.stop)), [url])
            self.assertEqual(list(core.expand(url, True, self.stop)), [url + "/1", None, url + "/2"])
            self.stop.set()
            self.assertFalse(list(core.expand(url, True, self.stop)))

    def test_names(self):
        self.assertEqual(core.title({"title": "שיר (Live)"}), "שיר (Live)")
        self.assertEqual(core.title({"title": "CON.txt"}), "_CON.txt")
        self.assertEqual(core.links("youtu.be/abc\nyoutu.be/abc"), ["https://youtu.be/abc"])
        self.assertEqual(core.identity("https://youtu.be/abc"),
                         core.identity("https://www.youtube.com/watch?v=abc&list=1"))
        with self.assertRaises(ValueError):
            core.links("file:///local")

    def test_settings(self):
        path = self.root / "settings.json"
        self.assertEqual(preferences(path), {})
        values = {"folder": "מוזיקה", "dark": True, "he": True}
        save(values, path)
        self.assertEqual(preferences(path), values)


if __name__ == "__main__":
    unittest.main()
