<#
.SYNOPSIS
Installs the Windows x64 Vulkan runtimes and weights for AIProcess in GIMP.
.EXAMPLE
.\install-upscalers.ps1
.EXAMPLE
.\install-upscalers.ps1 -Upscaler Steppe -SteppeModels wan
.EXAMPLE
.\install-upscalers.ps1 -Upscaler Kandinsky
.EXAMPLE
.\install-upscalers.ps1 -BEN3
.EXAMPLE
.\install-upscalers.ps1 -BiRefNet lite
.EXAMPLE
.\install-upscalers.ps1 -BiRefNet all
.EXAMPLE
.\install-upscalers.ps1 -ViTMatte
.EXAMPLE
.\install-upscalers.ps1 -XRestormer
.EXAMPLE
.\install-upscalers.ps1 -XRestormer -XRestormerWeights C:\models\xrestormer
#>
param(
    [ValidateSet('Steppe', 'Kandinsky')][string[]]$Upscaler = @('Steppe', 'Kandinsky'),
    [ValidateSet('wan', 'flux2')][string[]]$SteppeModels = @('wan', 'flux2'),
    [switch]$BEN3,
    [ValidateSet('lite', 'general', 'matting', 'dynamic', 'hr', 'hr-matting', 'lite-2k', 'all')]
    [string[]]$BiRefNet = @(),
    [switch]$ViTMatte,
    [switch]$XRestormer,
    [string]$XRestormerWeights,
    [switch]$NAFNet,
    [string]$NAFNetWeights,
    [switch]$DAClip,
    [string]$DAClipWeights,
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
if (($BEN3 -or $BiRefNet -or $ViTMatte -or $XRestormer -or $XRestormerWeights -or $NAFNet -or $NAFNetWeights -or $DAClip -or $DAClipWeights) -and -not $PSBoundParameters.ContainsKey('Upscaler')) {
    $Upscaler = @()
}
$hf = 'https://huggingface.co'
$wan = "$hf/TensorForger/Steppe-Wan2.1/resolve/8dab912655c383d835647f488aaba4bec45aefe1"
$flux = "$hf/TensorForger/Steppe-Flux.2/resolve/ed6867c62927f79fc6d1d5b3ab0aad33d1e2aa71"
$wanVae = "$hf/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/d6258323e18f14c60d37899da97ca555f3118259"
$fluxVae = "$hf/Comfy-Org/flux2-dev/resolve/9630c1b4b6e690497ae0c19bb6b1b35d4ebedcb7"
$kandinsky = "$hf/kandinskylab/Kandinsky-ImageSR-2.0/resolve/124c46dec91d01085e2f13cb791bb8ca04ff5722"
$kandinskyGguf = "$hf/kandinskylab/Kandinsky-ImageSR-2.0-GGUF/resolve/a7404c7cee2ea0d3dc216dd181102543dc906f5c"

function Save-Download([string]$Url, [string]$Path, [long]$Size) {
    if ((Test-Path -LiteralPath $Path -PathType Leaf) -and (Get-Item -LiteralPath $Path).Length -eq $Size) {
        Write-Host "Already present: $Path"
        return
    }
    New-Item -ItemType Directory -Force -Path (Split-Path $Path) | Out-Null
    $partial = "$Path.part"
    $downloaded = if (Test-Path -LiteralPath $partial) { (Get-Item -LiteralPath $partial).Length } else { 0 }
    if ($downloaded -gt $Size) {
        Remove-Item -LiteralPath $partial
        $downloaded = 0
    }
    if ($downloaded -lt $Size) {
        Write-Host "Downloading $(Split-Path $Path -Leaf)"
        & curl.exe --fail --location --retry 3 --progress-bar --continue-at - --output $partial $Url
        if ($LASTEXITCODE -ne 0) {
            throw "Download failed for $Url. Run the installer again to resume."
        }
    }
    if ((Get-Item -LiteralPath $partial).Length -ne $Size) {
        throw "Unexpected size for $partial. Remove that partial file and retry."
    }
    Move-Item -LiteralPath $partial -Destination $Path -Force
}

function Install-Runtime([string]$Directory, [string]$Repository, [string]$Tag,
                         [string]$ArchiveName, [long]$Size, [string]$Hash, [string[]]$ExtraFiles = @()) {
    $version = Join-Path $Directory 'runtime-version.txt'
    $runtimeFiles = @('sd-cli.exe', 'msvcp140.dll', 'msvcp140_codecvt_ids.dll',
                      'vcruntime140.dll', 'vcruntime140_1.dll', 'vcomp140.dll')
    $requiredFiles = $runtimeFiles + $ExtraFiles
    $missing = $requiredFiles | Where-Object { -not (Test-Path -LiteralPath (Join-Path $Directory $_) -PathType Leaf) }
    if (-not $Force -and -not $missing -and (Test-Path -LiteralPath $version) -and
        (Get-Content -LiteralPath $version -Raw).Trim() -eq $Tag) {
        Write-Host "Already installed: $Tag"
        return
    }

    $url = "https://github.com/Nitch2024/$Repository/releases/download/$Tag/$ArchiveName.zip"
    $archive = Join-Path $downloads "$ArchiveName.zip"
    Save-Download $url $archive $Size
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $Hash) {
        Remove-Item -LiteralPath $archive
        throw "Checksum mismatch for $ArchiveName.zip. Run the installer again to retry."
    }

    # Extract beside the archive so a failed extraction can be retried safely.
    $staging = Join-Path $downloads $ArchiveName
    if ((Split-Path -Parent ([IO.Path]::GetFullPath($staging))) -ne $downloads) {
        throw "Unexpected runtime staging path: $staging"
    }
    try {
        Expand-Archive -LiteralPath $archive -DestinationPath $staging -Force
        $source = Join-Path $staging $ArchiveName
        if (-not (Test-Path -LiteralPath $source -PathType Container)) {
            $source = $staging
        }
        foreach ($file in $requiredFiles) {
            if (-not (Test-Path -LiteralPath (Join-Path $source $file) -PathType Leaf)) {
                throw "Missing $file in $ArchiveName.zip."
            }
        }
        New-Item -ItemType Directory -Force -Path $Directory | Out-Null
        if (Test-Path -LiteralPath $version) { Remove-Item -LiteralPath $version }
        foreach ($file in ($requiredFiles + @('LICENSE.txt', 'THIRD_PARTY_NOTICES.txt'))) {
            Copy-Item -LiteralPath (Join-Path $source $file) -Destination $Directory -Force
        }
        $vitMatteLicense = Join-Path $source 'LICENSE-ViTMatte.txt'
        if (Test-Path -LiteralPath $vitMatteLicense -PathType Leaf) {
            Copy-Item -LiteralPath $vitMatteLicense -Destination $Directory -Force
        }
        Set-Content -LiteralPath $version -Value $Tag -Encoding Ascii
        Remove-Item -LiteralPath $archive
    } finally {
        if (Test-Path -LiteralPath $staging) { Remove-Item -LiteralPath $staging -Recurse -Force }
    }
}

function Import-ConvertedWeights([string]$SourceDirectory, [string]$DestinationDirectory,
                                 [string]$Prefix, [string[]]$Checkpoints) {
    $copied = 0
    foreach ($checkpoint in $Checkpoints) {
        $name = "$Prefix-$checkpoint.safetensors"
        $source = Join-Path $SourceDirectory $name
        if (Test-Path -LiteralPath $source -PathType Leaf) {
            $destination = Join-Path $DestinationDirectory $name
            if ((Get-Item -LiteralPath $source).FullName -ne $destination) {
                Copy-Item -LiteralPath $source -Destination $destination -Force
            }
            $copied++
            Write-Host "Ready: $name"
        }
    }
    if ($copied -eq 0) { throw "No converted $Prefix weights found in $SourceDirectory." }
}

$downloads = Join-Path $PSScriptRoot '.upscaler-downloads'
New-Item -ItemType Directory -Force -Path $downloads | Out-Null
$lock = [IO.File]::Open((Join-Path $downloads 'install.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
try {
    if ($Upscaler -contains 'Steppe') {
        $root = Join-Path $PSScriptRoot 'Steppe'
        Install-Runtime $root 'stable-diffusion.cpp-steppe' 'v0.2.0-steppe' 'stable-diffusion.cpp-steppe-362ae4c-win-x64-vulkan' 30240258 '7c07b7f3e27d2af5b3e992bc9459eade740da899ac821aa8fbe8cf6420ca97d2'
        if ($SteppeModels -contains 'wan') {
            Save-Download "$wan/steppe_wan_2_1_200M_1step.safetensors" (Join-Path $root 'models/steppe/steppe_wan_2_1_200M_1step.safetensors') 444828864
            Save-Download "$wan/steppe_wan_2_1_20M_1step.safetensors" (Join-Path $root 'models/steppe/steppe_wan_2_1_20M_1step.safetensors') 39064216
            Save-Download "$wanVae/split_files/vae/wan_2.1_vae.safetensors" (Join-Path $root 'models/vae/wan_2.1_vae.safetensors') 253815318
        }
        if ($SteppeModels -contains 'flux2') {
            Save-Download "$flux/steppe_flux_2_200M_1step.safetensors" (Join-Path $root 'models/steppe/steppe_flux_2_200M_1step.safetensors') 385123048
            Save-Download "$flux/steppe_flux_2_20M_1step.safetensors" (Join-Path $root 'models/steppe/steppe_flux_2_20M_1step.safetensors') 40369656
            Save-Download "$fluxVae/split_files/vae/flux2-vae.safetensors" (Join-Path $root 'models/vae/flux2-vae.safetensors') 336213556
        }
    }
    if ($Upscaler -contains 'Kandinsky') {
        $root = Join-Path $PSScriptRoot 'Kandinsky'
        Install-Runtime $root 'stable-diffusion.cpp-kandinsky-sr' 'v0.1.0-kandinsky-sr' 'stable-diffusion.cpp-kandinsky-sr-f2a99ea-win-x64-vulkan' 30212606 '8414503f1abf0ee3460bcb740857ad038669f1014daa93b29ec492cedf8b2d51'
        $models = Join-Path $root 'models/kandinsky_image_sr'
        Save-Download "$kandinskyGguf/Kandinsky-ImageSR-2.0-x1-Q8_0.gguf" (Join-Path $models 'transformer-Q8_0.gguf') 4243504000
        Save-Download "$kandinsky/vae/diffusion_pytorch_model.safetensors" (Join-Path $models 'vae.safetensors') 167666902
    }
    if ($BEN3 -or $BiRefNet -or $ViTMatte) {
        $root = Join-Path $PSScriptRoot 'BEN3'
        Install-Runtime $root 'stable-diffusion.cpp-ben3' 'v0.3.0-ben3' 'stable-diffusion.cpp-ben3-2b98361-win-x64-vulkan' 30670159 '66ddbbcf838693a5fd3acdc4b77f2c4ef8c16c4938541b3e65d96ebb1f98ff67'
    }
    if ($BEN3) {
        $model = "$hf/PramaLLC/BEN3/resolve/7b3e49e2b12e5ea3fc18ca52a410dc9fe3e9f538/ben3.pth"
        Save-Download $model (Join-Path $root 'models/matting/ben3.pth') 464534494
    }
    if ($BiRefNet) {
        $catalog = [ordered]@{
            'lite'       = @('BiRefNet_lite', 'aa62cd87eafb9cc43056d08ef3615a14628b831d', 177634392)
            'general'    = @('BiRefNet', 'e2bf8e4460fc8fa32bba5ea4d94b3233d367b0e4', 444473596)
            'matting'    = @('BiRefNet-matting', 'eccde0a8cbdce7ac5fecfeb06340fe7b949e85d9', 884878856)
            'dynamic'    = @('BiRefNet_dynamic', '280306042f57b7a33854319da62fd86aaa89ec4c', 444473596)
            'hr'         = @('BiRefNet_HR', 'a7a562f6fd16021180f2f4348f4de003a2d3d1e1', 444473596)
            'hr-matting' = @('BiRefNet_HR-matting', '5d6b6f8adcb5b417c871b1d84ceaae9871355b7f', 444473596)
            'lite-2k'    = @('BiRefNet_lite-2K', '3f789d2ba403e2ee59ce08ee9250d4c1c590b418', 177634392)
        }
        foreach ($key in $catalog.Keys) {
            if ($BiRefNet -contains $key -or $BiRefNet -contains 'all') {
                $name, $revision, $size = $catalog[$key]
                Save-Download "$hf/ZhengPeng7/$name/resolve/$revision/model.safetensors" (Join-Path $root "models/matting/$name.safetensors") $size
            }
        }
    }
    if ($ViTMatte) {
        $refiner = "$hf/hustvl/vitmatte-small-composition-1k/resolve/6a58ad7646403c1df626fbd746900aec7361ea1d/model.safetensors"
        Save-Download $refiner (Join-Path $root 'models/matting/ViTMatte-small-composition-1k.safetensors') 103294572
    }
    if ($XRestormer -or $XRestormerWeights -or $NAFNet -or $NAFNetWeights -or $DAClip -or $DAClipWeights) {
        $root = Join-Path $PSScriptRoot 'XRestormer'
        $models = Join-Path $root 'models'
        Install-Runtime $root 'stable-diffusion.cpp-ir' 'v0.4.0-ir' 'stable-diffusion.cpp-ir-ff00653-win-x64-vulkan' 30786654 '992cb33575a0ea27a311d8f212a76159637217ab14ef4bf188fa17babdd1a0d2' @('convert_xrestormer.py', 'convert_nafnet.py', 'convert_daclip.py', 'README.txt')
        New-Item -ItemType Directory -Force -Path $models | Out-Null
        if ($XRestormerWeights) {
            Import-ConvertedWeights $XRestormerWeights $models 'xrestormer' @('denoise', 'deblur', 'derain', 'dehaze', 'sr-x4')
        }
        if ($NAFNetWeights) {
            Import-ConvertedWeights $NAFNetWeights $models 'nafnet' @('sidd-width32', 'sidd-width64', 'gopro-width32', 'gopro-width64', 'reds-width64', 'derain-small', 'derain', 'derain-large')
        }
        if ($DAClipWeights) {
            $source = Get-Item -LiteralPath $DAClipWeights
            if ($source.PSIsContainer -or $source.Extension -ne '.safetensors') {
                throw 'DAClipWeights must be a converted DA-CLIP safetensors file.'
            }
            $destination = Join-Path $models 'daclip-uir.safetensors'
            if ($source.FullName -ne $destination) {
                Copy-Item -LiteralPath $source.FullName -Destination $destination -Force
            }
            Write-Host 'Ready: daclip-uir.safetensors'
        }
        Write-Host 'See XRestormer/README.txt to download and convert additional restoration weights.'
    }
    Write-Host 'Done. Open Filters > AI Filters in GIMP.'
} finally {
    $lock.Dispose()
}
