# 创建「星冕 · CrownStride」Windows 桌面快捷方式
$root = Split-Path -Parent $PSScriptRoot
$desktop = [Environment]::GetFolderPath('Desktop')
$lnkPath = Join-Path $desktop '星冕 CrownStride.lnk'
$exe = Join-Path $root 'CrownStride\CrownStride.exe'
$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut($lnkPath)
if (Test-Path $exe) {
    $sc.TargetPath = $exe
    $sc.WorkingDirectory = Join-Path $root 'CrownStride'
    $sc.IconLocation = "$exe,0"
} else {
    $sc.TargetPath = Join-Path $root 'desktop\node_modules\electron\dist\electron.exe'
    $sc.Arguments = "`"$root\desktop`""
    $sc.WorkingDirectory = Join-Path $root 'desktop'
    $sc.IconLocation = Join-Path $root 'desktop\build\icon.ico'
}
$sc.Description = '星冕 · CrownStride — UmaAuto 智驾育成台'
$sc.Save()
Write-Host "[ok] 已创建桌面快捷方式: $lnkPath"
