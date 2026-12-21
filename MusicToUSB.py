"""Small Windows audio downloader. Use for audio you are entitled to download."""
import ctypes
import hashlib
import html
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from urllib.parse import urlparse, parse_qs

import imageio_ffmpeg
import yt_dlp

BASE = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
STARTERS = [
    ('מי שמאמין', 'https://www.youtube.com/watch?v=fsjVJKgjRuw'),
    ('צליל מיתר', 'https://www.youtube.com/watch?v=oKLLyDOczbY'),
    ('יפה שלי', 'https://www.youtube.com/watch?v=-ZWUycv07d0'),
]


def removable_drives():
    if os.name != 'nt':
        return []
    return [f'{letter}:\\' for letter in 'DEFGHIJKLMNOPQRSTUVWXYZ'
            if ctypes.windll.kernel32.GetDriveTypeW(f'{letter}:\\') == 2]


def valid_url(value):
    try:
        parsed = urlparse(value)
        return parsed.scheme in ('https', 'http') and bool(parsed.hostname)
    except ValueError:
        return False


def parse_links(text):
    text = re.sub(r'\\([_&])', r'\1', html.unescape(text))
    text = re.sub(r'\[[^\]]*\]\(([^\s)]+)\)', r'\1', text)
    urls = []
    for value in text.split():
        value = value.strip('<>')
        if re.match(r'^(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be)/', value, re.I):
            value = 'https://' + value
        if not valid_url(value):
            raise ValueError(f'Invalid link: {value}\nPaste a YouTube link or an http/https audio link.')
        parsed = urlparse(value)
        video = None
        if parsed.hostname in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com'):
            video = parse_qs(parsed.query).get('v', [None])[0]
        elif parsed.hostname in ('youtu.be', 'www.youtu.be'):
            video = parsed.path.strip('/')
        if video and re.fullmatch(r'[\w-]{11}', video):
            value = 'https://www.youtube.com/watch?v=' + video
        if value not in urls:
            urls.append(value)
    return urls


def song_title(info):
    title = info.get('track') or info.get('title') or 'Audio'
    title = re.sub(r'\([^)]*\)|\[[^]]*\]', '', title)
    title = re.sub(r'אייל גולן|Eyal Golan|הקליפ הרשמי|קליפ רשמי', '', title, flags=re.I)
    artist = info.get('artist')
    if artist and title.casefold().startswith(artist.casefold() + ' - '):
        title = title[len(artist) + 3:]
    title = re.sub(r'\s+', ' ', title).strip(' -–—.')
    title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', title)[:100].strip(' .') or 'Audio'
    if re.fullmatch(r'CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]', title, flags=re.I):
        title = '_' + title
    return title


def download_one(url, folder, report, stopped):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    library_path = BASE / 'song-library.json'
    if library_path.exists():
        try:
            library = json.loads(library_path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            library = []
        for row in library:
            if row.get('url') == url:
                saved = folder / Path(row.get('file', '')).name
                if saved.is_file() and saved.suffix.lower() == '.mp3':
                    report(f'Already saved: {saved.name}')
                    return saved
    key = hashlib.sha256(url.encode()).hexdigest()[:12]
    # Match square brackets literally.
    existing = [p for p in folder.glob('*.mp3') if p.name.endswith(f'[{key}].mp3')]
    if existing:
        report(f'Already saved: {existing[0].name}')
        return existing[0]

    class Logger:
        def debug(self, message):
            pass
        def warning(self, message):
            report('Note: ' + message)
        def error(self, message):
            report(message)

    def progress(data):
        if stopped.is_set():
            raise RuntimeError('Stopped')

    with tempfile.TemporaryDirectory(prefix='music-usb-') as temp:
        opts = {
            'format': 'bestaudio/best', 'noplaylist': True,
            'outtmpl': str(Path(temp) / 'source.%(ext)s'),
            'quiet': True, 'logger': Logger(), 'progress_hooks': [progress],
            'socket_timeout': 20, 'retries': 1, 'fragment_retries': 1,
            'windowsfilenames': True,
        }
        with yt_dlp.YoutubeDL(opts) as downloader:
            info = downloader.extract_info(url, download=False)
            if not info or info.get('_type') in ('playlist', 'multi_video'):
                raise ValueError('Please use a single video link, not a playlist-only link.')
            title = song_title(info)
            target = folder / f'{title}.mp3'
            if target.exists():
                report(f'Skipped: {target.name} already exists; existing file kept.')
                return target
            if stopped.is_set():
                raise RuntimeError('Stopped')
            downloader.process_info(info)
            source = Path(downloader.prepare_filename(info))
        if stopped.is_set():
            raise RuntimeError('Stopped')
        # FFmpeg writes a temporary file on the destination volume before publication.
        fd, partial = tempfile.mkstemp(prefix='.converting-', suffix='.mp3', dir=folder)
        os.close(fd)
        try:
            report('Converting: ' + title)
            result = subprocess.run([
                imageio_ffmpeg.get_ffmpeg_exe(), '-nostdin', '-hide_banner',
                '-loglevel', 'error', '-y', '-i', str(source), '-vn',
                '-codec:a', 'libmp3lame', '-b:a', '192k', '-ar', '44100',
                '-ac', '2', '-id3v2_version', '3', '-metadata', f'title={title}',
                partial,
            ], capture_output=True, timeout=600,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            if result.returncode:
                raise RuntimeError(result.stderr.decode('utf-8', errors='replace')[-1200:])
            if stopped.is_set():
                raise RuntimeError('Stopped')
            if target.exists():
                raise FileExistsError(f'File already exists: {target.name}')
            Path(partial).rename(target)
        finally:
            Path(partial).unlink(missing_ok=True)
    report('Saved: ' + target.name)
    return target


def file_hash(path):
    with open(path, 'rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def copy_tracks(tracks, destination, report, stopped):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for source in tracks:
        if stopped.is_set():
            return
        target = destination / source.name
        if target.exists():
            if file_hash(source) == file_hash(target):
                report('Already on USB: ' + source.name)
                continue
            raise FileExistsError('A different file already uses this name: ' + target.name)
        if shutil.disk_usage(destination).free < source.stat().st_size + 1024 * 1024:
            raise OSError('Not enough free space on the USB drive.')
        fd, temp = tempfile.mkstemp(prefix='.copying-', dir=destination)
        os.close(fd)
        try:
            shutil.copyfile(source, temp)
            if file_hash(source) != file_hash(temp):
                raise OSError('Copy verification failed: ' + source.name)
            Path(temp).rename(target)
        finally:
            Path(temp).unlink(missing_ok=True)
        report('Copied and verified: ' + source.name)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Music to USB')
        self.geometry('850x690')
        self.minsize(700, 610)
        self.events = queue.Queue()
        self.stopped = threading.Event()
        self.busy = False
        self.folder = tk.StringVar(value=str(BASE / 'Songs'))
        self.status = tk.StringVar(value='Ready — paste links or select a song')
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('TButton', padding=8)
        style.configure('TLabel', font=('Segoe UI', 10))
        body = ttk.Frame(self, padding=22)
        body.pack(fill='both', expand=True)
        ttk.Label(body, text='Music to USB', font=('Segoe UI', 23, 'bold')).pack(anchor='w')
        ttk.Label(body, text='אייל גולן  •  Eyal Golan', font=('Segoe UI', 14)).pack(anchor='w', pady=(3, 12))
        self.selections = []
        for title, url in STARTERS:
            checked = tk.BooleanVar(value=False)
            ttk.Checkbutton(body, text=title, variable=checked).pack(anchor='w', pady=3)
            self.selections.append((checked, url))
        ttk.Label(body, text='Add video or direct audio links (one per line):').pack(anchor='w', pady=(14, 4))
        self.links = tk.Text(body, height=4, font=('Segoe UI', 10), wrap='word')
        self.links.pack(fill='x')
        ttk.Label(body, text='Video links download one track each, even when they include a mix.').pack(anchor='w', pady=4)
        row = ttk.Frame(body)
        row.pack(fill='x', pady=8)
        ttk.Entry(row, textvariable=self.folder).pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Save folder…', command=self.choose_folder).pack(side='left', padx=(8, 0))
        actions = ttk.Frame(body)
        actions.pack(fill='x', pady=8)
        self.download_button = ttk.Button(actions, text='Download MP3s', command=self.start_download)
        self.download_button.pack(side='left')
        self.copy_button = ttk.Button(actions, text='Copy saved MP3s to USB…', command=self.start_copy)
        self.copy_button.pack(side='left', padx=8)
        ttk.Button(actions, text='Stop', command=self.stop).pack(side='left')
        ttk.Button(actions, text='Open folder', command=self.open_folder).pack(side='right')
        ttk.Label(body, textvariable=self.status, wraplength=760).pack(anchor='w', pady=(8, 4))
        self.log = tk.Text(body, height=10, font=('Segoe UI', 9), wrap='word', state='disabled')
        self.log.pack(fill='both', expand=True)
        ttk.Label(body, text='MP3 • 192 kbps • 44.1 kHz stereo. Download only audio you are entitled to save.',
                  wraplength=760).pack(anchor='w', pady=(10, 0))
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.after(100, self.poll)

    def report(self, text):
        self.events.put(('log', text))

    def poll(self):
        try:
            while True:
                kind, text = self.events.get_nowait()
                if kind == 'done':
                    self.busy = False
                    self.download_button.configure(state='normal')
                    self.copy_button.configure(state='normal')
                    self.status.set(text)
                else:
                    self.log.configure(state='normal')
                    self.log.insert('end', text + '\n')
                    self.log.see('end')
                    self.log.configure(state='disabled')
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def launch(self, work):
        self.busy = True
        self.stopped.clear()
        self.download_button.configure(state='disabled')
        self.copy_button.configure(state='disabled')
        self.status.set('Working…')
        def worker():
            try:
                result = work()
            except Exception as error:
                self.report(str(error))
                result = 'Stopped' if self.stopped.is_set() else 'Could not finish — see details above.'
            self.events.put(('done', result))
        threading.Thread(target=worker, daemon=True).start()

    def choose_folder(self):
        chosen = filedialog.askdirectory(initialdir=self.folder.get())
        if chosen:
            self.folder.set(chosen)

    def open_folder(self):
        folder = Path(self.folder.get())
        folder.mkdir(parents=True, exist_ok=True)
        os.startfile(folder)

    def start_download(self):
        urls = [url for checked, url in self.selections if checked.get()]
        try:
            urls += parse_links(self.links.get('1.0', 'end'))
        except ValueError as error:
            messagebox.showerror('Check this link', str(error))
            return
        urls = list(dict.fromkeys(urls))
        if not urls or any(not valid_url(url) for url in urls):
            messagebox.showerror('Links', 'Select a song or enter valid http/https links.')
            return
        folder = self.folder.get()
        def work():
            completed = failed = 0
            for index, url in enumerate(urls, 1):
                if self.stopped.is_set():
                    break
                self.report(f'[{index}/{len(urls)}] {url}')
                try:
                    download_one(url, folder, self.report, self.stopped)
                    completed += 1
                except Exception as error:
                    if self.stopped.is_set():
                        break
                    failed += 1
                    self.report('Could not download: ' + str(error))
            return f'{"Stopped. " if self.stopped.is_set() else ""}{completed} saved / already present; {failed} failed.'
        self.launch(work)

    def start_copy(self):
        tracks = sorted(Path(self.folder.get()).glob('*.mp3'))
        if not tracks:
            messagebox.showinfo('No songs yet', 'Download some songs first.')
            return
        drives = removable_drives()
        chosen = filedialog.askdirectory(title='Choose your USB drive or a folder on it',
                                         initialdir=drives[0] if drives else None)
        if not chosen:
            return
        destination = Path(chosen) / 'MusicToUSB'
        def work():
            copy_tracks(tracks, destination, self.report, self.stopped)
            return 'Stopped' if self.stopped.is_set() else f'{len(tracks)} MP3s verified in {destination}. Safely eject before unplugging.'
        self.launch(work)

    def stop(self):
        self.stopped.set()
        if self.busy:
            self.status.set('Stopping after the current network or conversion operation…')

    def close(self):
        if self.busy:
            self.stop()
            messagebox.showinfo('Stopping', 'Please wait for the current operation to stop, then close the app.')
        else:
            self.destroy()


if __name__ == '__main__':
    if '--download-starters' in sys.argv:
        failures = 0
        for title, url in STARTERS:
            try:
                download_one(url, BASE / 'Songs', print, threading.Event())
            except Exception as error:
                failures += 1
                print(f'Failed: {title}: {error}')
        sys.exit(1 if failures else 0)
    elif '--smoke-test' in sys.argv:
        app = App()
        app.update()
        app.destroy()
        print('UI initialized successfully')
    else:
        app = App()
        if '--links-file' in sys.argv:
            index = sys.argv.index('--links-file')
            app.links.insert('1.0', Path(sys.argv[index + 1]).read_text(encoding='utf-8-sig'))
            for checked, url in app.selections:
                checked.set(False)
        app.mainloop()
