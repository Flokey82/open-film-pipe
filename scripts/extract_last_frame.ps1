param(
    [Parameter(Mandatory = $true)]
    [string]$InputVideo,

    [string]$OutputImage = ""
)

$repoRoot = Split-Path -Parent $PSScriptRoot
$localFfmpeg = Join-Path $repoRoot "Amuse\ffmpeg.exe"
$ffmpeg = if ($env:FFMPEG_BIN) { $env:FFMPEG_BIN } elseif (Test-Path $localFfmpeg) { $localFfmpeg } else { "ffmpeg" }
if (-not (Test-Path $InputVideo)) {
    Write-Error "Input video not found: $InputVideo"
    exit 1
}

if ([string]::IsNullOrWhiteSpace($OutputImage)) {
    $base = [System.IO.Path]::GetFileNameWithoutExtension($InputVideo)
    $dir  = [System.IO.Path]::GetDirectoryName((Resolve-Path $InputVideo))
    $OutputImage = Join-Path $dir "${base}_last_frame.png"
}

& $ffmpeg -y -sseof -0.1 -i $InputVideo -update 1 -q:v 1 $OutputImage
if ($LASTEXITCODE -eq 0 -and (Test-Path $OutputImage)) {
    Write-Host "Extracted last frame -> $OutputImage"
} else {
    Write-Error "Failed to extract last frame."
    exit 1
}
