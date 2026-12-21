import importlib.util
from pathlib import Path
import tempfile
import threading
from unittest.mock import patch
import wave

root = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('music', root/'MusicToUSB.py')
music = importlib.util.module_from_spec(spec)
spec.loader.exec_module(music)
assert music.song_title({'title': 'אייל גולן צליל מיתר Eyal Golan'}) == 'צליל מיתר'
assert music.song_title({'title': 'אייל גולן - עיר נמל [Music.By Tamir Zur]'}) == 'עיר נמל'
assert music.song_title({'title': 'מי שמאמין אייל גולן הקליפ הרשמי Eyal Golan'}) == 'מי שמאמין'
assert music.song_title({'track': 'Song', 'title': 'Other'}) == 'Song'
assert music.song_title({'title': 'CON'}) == '_CON'

class FakeDownloader:
    calls = 0
    def __init__(self, opts):
        self.source = Path(opts['outtmpl'].replace('%(ext)s', 'wav'))
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def extract_info(self, url, download):
        assert not download
        return {'title': 'אייל גולן - שיר בדיקה (Prod. by Test)'}
    def prepare_filename(self, info): return str(self.source)
    def process_info(self, info):
        FakeDownloader.calls += 1
        with wave.open(str(self.source), 'wb') as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(44100)
            audio.writeframes(b'\0\0' * 44100)

with tempfile.TemporaryDirectory() as folder:
    with patch.object(music.yt_dlp, 'YoutubeDL', FakeDownloader):
        result = music.download_one('https://example.com/test', folder, print, threading.Event())
        assert result.name == 'שיר בדיקה.mp3' and result.stat().st_size > 1000
        before = music.file_hash(result)
        again = music.download_one('https://example.com/another', folder, print, threading.Event())
        assert again == result and music.file_hash(result) == before
        assert FakeDownloader.calls == 1
print('PASS: titles, conversion and duplicate handling')
