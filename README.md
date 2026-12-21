# MusicToUSB

[![Latest release](https://img.shields.io/github/v/release/Henderz97/MusicToUSB?label=Latest%20release)](https://github.com/Henderz97/MusicToUSB/releases/latest)

A Windows desktop app for saving audio locally and copying it to a USB drive. English and Hebrew interfaces, light and dark themes, and no preset songs.

**[Download MusicToUSB.exe for Windows x64](https://github.com/Henderz97/MusicToUSB/releases/latest/download/MusicToUSB.exe)** · [Release notes](https://github.com/Henderz97/MusicToUSB/releases/latest)

The portable executable includes Python and FFmpeg. Versions 2.0.0 and 2.0.2 are unsigned. Check the release notes and verify the SHA-256 checksum before opening it.

## First launch

Starting with the development build 2.0.3, read the [Terms of use](TERMS.md) and [Disclaimer](DISCLAIMER.md) in English or Hebrew. Choose **I agree** to continue or **Exit** to close. Use **Terms** to read both documents again. Acceptance is saved locally as a digest of the documents. A change to either document or removal of the settings file prompts a new choice.

## Save music

1. Paste one HTTP or HTTPS link per line. Use only content you have permission to download.
2. Enable **Download full playlists** only if you want every available entry. Some playlists can be very large. A video link with a list normally downloads just that video when the option is off.
3. Select MP3 (128–320 kbps), M4A (AAC, 128–256 kbps) or WAV (16-bit PCM). All outputs use stereo at 44.1 kHz. Higher bitrates cannot restore missing source detail.
4. Select **Save folder…** and click **Download**. The default is `%USERPROFILE%\Music\MusicToUSB`. A USB drive is optional.
5. Use **Open folder** to find the files. Their names include a short source identifier and quality so tracks with the same title can coexist.

The app remembers the folder, format, quality, language and theme in `%LOCALAPPDATA%\MusicToUSB\settings.json`. To reuse a v1 library, select its Songs folder. Old files without a source identifier may download again.

## Copy to USB

**Copy audio to USB…** copies all MP3, M4A and WAV files directly inside the save folder to a MusicToUSB subfolder at the destination. Identical files are verified with SHA-256. Different files with matching names are skipped and reported. Wait for completion, then safely eject the drive.

## הוראות בעברית

מגרסת הפיתוח 2.0.3, בהפעלה הראשונה יוצגו [תנאי השימוש](TERMS.md) ו[הבהרת האחריות](DISCLAIMER.md). בחרו **אני מסכים** כדי להמשיך או **יציאה** כדי לסגור את התוכנה. האישור נשמר במחשב בלבד. אפשר לעיין במסמכים שוב דרך **תנאי שימוש**.

בחרו **עברית** בראש החלון והדביקו קישור אחד בכל שורה. להורדת רשימה שלמה סמנו **הורדת פלייליסטים מלאים**.
בחרו פורמט ואיכות, לחצו על **תיקיית שמירה…** ובחרו תיקייה במחשב. לחצו על **הורדה**. התוכנה תזכור את הבחירה גם בהפעלה הבאה.

להעתקת כל קובצי השמע מהתיקייה לכונן חיצוני לחצו על **העתקה לכונן חיצוני** ובחרו יעד. קבצים שונים באותו שם לא יידרסו. יש להוריד רק תוכן שמותר לכם לשמור.

## Limitations

Availability depends on the source site and yt-dlp. Some YouTube links need an external JavaScript runtime such as [Deno](https://deno.com/) on PATH. The executable includes yt-dlp-ejs but no runtime. Progress and speed depend on information reported by the server. Stop can wait for an active request, copy or conversion to finish.

## Run and build from source

Use Windows x64 and Python 3.12 with Tkinter. In PowerShell, from the project directory:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python MusicToUSB.py
python -m unittest -v
python -m pip install pyinstaller==6.22.3
.\build.ps1
(Start-Process .\dist\MusicToUSB.exe -ArgumentList '--smoke-test' -Wait -PassThru).ExitCode
```

A smoke test exit code of zero means both UI modes initialized and the local tests passed. Tests generate audio and use a loopback HTTP server, temporary folders and simulated playlist entries.

## Code signing policy

[Code signing policy and privacy](SIGNING.md) · [Windows builds](https://github.com/Henderz97/MusicToUSB/actions/workflows/windows.yml)

Code signing is currently inactive. The available builds are unsigned.

## License

MusicToUSB source code is available under the [MIT License](LICENSE). See [third-party notices](THIRD_PARTY.md) for components distributed with the executable.
