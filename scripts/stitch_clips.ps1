param(
    [Parameter(Mandatory = $true)]
    [string[]]$InputVideos,

    [Parameter(Mandatory = $true)]
    [string]$OutputVideo,

    [int]$Width = 864,
    [int]$Height = 480,
    [int]$Fps = 24
)

$repoRoot = Split-Path -Parent $PSScriptRoot
$localFfmpeg = Join-Path $repoRoot "Amuse\ffmpeg.exe"
$ffmpeg = if ($env:FFMPEG_BIN) { $env:FFMPEG_BIN } elseif (Test-Path $localFfmpeg) { $localFfmpeg } else { "ffmpeg" }
if ($InputVideos.Count -lt 2) {
    Write-Error "Provide at least two input videos to stitch."
    exit 1
}

$argsList = @("-y")
foreach ($v in $InputVideos) {
    if (-not (Test-Path $v)) {
        Write-Error "Video not found: $v"
        exit 1
    }
    $argsList += @("-i", $v)
}

$filters = @()
$concatInputs = ""
for ($i = 0; $i -lt $InputVideos.Count; $i++) {
    $filters += "[${i}:v]scale=${Width}:${Height}:force_original_aspect_ratio=decrease,pad=${Width}:${Height}:(ow-iw)/2:(oh-ih)/2,fps=${Fps},setsar=1[v$i]"
    $filters += "[${i}:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[a$i]"
    $concatInputs += "[v$i][a$i]"
}
$filters += "${concatInputs}concat=n=$($InputVideos.Count):v=1:a=1[vout][aout]"
$filterComplex = $filters -join ";"

$outDir = [System.IO.Path]::GetDirectoryName($OutputVideo)
if ($outDir -and -not (Test-Path $outDir)) {
    New-Item -ItemType Directory -Force -Path $outDir | Out-Null
}

$argsList += @(
    "-filter_complex", $filterComplex,
    "-map", "[vout]",
    "-map", "[aout]",
    "-map_metadata", "-1",  # otherwise the output inherits clip 1's ComfyUI workflow
    "-c:v", "libopenh264", "-b:v", "8M", "-pix_fmt", "yuv420p",
    "-c:a", "aac", "-b:a", "192k",
    $OutputVideo
)

& $ffmpeg @argsList
if ($LASTEXITCODE -eq 0) {
    Write-Host "Stitched $($InputVideos.Count) clips -> $OutputVideo"
} else {
    Write-Error "ffmpeg stitch failed with exit code $LASTEXITCODE"
    exit $LASTEXITCODE
}
