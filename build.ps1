$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    # Preserve any certificate rejection list required by the build interpreter.
    $extras = @()
    $sslData = python -c "import pathlib, ssl; print(pathlib.Path(ssl.__file__).with_name('codex-rejected-cas.pem'))"
    if (Test-Path -LiteralPath $sslData) {
        $extras = @('--add-data', "${sslData}:.")
    }
    python -m PyInstaller @extras --noconfirm --onefile --windowed --name MusicToUSB `
        --collect-all certifi --collect-all imageio_ffmpeg --collect-all yt_dlp --copy-metadata imageio-ffmpeg `
        --collect-all yt_dlp_ejs --copy-metadata yt-dlp-ejs --copy-metadata yt-dlp --add-data "LICENSE:." MusicToUSB.py
    if ($LASTEXITCODE) { throw "Packaging failed" }
} finally {
    Pop-Location
}
