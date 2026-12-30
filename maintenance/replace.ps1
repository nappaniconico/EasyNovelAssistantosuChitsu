# Executed by the installed app after it verifies the official ZIP.
$ErrorActionPreference = 'Stop'
$exe = $env:OSU_EXE
$dir = $env:OSU_STAGE
$next = Join-Path $dir 'next.exe'
$ready = Join-Path $dir 'ready'
$backup = $exe + '.bak'
$log = $exe + '.update.log'
$swapped = $false
$child = $null
function Start-Editor {
    $opts = @{FilePath=$exe; WorkingDirectory=(Split-Path -Parent $exe); PassThru=$true}
    if ($env:OSU_HEADLESS -eq '1') {
        $opts.ArgumentList = '--no-browser'
        $opts.WindowStyle = 'Hidden'
    }
    Start-Process @opts
}
function Switch-File($source, $save) {
    for ($attempt=0; $attempt -lt 120; $attempt++) {
        try {
            [IO.File]::Replace($source, $exe, $save)
            return
        } catch [IO.IOException], [UnauthorizedAccessException] {
            if ($attempt -eq 119) { throw }
            Start-Sleep -Milliseconds 250
        }
    }
}
try {
    if ((Get-FileHash -LiteralPath $next -Algorithm SHA256).Hash -ne $env:OSU_HASH) {
        throw 'Staged executable checksum mismatch'
    }
    [IO.File]::WriteAllText((Join-Path $dir 'waiting'), 'OK')
    for ($i=0; $i -lt 120; $i++) {
        if (Test-Path -LiteralPath (Join-Path $dir 'go')) { break }
        Start-Sleep -Milliseconds 250
    }
    if ($i -ge 120) { throw 'Update cancelled before shutdown' }
    Switch-File $next $backup
    $swapped = $true
    $env:OSU_READY = $ready
    $child = Start-Editor
    for ($i=0; $i -lt 180; $i++) {
        if (Test-Path -LiteralPath $ready) {
            if ([IO.File]::ReadAllText($ready) -ne $env:OSU_VERSION) { throw 'Version mismatch' }
            try { [IO.File]::WriteAllText($log, ('Updated to ' + $env:OSU_VERSION)) } catch {}
            exit 0
        }
        if ($child.HasExited) { throw 'New version exited before startup' }
        Start-Sleep -Milliseconds 500
    }
    throw 'Startup timed out'
} catch {
    $reason = $_.Exception.Message
    if ($swapped) {
        if ($child -and !$child.HasExited) {
            & "$env:SystemRoot\System32\taskkill.exe" /PID $child.Id /T /F | Out-Null
        }
        Switch-File $backup (Join-Path $dir 'failed.exe')
        $env:OSU_READY = $null
        $env:OSU_ROLLBACK = '1'
        Start-Editor | Out-Null
    }
    [IO.File]::WriteAllText($log, $reason)
    exit 1
} finally {
    foreach ($name in 'waiting','go','ready','next.exe','release.zip','failed.exe') {
        Remove-Item -LiteralPath (Join-Path $dir $name) -ErrorAction SilentlyContinue
    }
    if ([IO.Directory]::Exists($dir) -and ![IO.Directory]::GetFileSystemEntries($dir).Length) {
        [IO.Directory]::Delete($dir)
    }
}
