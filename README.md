# MusicToUSB

Windows desktop app for saving audio as MP3 and copying it to a USB drive. Use only audio you have permission to download.

## Run from PowerShell

Install Python 3.12 with Tkinter, then run these commands in the project folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe MusicToUSB.py
```

## Save and copy music

1. Paste individual video or audio links, or select one of the three optional example songs.
2. Select **Download MP3s**. The default destination is the Songs folder beside the script.
3. Select **Copy saved MP3s to USB** and choose the drive. This copies **all MP3 files in the save folder** into MusicToUSB on the drive.
4. Wait for verification before safely ejecting the drive.

The app checks copies with SHA-256. Downloads depend on source availability. Playlist-only links are unsupported.

## Offline test

Run `.\.venv\Scripts\python.exe test_naming.py` to test title cleanup, MP3 conversion and duplicate handling using synthetic audio.
