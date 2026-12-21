<#
.SYNOPSIS
    编译 UmaAi (UAF) 双目标（UmaAi.exe + UmaSelfplay.exe）并部署至 F:\UmaAuto\runtime\umaai_bin\。
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File F:\UmaAuto\tools\build_umaai.ps1
    powershell -ExecutionPolicy Bypass -File F:\UmaAuto\tools\build_umaai.ps1 -Target MainAI
    powershell -ExecutionPolicy Bypass -File F:\UmaAuto\tools\build_umaai.ps1 -Target Selfplay -RestoreOnly
#>
[CmdletBinding()]
param(
    [ValidateSet("All", "MainAI", "Selfplay", "Bench")]
    [string]$Target = "All",
    [switch]$RestoreOnly,
    [string]$OutDir = "F:\UmaAuto\runtime\umaai_bin",
    [string]$OfficialDir = "F:\UmaAiUAF"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$SrcRoot = Join-Path $RepoRoot "umaai_src"
$ProjPath = Join-Path $SrcRoot "UmaSimulator\UmaSimulator.vcxproj"
$PkgRoot = Join-Path $SrcRoot "packages"

function Restore-NuGetPackage {
    param([string]$Id, [string]$Version)
    $dest = Join-Path $PkgRoot "$Id.$Version"
    if (Test-Path $dest) {
        Write-Host "[nuget] 已存在: $Id.$Version"
        return
    }
    New-Item -ItemType Directory -Force -Path $PkgRoot | Out-Null
    $idLower = $Id.ToLowerInvariant()
    $verLower = $Version.ToLowerInvariant()
    $url = "https://api.nuget.org/v3-flatcontainer/$idLower/$verLower/$idLower.$verLower.nupkg"
    $zipPath = Join-Path $PkgRoot "$Id.$Version.zip"
    Write-Host "[nuget] 下载 $url ..."
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    if (Get-Command curl.exe -ErrorAction SilentlyContinue) {
        & curl.exe -fL --retry 4 --retry-delay 2 --connect-timeout 20 -o $zipPath $url
        if ($LASTEXITCODE -ne 0) {
            throw "curl 下载失败 ($LASTEXITCODE): $url"
        }
    } else {
        Invoke-WebRequest -Uri $url -OutFile $zipPath -UseBasicParsing
    }
    Expand-Archive -Path $zipPath -DestinationPath $dest -Force
    Remove-Item -Force $zipPath
    Write-Host "[nuget] 已解压 → $dest"
}

Write-Host "=== 1. 检查/还原 NuGet 依赖 (DirectML + OnnxRuntime.DirectML) ==="
Restore-NuGetPackage -Id "Microsoft.AI.DirectML" -Version "1.13.1"
Restore-NuGetPackage -Id "Microsoft.ML.OnnxRuntime.DirectML" -Version "1.17.3"

if ($RestoreOnly) {
    Write-Host "[ok] NuGet 依赖已就绪，-RestoreOnly 退出。"
    exit 0
}

Write-Host "=== 2. 探测 Visual Studio / MSVC (cl.exe) 与 Windows SDK ==="
$vswhere = "C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe"
$vsInstalls = @()
if (Test-Path $vswhere) {
    $vsInstalls += (& $vswhere -all -products * -property installationPath | Where-Object { $_ })
}
foreach ($fallback in @("G:\Visual Studio\benti", "C:\Program Files\Microsoft Visual Studio\2022\BuildTools", "C:\Program Files\Microsoft Visual Studio\2022\Community")) {
    if ((Test-Path $fallback) -and ($vsInstalls -notcontains $fallback)) {
        $vsInstalls += $fallback
    }
}

$msbuild = $null
$clExe = $null
$toolset = $null
foreach ($inst in $vsInstalls) {
    $candMsb = Join-Path $inst "MSBuild\Current\Bin\amd64\MSBuild.exe"
    if (-not (Test-Path $candMsb)) { $candMsb = Join-Path $inst "MSBuild\Current\Bin\MSBuild.exe" }
    $candCl = Get-ChildItem (Join-Path $inst "VC\Tools\MSVC") -Recurse -Filter "cl.exe" -ErrorAction SilentlyContinue |
              Where-Object { $_.FullName -match "Hostx64\\x64\\cl\.exe$" } |
              Sort-Object FullName -Descending |
              Select-Object -First 1
    if ((Test-Path $candMsb) -and $candCl) {
        $msbuild = $candMsb
        $clExe = $candCl.FullName
        if ($clExe -match "MSVC\\14\.5") { $toolset = "v145" }
        elseif ($clExe -match "MSVC\\14\.4|MSVC\\14\.3") { $toolset = "v143" }
        else { $toolset = "v143" }
        break
    }
}

$kitsRoots = @()
foreach ($regPath in @(
    "HKLM:\SOFTWARE\Microsoft\Windows Kits\Installed Roots",
    "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows Kits\Installed Roots"
)) {
    try {
        $kr = (Get-ItemProperty -Path $regPath -Name KitsRoot10 -ErrorAction Stop).KitsRoot10
        if ($kr -and ($kitsRoots -notcontains $kr)) { $kitsRoots += $kr }
    } catch {}
}
foreach ($fb in @("C:\Program Files (x86)\Windows Kits\10\", "G:\Windows Kits\10\")) {
    if ((Test-Path $fb) -and ($kitsRoots -notcontains $fb)) { $kitsRoots += $fb }
}
$winSdk = $null
foreach ($kr in $kitsRoots) {
    $inc = Join-Path $kr "Include"
    $cand = Get-ChildItem $inc -Directory -ErrorAction SilentlyContinue |
            Where-Object { $_.Name -match "^10\.0\." } |
            Sort-Object Name -Descending |
            Select-Object -First 1
    if ($cand) { $winSdk = $cand; break }
}

if (-not $msbuild -or -not $clExe -or -not $winSdk) {
    Write-Error @"
[stop] 未检测到完整的 MSVC C++ 编译工具链（cl.exe）或 Windows 10/11 SDK！
  - MSBuild : $(if ($msbuild) { $msbuild } else { 'MISSING' })
  - cl.exe  : $(if ($clExe) { $clExe } else { 'MISSING' })
  - WinSDK  : $(if ($winSdk) { $winSdk.Name } else { 'MISSING' })

修复步骤（二选一）：
  1) 打开 Visual Studio Installer，找到已安装的 Visual Studio，点击「继续/修复」，勾选「使用 C++ 的桌面开发」（含 MSVC 生成工具 + Windows 11 SDK）。
  2) 或在管理员 PowerShell 中运行：
     winget install Microsoft.VisualStudio.2022.BuildTools --override "--quiet --wait --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
完成安装后重新执行本脚本即可。
"@
    exit 1
}

Write-Host "[ok] MSBuild : $msbuild"
Write-Host "[ok] cl.exe  : $clExe (Toolset=$toolset)"
Write-Host "[ok] WinSDK  : $($winSdk.Name)"

function Build-One {
    param([string]$MacroName, [string]$ExeBaseName)
    $buildSub = Join-Path $SrcRoot "x64\Release_$ExeBaseName\"
    $intSub = Join-Path $SrcRoot "x64\Int_$ExeBaseName\"
    New-Item -ItemType Directory -Force -Path $buildSub, $intSub | Out-Null

    Write-Host "=== 编译 $ExeBaseName.exe (/D$MacroName) ==="
    $prevCL = $env:CL
    $env:CL = "/D$MacroName /DUSE_BACKEND=4"
    try {
        & $msbuild $ProjPath `
            /t:Build `
            /p:Configuration=Release `
            /p:Platform=x64 `
            /p:PlatformToolset=$toolset `
            /p:WindowsTargetPlatformVersion=$($winSdk.Name) `
            /p:TargetName=$ExeBaseName `
            /p:OutDir=$buildSub `
            /p:IntDir=$intSub `
            /m /v:minimal
        if ($LASTEXITCODE -ne 0) {
            throw "MSBuild 编译 $ExeBaseName 失败 (exit=$LASTEXITCODE)"
        }
    }
    finally {
        $env:CL = $prevCL
    }

    $builtExe = Join-Path $buildSub "$ExeBaseName.exe"
    if (-not (Test-Path $builtExe)) {
        throw "未找到编译产物: $builtExe"
    }
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    Copy-Item -Force $builtExe (Join-Path $OutDir "$ExeBaseName.exe")
    Write-Host "[ok] 已部署 → $(Join-Path $OutDir "$ExeBaseName.exe")"
}

if ($Target -eq "All" -or $Target -eq "MainAI") {
    Build-One -MacroName "UMAAI_MAINAI" -ExeBaseName "UmaAi"
}
if ($Target -eq "All" -or $Target -eq "Selfplay") {
    Build-One -MacroName "UMAAI_SELFPLAY" -ExeBaseName "UmaSelfplay"
}
if ($Target -eq "Bench") {
    Build-One -MacroName "UMAAI_MODELCOMPARE" -ExeBaseName "UmaBench"
}

Write-Host "=== 3. 同步运行时 DLL、db/ 与默认配置 → $OutDir ==="
New-Item -ItemType Directory -Force -Path $OutDir, (Join-Path $OutDir "db") | Out-Null

# DLLs
$ortDll = Join-Path $PkgRoot "Microsoft.ML.OnnxRuntime.DirectML.1.17.3\runtimes\win-x64\native\onnxruntime.dll"
$dmlDll = Join-Path $PkgRoot "Microsoft.AI.DirectML.1.13.1\bin\x64-win\DirectML.dll"
if (-not (Test-Path $ortDll)) { $ortDll = Join-Path $SrcRoot "UmaSimulator\External\onnx\onnxruntime.dll" }
if (-not (Test-Path $dmlDll)) { $dmlDll = Join-Path $OfficialDir "DirectML.dll" }
foreach ($dll in @($ortDll, $dmlDll)) {
    if (Test-Path $dll) { Copy-Item -Force $dll $OutDir }
}

# db files (keep existing custom model.onnx if user already deployed one)
$srcDb = Join-Path $SrcRoot "db"
foreach ($fn in @("umaDB.json", "cardDB.json", "text_data.json", "roleplay.json")) {
    $p = Join-Path $srcDb $fn
    if (Test-Path $p) { Copy-Item -Force $p (Join-Path $OutDir "db\$fn") }
}
foreach ($sub in @("cardtest", "card", "uma")) {
    $sp = Join-Path $srcDb $sub
    if (Test-Path $sp) { Copy-Item -Recurse -Force $sp (Join-Path $OutDir "db\$sub") }
}
$dstModel = Join-Path $OutDir "db\model.onnx"
if (-not (Test-Path $dstModel)) {
    $srcModel = Join-Path $OfficialDir "db\model.onnx"
    if (-not (Test-Path $srcModel)) { $srcModel = Join-Path $srcDb "model.onnx" }
    if (Test-Path $srcModel) { Copy-Item -Force $srcModel $dstModel }
}

# Default configs (do not overwrite existing customized configs)
$dstAiCfg = Join-Path $OutDir "aiConfig.json"
if (-not (Test-Path $dstAiCfg)) {
    if (Test-Path (Join-Path $OfficialDir "aiConfig.json")) {
        Copy-Item (Join-Path $OfficialDir "aiConfig.json") $dstAiCfg
    } else {
        Set-Content -Encoding UTF8 -Path $dstAiCfg -Value "{`n  `"radicalFactor`": 3,`n  `"searchSingleMax`": 5000,`n  `"maxDepth`": 16,`n  `"communicationMode`": `"localfile`"`n}"
    }
}
$dstWeightCfg = Join-Path $OutDir "weightConfig.json"
if (-not (Test-Path $dstWeightCfg)) {
    Copy-Item (Join-Path $SrcRoot "ConfigTemplate\weightConfig.json") $dstWeightCfg
}
$dstSpCfg = Join-Path $OutDir "selfplayConfig.json"
if (-not (Test-Path $dstSpCfg)) {
    Copy-Item (Join-Path $SrcRoot "ConfigTemplate\selfplayConfig.json") $dstSpCfg
}

Write-Host "[done] 构建与部署完成：$OutDir"
