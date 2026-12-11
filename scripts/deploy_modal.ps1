param(
    [switch]$DownloadWeights
)

$ErrorActionPreference = "Stop"

Remove-Item Env:MODAL_TOKEN_ID, Env:MODAL_TOKEN_SECRET -ErrorAction SilentlyContinue

if (Test-Path ".env") {
    Get-Content ".env" | ForEach-Object {
        $line = $_.Trim()
        if ($line -and $line.Contains("=")) {
            $parts = $line.Split("=", 2)
            $key = $parts[0].Trim()
            $val = $parts[1].Trim()
            if ($key -in @("MODAL_TOKEN_ID", "MODAL_TOKEN_SECRET") -and $val) {
                Set-Item -Path "Env:$key" -Value $val
            }
        }
    }
}

$pythonExe = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

if ($DownloadWeights) {
    & $pythonExe -m modal run modal_app.py::download_base_weights
}

& $pythonExe -m modal deploy modal_app.py
