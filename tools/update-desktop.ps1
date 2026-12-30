# Release entry point. Run outside the installed runtime so Windows can rename it.
[CmdletBinding()]
param([string]$VerifiedBuild)
$ErrorActionPreference = 'Stop'

function Assert-WorkstationIdle([string]$Install) {
    $prefix = [IO.Path]::GetFullPath($Install) + '\'
    $busy = Get-Process | Where-Object {
        $_.Path -and $_.Path.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)
    }
    if ($busy) { throw '工作台仍在运行，已保留原版。请正常退出后再更新。' }
}

function Install-DesktopBuild($Install, $Backup, $Desktop, $Programs, $Key) {
    $Install = [IO.Path]::GetFullPath($Install)
    $Backup = [IO.Path]::GetFullPath($Backup)
    $incoming = Join-Path $Backup 'Extracted'
    $prior = Join-Path $Backup 'application'
    $exe = Join-Path $Install 'YingyanJP.exe'
    $icon = Join-Path $Install 'resources\app\dragon.ico'
    $rel = 'resources\app\package.json'
    $old = Get-Content -LiteralPath (Join-Path $Install $rel) -Raw -Encoding UTF8 | ConvertFrom-Json
    $new = Get-Content -LiteralPath (Join-Path $incoming $rel) -Raw -Encoding UTF8 | ConvertFrom-Json
    $receipt = Get-Content -LiteralPath (Join-Path $Backup 'verified.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $version = $receipt.version
    $reg = Get-ItemProperty -LiteralPath $Key
    if ($old.name -ne 'yingyan-jp3' -or $new.name -ne $old.name -or $new.version -ne $version -or
        $receipt.smoke -ne 'passed' -or [version]$old.version -gt [version]$version -or
        $reg.UninstallString.Trim('"') -ne (Join-Path $Install 'Uninstall.exe') -or
        (Get-Item -LiteralPath $Install).Attributes.HasFlag([IO.FileAttributes]::ReparsePoint) -or
        (Test-Path -LiteralPath $prior)) { throw '安装路径、版本或构建记录不匹配，停止替换。' }
    foreach ($name in 'UserData','portable.flag','Profile') {
        if (Test-Path -LiteralPath (Join-Path $Install $name)) { throw '请单独处理便携版及用户资料。' }
    }
    $shortcut = 'Codex工作台（启动）.lnk'
    $links = @((Join-Path $Desktop $shortcut), (Join-Path $Programs $shortcut))
    $shell = New-Object -ComObject WScript.Shell
    foreach ($link in $links) {
        if ((Test-Path -LiteralPath $link) -and $shell.CreateShortcut($link).TargetPath -ne $exe) {
            throw "快捷方式已被其他应用占用 $link"
        }
    }
    $setup = Join-Path $Desktop 'Codex工作台（安装包）.exe'
    $legacy = Join-Path $Desktop "Codex工作台_$version.exe"
    $installer = Join-Path $Backup 'installer.exe'
    if ((Get-FileHash -LiteralPath $installer).Hash -ne $receipt.sha256) { throw '安装包校验失败。' }
    if ((Test-Path -LiteralPath $setup) -and
        (Get-Item -LiteralPath $setup).VersionInfo.FileDescription -ne '映研 JP · Codex工作台安装程序') {
        throw '同名文件不属于映研 JP，已保留原文件。'
    }
    $saved = [ordered]@{}
    $saved[$links[0]] = 'desktop.lnk'
    $saved[$links[1]] = 'start-menu.lnk'
    $saved[$setup] = 'previous-installer.exe'
    if ((Test-Path -LiteralPath $legacy) -and (Get-FileHash -LiteralPath $legacy).Hash -eq $receipt.sha256) {
        $saved[$legacy] = 'versioned-installer.exe'
    }
    $reg | Select-Object DisplayName,DisplayVersion,UninstallString | ConvertTo-Json |
        Set-Content -LiteralPath (Join-Path $Backup 'previous.json') -Encoding UTF8
    $moved = @()
    $created = @()
    $switched = $false
    $registered = $false
    Assert-WorkstationIdle $Install
    [IO.Directory]::Move($Install, $prior)
    try {
        [IO.Directory]::Move($incoming, $Install)
        $switched = $true
        foreach ($path in $saved.Keys) {
            if (Test-Path -LiteralPath $path) {
                [IO.File]::Move($path, (Join-Path $Backup $saved[$path]))
                $moved += $path
            }
        }
        [IO.File]::Move($installer, $setup)
        $created += $setup
        foreach ($path in $links) {
            $link = $shell.CreateShortcut($path)
            $link.TargetPath = $exe
            $link.WorkingDirectory = $Install
            $link.IconLocation = "$icon,0"
            $link.Description = "映研 JP $version · Codex工作台"
            $created += $path
            $link.Save()
            $actual = $shell.CreateShortcut($path)
            if ($actual.TargetPath -ne $exe -or $actual.IconLocation.Split(',')[0] -ne $icon) {
                throw '启动快捷方式校验失败。'
            }
        }
        $registered = $true
        Set-ItemProperty -LiteralPath $Key -Name DisplayName -Value "映研 JP $version · Codex工作台"
        Set-ItemProperty -LiteralPath $Key -Name DisplayVersion -Value $version
        if ((Get-ItemProperty -LiteralPath $Key).DisplayVersion -ne $version -or
            !(Test-Path -LiteralPath $exe -PathType Leaf) -or !(Test-Path -LiteralPath $icon -PathType Leaf) -or
            (Get-FileHash -LiteralPath $setup).Hash -ne $receipt.sha256) { throw '安装后核验失败。' }
    } catch {
        $failure = $_
        if ($switched) { [IO.Directory]::Move($Install, $incoming) }
        [IO.Directory]::Move($prior, $Install)
        foreach ($path in $created) {
            if (Test-Path -LiteralPath $path) {
                [IO.File]::Move($path, (Join-Path $Backup ('failed-' + $saved[$path])))
            }
        }
        foreach ($path in $moved) { [IO.File]::Move((Join-Path $Backup $saved[$path]), $path) }
        if ($registered) {
            Set-ItemProperty -LiteralPath $Key -Name DisplayName -Value $reg.DisplayName
            Set-ItemProperty -LiteralPath $Key -Name DisplayVersion -Value $reg.DisplayVersion
        }
        throw $failure
    }
    Write-Output "已更新 $($old.version) -> $version"
    Write-Output $links[0], $setup, $Backup
}

if ($MyInvocation.InvocationName -eq '.') { return }
$installed = Join-Path $env:LOCALAPPDATA 'Programs\YingyanJP3'
$python = Join-Path $installed 'resources\app\runtime\python.exe'
$store = Join-Path $env:LOCALAPPDATA 'YingyanJP3\UpgradeBackups'
[void][IO.Directory]::CreateDirectory($store)
$folder = Join-Path $store ("desktop-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [Guid]::NewGuid().ToString('N').Substring(0,8))
$options = @('--desktop-stage', $folder)
if ($VerifiedBuild) { $options += @('--verified-build', $VerifiedBuild) }
Assert-WorkstationIdle $installed
& $python -B -X utf8 (Join-Path $PSScriptRoot 'package.py') @options
if ($LASTEXITCODE -ne 0) { throw '构建或隔离测试失败，未替换工作台。' }
Install-DesktopBuild $installed $folder ([Environment]::GetFolderPath('DesktopDirectory')) `
    ([Environment]::GetFolderPath('Programs')) 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\YingyanJP3'
