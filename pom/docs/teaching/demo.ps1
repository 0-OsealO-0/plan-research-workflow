# 3-minute demo: run the synthetic fixture, never touches your draft.
$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONUTF8 = '1'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$root = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
$pom = Join-Path $root 'pom'
$fixture = Join-Path $pom 'fixtures\good'
$out = Join-Path $env:TEMP 'pom-demo'
$py = 'C:\Users\30139\AppData\Local\Programs\Python\Python312\python.exe'

Write-Host '== 1/3 help.py (first-screen) ==' -ForegroundColor Cyan
& $py (Join-Path $pom 'scripts\help.py') --dir $fixture
Write-Host ''

Write-Host '== 2/3 gate.py (I1-I4) ==' -ForegroundColor Cyan
& $py (Join-Path $pom 'scripts\gate.py') (Join-Path $fixture 'paper.yaml') --draft (Join-Path $fixture 'draft.md')
Write-Host ("   exit={0}  (0=ok, 1=structural issues, 2=environment)" -f $LASTEXITCODE)
Write-Host ''

Write-Host '== 3/3 pipeline.py (receipt/report/html) ==' -ForegroundColor Cyan
& $py (Join-Path $pom 'scripts\pipeline.py') (Join-Path $fixture 'paper.yaml') --draft (Join-Path $fixture 'draft.md') --out $out
$pipe = $LASTEXITCODE
Write-Host ("   exit={0}; outputs in {1}" -f $pipe, $out)

Write-Host ''
if ($pipe -eq 0 -and (Test-Path (Join-Path $out 'report.md'))) {
    Write-Host 'DEMO PASS' -ForegroundColor Green
} else {
    Write-Host 'DEMO FAIL: paste the three outputs above' -ForegroundColor Red
    exit 1
}
