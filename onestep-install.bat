@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
set "OSUCHITSU_SETUP=%~f0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$code = [IO.File]::ReadAllText($env:OSUCHITSU_SETUP); & ([scriptblock]::Create(($code -split '(?m)^# SETUP_SCRIPT\r?$',2)[1]))"
if errorlevel 1 goto failed
if /i "%~1"=="--no-launch" exit /b 0
pushd "%~dp0EasyNovelAssistantosuChitsu" || goto failed
call launch_react.bat
set "RESULT=%errorlevel%"
popd
exit /b %RESULT%
:failed
echo セットアップに失敗しました。上のエラーと doc\troubleshooting.md を確認してください。
echo https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/blob/main/doc/troubleshooting.md
pause
exit /b 1

# SETUP_SCRIPT
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$parent = Split-Path -Parent $env:OSUCHITSU_SETUP
$repo = Join-Path $parent 'EasyNovelAssistantosuChitsu'
$url = 'https://github.com/nappaniconico/EasyNovelAssistantosuChitsu.git'
$stage = '配置先の確認'

function Find-Tool($name, $paths) {
    $cmd = Get-Command "$name.exe" -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { return $cmd.Source }
    foreach ($path in $paths) {
        if (Test-Path -LiteralPath $path -PathType Leaf) { return $path }
    }
}

try {
    Write-Host "インストール先　$repo"
    if (Test-Path -LiteralPath "$parent\launch_react.bat") {
        throw 'ここはアプリ本体のフォルダです。起動には launch_react.bat を使い、新規導入は別のフォルダで行ってください。'
    }
    $existing = Test-Path -LiteralPath $repo
    if ($existing -and !(Test-Path -LiteralPath "$repo\.git")) {
        throw '同名のフォルダがあります。中身を削除せず、別の空きフォルダで実行してください。'
    }
    $tools = $null
    $stage = '[1/4] Git の準備'
    Write-Host $stage
    $portable = "$repo\temp_git\PortableGit\cmd\git.exe"
    $git = Find-Tool git @($portable)
    if (!$git) {
        Write-Host 'Git for Windows から PortableGit (x64) を取得しています…'
        $release = Invoke-RestMethod 'https://api.github.com/repos/git-for-windows/git/releases/latest'
        $asset = $release.assets | Where-Object { $_.name -match '^PortableGit-[0-9.]+-64-bit\.7z\.exe$' } | Select-Object -First 1
        if (!$asset -or $asset.digest -notmatch '^sha256:[a-fA-F0-9]{64}$') {
            throw 'PortableGit の配布情報を確認できません。Git を手動で導入して再試行してください。'
        }
        $tools = Join-Path $parent ('osuChitsu-git-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $tools | Out-Null
        $archive = "$tools\PortableGit.exe"
        Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $archive
        if ("sha256:$((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash)" -ne $asset.digest) {
            throw 'PortableGit の検証に失敗しました。ネットワークを確認してください。'
        }
        $extract = Start-Process -FilePath $archive -ArgumentList "-y -o`"$tools\PortableGit`"" -Wait -PassThru -WindowStyle Hidden
        $git = "$tools\PortableGit\cmd\git.exe"
        if ($extract.ExitCode -ne 0 -or !(Test-Path -LiteralPath $git)) { throw 'PortableGit を展開できません。' }
        Remove-Item -LiteralPath $archive
    }

    $stage = '[2/4] 本体の取得・更新'
    Write-Host $stage
    if ($existing) {
        $origin = & $git -C $repo remote get-url origin
        if ($LASTEXITCODE -ne 0 -or $origin -ne $url) { throw '取得元が異なります。既存環境の更新を中止しました。' }
        $branch = & $git -C $repo branch --show-current
        if ($LASTEXITCODE -ne 0 -or $branch -cne 'main') { throw 'main 以外のブランチです。自動更新を中止しました。' }
        & $git -C $repo diff --quiet HEAD --
        if ($LASTEXITCODE -ne 0) { throw 'ローカル変更を確認してください。更新せずに起動するには launch_react.bat を使ってください。' }
        & $git -C $repo pull --ff-only origin main
    } else {
        & $git clone --branch main $url $repo
    }
    if ($LASTEXITCODE -ne 0) { throw 'Git の処理に失敗しました。通信と上記のメッセージを確認してください。' }
    if ($tools -and !(Test-Path -LiteralPath "$repo\temp_git")) {
        $resolvedTools = (Resolve-Path -LiteralPath $tools).ProviderPath
        $resolvedRepo = (Resolve-Path -LiteralPath $repo).ProviderPath
        if ((Split-Path -Parent $resolvedTools) -ne $parent -or (Split-Path -Parent $resolvedRepo) -ne $parent) {
            throw 'PortableGit の配置先を確認してください。'
        }
        Move-Item -LiteralPath $tools -Destination "$repo\temp_git"
    }
    foreach ($file in 'launch_react.bat','react_main.py','frontend\public\app.js','uv.lock','pyproject.toml') {
        if (!(Test-Path -LiteralPath "$repo\$file" -PathType Leaf)) { throw "配布ファイルが不足しています　$file" }
    }

    $stage = '[3/4] uv の準備'
    Write-Host $stage
    $paths = @("$env:USERPROFILE\.local\bin\uv.exe","$env:USERPROFILE\.cargo\bin\uv.exe")
    $uv = Find-Tool uv $paths
    if (!$uv) {
        Write-Host 'Astral 公式インストーラーで uv を導入しています…'
        $env:UV_INSTALL_DIR = "$env:USERPROFILE\.local\bin"
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -Command 'irm https://astral.sh/uv/install.ps1 | iex'
        if ($LASTEXITCODE -ne 0) { throw 'uv の導入に失敗しました。通信を確認してください。' }
        $uv = Find-Tool uv $paths
        if (!$uv) { throw 'uv.exe が見つかりません。ターミナルを開き直し、uv --version を確認してください。' }
    }
    $stage = '[4/4] Python と依存ライブラリの準備'
    Write-Host $stage
    Set-Location -LiteralPath $repo
    $env:UV_PROJECT_ENVIRONMENT = "$repo\.venv"
    & $uv sync --locked
    if ($LASTEXITCODE -ne 0) { throw 'アプリを終了し、通信と空き容量を確認して再実行してください。' }
    Write-Host "準備完了。次回からは $repo\launch_react.bat を実行してください。"
} catch {
    Write-Host "$stage で停止しました。 $($_.Exception.Message)" -ForegroundColor Red
    if ($tools -and (Test-Path -LiteralPath $tools)) { Write-Host "一時ファイル　$tools" }
    exit 1
}
