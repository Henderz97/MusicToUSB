"""Audio queue and verified, non-overwriting file operations."""
import hashlib
import html
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from urllib.parse import urlsplit, parse_qs

import imageio_ffmpeg
import yt_dlp

# Each tuple starts with the FFmpeg encoder, followed by the quality choices shown in the UI.
FORMATS = {"MP3": ("libmp3lame", "128", "192", "256", "320"),
           "M4A": ("aac", "128", "192", "256"), "WAV": ("pcm_s16le", "PCM")}


def links(text):
    items = html.unescape(re.sub(r"\[[^\]]*\]\((https?://[^)]+)\)", r"\1", text))
    result = []
    for url in items.split():
        url = url.strip("<>")
        if re.match(r"^(?:(?:www|music|m)\.)?(youtube\.com|youtu\.be)/", url, re.I):
            url = "https://" + url
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError(url[:100])
        if url not in result:
            result.append(url)
    if not result:
        raise ValueError()
    return result


def identity(url):
    p = urlsplit(url)
    if p.hostname in ("youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com"):
        return parse_qs(p.query).get("v", [url])[0]
    if p.hostname == "youtu.be":
        return p.path.strip("/") or url
    return url


def expand(url, playlists, stop):
    if not playlists:
        yield url
        return
    opts = dict(extract_flat="in_playlist", lazy_playlist=True, quiet=True,
                ignoreerrors=True, socket_timeout=20, noplaylist=False)
    with yt_dlp.YoutubeDL(opts) as ydl:
        data = ydl.extract_info(url, download=False)
        if not data or "entries" not in data:
            yield url
            return
        for entry in data["entries"]:
            if stop.is_set():
                break
            item = entry and (entry.get("webpage_url") or entry.get("url"))
            yield item if item and item.startswith(("https://", "http://")) else None


def title(info):
    name = info.get("track") or info.get("title") or "Audio"
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    name = " ".join(name.split())[:100].strip(" .") or "Audio"
    if re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", name.split(".")[0], re.I):
        name = "_" + name
    return name


def download(url, folder, fmt, rate, stop, progress):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(identity(url).encode()).hexdigest()[:12]
    suffix = f" [{key}-{rate}].{fmt.lower()}"
    for path in folder.glob("*." + fmt.lower()):
        if path.is_file() and path.name.endswith(suffix) and path.stat().st_size:
            return path, False

    last = 0.0

    def hook(data):
        nonlocal last
        if stop.is_set():
            raise InterruptedError()
        now = time.monotonic()
        if now - last < .15 and data.get("status") != "finished":
            return
        last = now
        size = data.get("total_bytes") or data.get("total_bytes_estimate")
        done = data.get("downloaded_bytes", 0)
        progress(min(100, done * 100 / size) if size else None, data.get("speed") or 0)

    with tempfile.TemporaryDirectory() as tmp:
        options = dict(format="bestaudio/best", noplaylist=True, quiet=True,
                       outtmpl=str(Path(tmp) / "source.%(ext)s"), progress_hooks=[hook],
                       socket_timeout=20, retries=1, fragment_retries=1, windowsfilenames=True,
                       extract_flat="in_playlist", lazy_playlist=True, noprogress=True)
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(url, download=False)
            if not info or "entries" in info:
                raise ValueError("Playlist mode required / יש להפעיל מצב פלייליסט")
            name = title(info)
            target = folder / (name + suffix)
            if stop.is_set():
                raise InterruptedError()
            ydl.process_info(info)
            source = ydl.prepare_filename(info)
        if stop.is_set():
            raise InterruptedError()
        progress(-1, 0)
        args = [imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-loglevel", "error",
                "-protocol_whitelist", "file,pipe", "-i", source, "-vn", "-map_metadata",
                "-1", "-metadata", "title=" + name, "-ac", "2", "-ar", "44100",
                "-c:a", FORMATS[fmt][0]]
        if fmt != "WAV":
            args += ["-b:a", rate + "k"]
        with tempfile.TemporaryDirectory(dir=folder, prefix=".encoding-") as staging:
            output = Path(staging) / ("audio." + fmt.lower())
            result = subprocess.run(args + [str(output)], capture_output=True, timeout=600,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if result.returncode or not output.stat().st_size:
                raise ValueError(result.stderr.decode(errors="replace")[-400:] or "FFmpeg")
            if stop.is_set():
                raise InterruptedError()
            if target.exists():
                raise FileExistsError(target.name)
            output.rename(target)
    return target, True


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def copy_all(files, folder, stop, report):
    folder.mkdir(parents=True, exist_ok=True)
    failed = 0
    verified = 0
    for i, src in enumerate(files, 1):
        if stop.is_set():
            break
        dest = folder / src.name
        try:
            if dest.exists():
                if digest(src) != digest(dest):
                    failed += 1
                    report(i, "conflict", src.name)
                    continue
            else:
                with tempfile.TemporaryDirectory(dir=folder, prefix=".copy-") as staging:
                    temp = Path(staging) / "track"
                    shutil.copyfile(src, temp)
                    if digest(src) != digest(temp):
                        raise OSError("SHA-256 mismatch")
                    if stop.is_set():
                        break
                    if dest.exists():
                        raise FileExistsError(dest.name)
                    temp.rename(dest)
            verified += 1
            report(i, "verified", src.name)
        except OSError as exc:
            failed += 1
            report(i, "error", f"{src.name} · {exc}")
    return verified, failed
