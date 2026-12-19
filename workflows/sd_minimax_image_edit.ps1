param(
    [Parameter(Mandatory = $true)]
    [string]$Prompt,

    [string[]]$RefImages = @(),

    [Parameter(Mandatory = $true)]
    [string]$OutputImage,

    [int]$Width = 2368,
    [int]$Height = 1792,
    [int]$Steps = 6,
    [int]$Seed = -1
)

$repoRoot = Split-Path -Parent $PSScriptRoot
$sdCli  = if ($env:SD_CLI_BIN) { $env:SD_CLI_BIN } else { Join-Path $repoRoot "Amuse\RuntimeStableDiffusionCpp\rocm\sd-cli.exe" }
$models = if ($env:VIDEOGEN_MODELS_DIR) { $env:VIDEOGEN_MODELS_DIR } else { Join-Path $repoRoot "Amuse\Models" }

$outDir = [System.IO.Path]::GetDirectoryName($OutputImage)
if ($outDir -and -not (Test-Path $outDir)) {
    New-Item -ItemType Directory -Force -Path $outDir | Out-Null
}

$argsList = @(
    "--diffusion-model", "$models\diffusion_models\minimax_h3_image_pruned_int8_convrot.safetensors",
    "--llm", "$models\text_encoders\qwen3vl_32b_minimax_h3-Q4_K_M.gguf",
    "--vae", "$models\vae\minimax_h3_image_vae_fp16.safetensors",
    "-p", $Prompt,
    "-W", $Width,
    "-H", $Height,
    "--steps", $Steps,
    "--cfg-scale", "1.0",
    "--sampling-method", "euler",
    "--scheduler", "discrete",
    "--flow-shift", "1.0",
    "--rng", "cpu",
    "--seed", $Seed,
    "-o", $OutputImage
)

foreach ($r in $RefImages) {
    if (-not (Test-Path $r)) {
        Write-Error "Reference image not found: $r"
        exit 1
    }
    $argsList += @("-r", $r)
}

Write-Host "Running Amuse ROCm sd-cli.exe (MiniMax H3 Image, ${Width}x${Height}, ${Steps} steps)..."
& $sdCli @argsList
exit $LASTEXITCODE
