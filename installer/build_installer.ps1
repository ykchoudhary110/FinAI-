$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $Csc)) {
    throw "Could not find .NET Framework csc.exe at $Csc"
}

Write-Host "[1/4] Compiling FinAI-Enterprise.exe desktop launcher..." -ForegroundColor Cyan
& $Csc /nologo /target:winexe /platform:anycpu /optimize+ `
    /win32icon:"$PSScriptRoot\finai.ico" `
    /out:"$PSScriptRoot\FinAI-Enterprise.exe" `
    "$PSScriptRoot\Launcher.cs"
if ($LASTEXITCODE -ne 0) { throw "Failed compiling Launcher.cs" }

Write-Host "[2/4] Staging clean FinAI application payload (no DB, secrets, or .venv)..." -ForegroundColor Cyan
$Stage = Join-Path $env:TEMP ("finai_stage_" + [guid]::NewGuid().ToString("N"))
$PayloadZip = Join-Path $PSScriptRoot "FinAI_Payload.zip"
New-Item -ItemType Directory -Force -Path $Stage | Out-Null
if (Test-Path $PayloadZip) { Remove-Item $PayloadZip -Force }

try {
    Copy-Item "app.py", "requirements.txt", "README.md" $Stage

    New-Item -ItemType Directory -Force -Path (Join-Path $Stage ".streamlit") | Out-Null
    Copy-Item ".streamlit\config.toml" (Join-Path $Stage ".streamlit\config.toml")

    New-Item -ItemType Directory -Force -Path (Join-Path $Stage "finai") | Out-Null
    Get-ChildItem "finai" -Filter "*.py" | ForEach-Object {
        Copy-Item $_.FullName (Join-Path $Stage "finai\$($_.Name)")
    }

    New-Item -ItemType Directory -Force -Path (Join-Path $Stage "demo_data") | Out-Null
    Copy-Item "demo_data\*" (Join-Path $Stage "demo_data") -Recurse

    New-Item -ItemType Directory -Force -Path (Join-Path $Stage "rag_docs") | Out-Null
    Copy-Item "rag_docs\*" (Join-Path $Stage "rag_docs") -Recurse

    Write-Host "[3/4] Compressing FinAI_Payload.zip..." -ForegroundColor Cyan
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::CreateFromDirectory($Stage, $PayloadZip, [System.IO.Compression.CompressionLevel]::Optimal, $false)
}
finally {
    Remove-Item $Stage -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host "[4/4] Building self-contained FinAI-Enterprise-Setup.exe..." -ForegroundColor Cyan
& $Csc /nologo /target:winexe /platform:anycpu /optimize+ `
    /win32icon:"$PSScriptRoot\finai.ico" `
    /r:System.IO.Compression.dll `
    /r:System.IO.Compression.FileSystem.dll `
    /resource:"$PayloadZip,FinAI_Payload.zip" `
    /resource:"$PSScriptRoot\FinAI-Enterprise.exe,FinAI-Enterprise.exe" `
    /resource:"$PSScriptRoot\finai.ico,finai.ico" `
    /out:"$Root\FinAI-Enterprise-Setup.exe" `
    "$PSScriptRoot\Setup.cs"
if ($LASTEXITCODE -ne 0) { throw "Failed compiling Setup.cs" }

$SetupSizeMB = [math]::Round((Get-Item "$Root\FinAI-Enterprise-Setup.exe").Length / 1MB, 2)
$LauncherKB = [math]::Round((Get-Item "$PSScriptRoot\FinAI-Enterprise.exe").Length / 1KB, 1)
$PayloadMB = [math]::Round((Get-Item $PayloadZip).Length / 1MB, 2)
Write-Host ("Built FinAI-Enterprise-Setup.exe: {0} MB (Launcher: {1} KB, Payload: {2} MB)" -f $SetupSizeMB, $LauncherKB, $PayloadMB) -ForegroundColor Green
