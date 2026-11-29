#requires -Version 5.1
$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$source = Join-Path $root 'vscode-extension\source'
$packagePath = Join-Path $source 'package.json'
$extensionPath = Join-Path $source 'extension.js'
$dapSource = Join-Path $source 'novix_dap.py'
$dapRuntime = Join-Path $source 'novix_debug_runtime.py'
$runtimeExe = Join-Path $root 'dist\novix.exe'
$debugBin = Join-Path $source 'bin\win32-x64'
$debugExe = Join-Path $debugBin 'novix-debug.exe'
$vsixPath = Join-Path $source 'novix-language-support-1.10.0.vsix'
$issPath = Join-Path $root 'NOVIX_All_In_One_Setup.iss'
$installerPath = Join-Path $root 'dist\installer\NOVIX-Setup-2.0.2.exe'
$python = Get-Command python -ErrorAction SilentlyContinue
$node = Get-Command node -ErrorAction SilentlyContinue

function Assert-File($Path, $Description) {
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "$Description not found: $Path"
    }
}

Write-Host '=== NOVIX 2.0.2 Python-independent release build ===' -ForegroundColor Cyan
Assert-File $packagePath 'VS Code extension manifest'
Assert-File $extensionPath 'VS Code extension source'
Assert-File $dapSource 'NOVIX Debug Adapter source'
Assert-File $dapRuntime 'NOVIX debugger runtime'
Assert-File $runtimeExe 'Standalone NOVIX runtime'
Assert-File $issPath 'Inno Setup script'
if (-not $python) { throw 'Python is needed only on the developer/build machine to compile the embedded debugger. End users will NOT need Python.' }
if (-not $node) { throw 'Node.js is required to validate/package the VS Code extension.' }

$manifest = Get-Content -LiteralPath $packagePath -Raw | ConvertFrom-Json
if ($manifest.version -ne '1.10.0') { throw "Expected extension version 1.10.0, found $($manifest.version)." }
if ($manifest.main -ne './extension.js') { throw "Unexpected extension entry point: $($manifest.main)" }
$commandIds = @($manifest.contributes.commands | ForEach-Object { $_.command })
if ($commandIds -notcontains 'novix.runCurrentFile' -or $commandIds -notcontains 'novix.debugCurrentFile') {
    throw 'Run/Debug commands are missing from package.json.'
}
if ($manifest.contributes.iconThemes.id -notcontains 'novix-icons') {
    throw 'NOVIX icon theme contribution is missing.'
}
if ($manifest.contributes.configuration.properties.PSObject.Properties.Name -contains 'novix.interpreterPath') {
    throw 'Legacy Python interpreter setting remains in the extension manifest.'
}

Write-Host '[1/7] Checking standalone runtime...' -ForegroundColor Yellow
$runtimeVersion = (& $runtimeExe --version 2>&1 | Out-String).Trim()
if ($LASTEXITCODE -ne 0 -or $runtimeVersion -notmatch 'NOVIX Runtime 2\.0\.2') {
    throw "Unexpected NOVIX runtime version/output: $runtimeVersion"
}
Write-Host $runtimeVersion -ForegroundColor Green

Write-Host '[2/7] Validating extension JavaScript...' -ForegroundColor Yellow
& $node.Source --check $extensionPath
if ($LASTEXITCODE -ne 0) { throw 'extension.js failed Node.js syntax validation.' }

Write-Host '[3/7] Building self-contained NOVIX debugger...' -ForegroundColor Yellow
New-Item -ItemType Directory -Force -Path $debugBin | Out-Null
Remove-Item -LiteralPath $debugExe -Force -ErrorAction SilentlyContinue
$workPath = Join-Path $root 'build\novix-debug'
$specPath = Join-Path $root 'build\novix-debug-spec'
& $python.Source -m PyInstaller --noconfirm --clean --onefile --console `
    --name novix-debug `
    --distpath $debugBin `
    --workpath $workPath `
    --specpath $specPath `
    --add-data "$dapRuntime;." `
    $dapSource
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed while building novix-debug.exe.' }
Assert-File $debugExe 'Bundled NOVIX debugger executable'

Write-Host '[4/7] Smoke-testing the bundled debugger and embedded runtime...' -ForegroundColor Yellow
$testScript = Join-Path $root 'tools\test_novix_debug_adapter.py'
$sample = Join-Path $root 'tools\novix_debug_smoke.nvx'
Assert-File $testScript 'Debugger smoke test'
Assert-File $sample 'Debugger smoke program'
& $python.Source $testScript $debugExe $sample
if ($LASTEXITCODE -ne 0) { throw 'Bundled NOVIX debugger smoke test failed.' }

Write-Host '[5/7] Packaging VS Code extension...' -ForegroundColor Yellow
Push-Location $source
try {
    $vsce = Get-Command vsce -ErrorAction SilentlyContinue
    if ($vsce) {
        & $vsce.Source package --out $vsixPath
    } else {
        $npx = Get-Command npx -ErrorAction SilentlyContinue
        if (-not $npx) { throw 'Neither vsce nor npx was found.' }
        & $npx.Source --yes @vscode/vsce package --out $vsixPath
    }
    if ($LASTEXITCODE -ne 0) { throw 'VSIX packaging failed.' }
} finally {
    Pop-Location
}
Assert-File $vsixPath 'NOVIX 1.10.0 VSIX'

Write-Host '[6/7] Verifying VSIX contents...' -ForegroundColor Yellow
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::OpenRead($vsixPath)
try {
    $manifestEntry = $archive.GetEntry('extension/package.json')
    $adapterEntry = $archive.GetEntry('extension/bin/win32-x64/novix-debug.exe')
    $iconEntry = $archive.GetEntry('extension/novix-icon-theme.json')
    if (-not $manifestEntry -or -not $adapterEntry -or -not $iconEntry) {
        throw 'VSIX is missing its manifest, bundled debugger, or NOVIX icon theme.'
    }
    $reader = [System.IO.StreamReader]::new($manifestEntry.Open())
    try { $packed = $reader.ReadToEnd() | ConvertFrom-Json } finally { $reader.Dispose() }
    if ($packed.version -ne '1.10.0') { throw "Packed VSIX version is $($packed.version), expected 1.10.0." }
    if (@($archive.Entries | Where-Object { $_.FullName -match '\.py$' }).Count -gt 0) {
        throw 'VSIX contains Python source files; the release package must use the bundled debugger executable.'
    }
} finally {
    $archive.Dispose()
}

Write-Host '[7/7] Building final All-in-One installer...' -ForegroundColor Yellow
$candidates = @(
    "$env:ProgramFiles\Inno Setup 7\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
)
$compiler = $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Leaf) } | Select-Object -First 1
if (-not $compiler) { throw 'Inno Setup compiler not found. Install Inno Setup 6/7, then rerun this build.' }
& $compiler $issPath
if ($LASTEXITCODE -ne 0) { throw 'Inno Setup compilation failed.' }
Assert-File $installerPath 'Final NOVIX 2.0.2 installer'

Write-Host ''
Write-Host 'SUCCESS: NOVIX 2.0.2 release artifacts are ready.' -ForegroundColor Green
Get-Item -LiteralPath $vsixPath, $debugExe, $installerPath |
    Select-Object FullName, Length, LastWriteTime |
    Format-Table -AutoSize
Write-Host 'Python is required on the BUILD machine only. The end-user installer contains a standalone runtime and bundled standalone debugger.' -ForegroundColor Cyan
