# 创建「星冕 · CrownStride」Windows 桌面快捷方式
$root = Split-Path -Parent $PSScriptRoot
$desktop = [Environment]::GetFolderPath('Desktop')
$lnkPath = Join-Path $desktop '星冕 CrownStride.lnk'
$exe = Join-Path $root 'CrownStride\CrownStride.exe'
$ico = Join-Path $root 'CrownStride\resources\app.asar.unpacked\build\icon.ico'
if (-not (Test-Path $ico)) {
    $ico = Join-Path $root 'desktop\build\icon.ico'
}
$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut($lnkPath)
if (Test-Path $exe) {
    $sc.TargetPath = $exe
    $sc.WorkingDirectory = Join-Path $root 'CrownStride'
    $sc.IconLocation = "$ico,0"
} else {
    $sc.TargetPath = Join-Path $root 'desktop\node_modules\electron\dist\electron.exe'
    $sc.Arguments = "`"$root\desktop`""
    $sc.WorkingDirectory = Join-Path $root 'desktop'
    $sc.IconLocation = "$ico,0"
}
$sc.Description = '星冕 · CrownStride — UmaAuto 智驾育成台'
$sc.Save()
Write-Host "[ok] 已创建桌面快捷方式: $lnkPath"
