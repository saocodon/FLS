$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $repoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Create the project .venv and install requirements.lock before building."
}

$distPath = Join-Path $repoRoot "dist\portable"
$workPath = Join-Path $repoRoot "tmp\pyinstaller-work"
$specPath = Join-Path $repoRoot "tmp\pyinstaller-spec"
$manual = Join-Path $repoRoot "docs\b-64513en-01-fanuc-pmc-programming_compress.pdf"
$largeDemo = Join-Path $repoRoot "examples\large-logic-300.mnemonic"

& $python -m PyInstaller `
    --noconfirm `
    --clean `
    --onedir `
    --windowed `
    --name FLS `
    --paths (Join-Path $repoRoot "src") `
    --collect-data fls.resources `
    --add-data "$manual;docs" `
    --add-data "$largeDemo;examples" `
    --distpath $distPath `
    --workpath $workPath `
    --specpath $specPath `
    (Join-Path $repoRoot "src\fls\__main__.py")
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE."
}

Copy-Item -LiteralPath (Join-Path $repoRoot "packaging\PORTABLE-README.txt") `
    -Destination (Join-Path $distPath "FLS\README.txt") -Force
Write-Host "Portable app created: $(Join-Path $distPath 'FLS\FLS.exe')"

$archive = Join-Path $distPath "FLS-portable.zip"
Compress-Archive -Path (Join-Path $distPath "FLS") -DestinationPath $archive `
    -CompressionLevel Optimal -Force -ErrorAction Stop
if (-not (Test-Path -LiteralPath $archive)) {
    throw "Portable archive was not created: $archive"
}
Write-Host "Portable archive created: $archive"
