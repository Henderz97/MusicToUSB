$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    # Preserve any certificate rejection list required by the build interpreter.
    $extras = @()
    $sslData = python -c "import pathlib, ssl; print(pathlib.Path(ssl.__file__).with_name('codex-rejected-cas.pem'))"
    if (Test-Path -LiteralPath $sslData) {
        $extras = @('--add-data', "${sslData}:.")
    }
    $version = python -c "from MusicToUSB import VERSION; print(VERSION)"
    if ($version -notmatch '^\d+\.\d+\.\d+$') { throw "Invalid version" }
    $parts = $version.Replace('.', ',') + ',0'
    New-Item -ItemType Directory -Force build | Out-Null
    @"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($parts), prodvers=($parts), mask=0x3f,
                    flags=0, OS=0x40004, fileType=1, subtype=0, date=(0,0)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('ProductName', 'MusicToUSB'),
    StringStruct('FileDescription', 'MusicToUSB'),
    StringStruct('ProductVersion', '$version'),
    StringStruct('FileVersion', '$version'),
    StringStruct('OriginalFilename', 'MusicToUSB.exe')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"@ | Set-Content -Encoding utf8 build/version.txt
    python -m PyInstaller @extras --version-file build/version.txt --noconfirm --onefile --windowed --name MusicToUSB `
        --collect-all certifi --collect-all imageio_ffmpeg --collect-all yt_dlp --copy-metadata imageio-ffmpeg `
        --collect-all yt_dlp_ejs --copy-metadata yt-dlp-ejs --copy-metadata yt-dlp --add-data "LICENSE:." `
        --add-data "TERMS.md:." --add-data "DISCLAIMER.md:." MusicToUSB.py
    if ($LASTEXITCODE) { throw "Packaging failed" }
} finally {
    Pop-Location
}
