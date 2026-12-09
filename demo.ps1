# demo.ps1 -- 3-minute smoke demo for plan-research-workflow v2.0
# Requires: Python 3.12 on PATH as `python` (or `py`). ASCII only on purpose:
# PowerShell 5.1 misdecodes UTF-8 sources without BOM, so keep this file ASCII.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = "python"
if (-not (Get-Command $py -ErrorAction SilentlyContinue)) { $py = "py" }

function Fail($msg) { Write-Host "FAIL: $msg" -ForegroundColor Red; exit 1 }

Write-Host ""
Write-Host "== 1/4 help.py on the good fixture" -ForegroundColor Cyan
& $py "$root\pom\scripts\help.py" --dir "$root\pom\fixtures\good"
if ($LASTEXITCODE -ne 0) { Fail "help.py exit $LASTEXITCODE" }

Write-Host ""
Write-Host "== 2/4 gate.py on the good fixture (expect 0 block)" -ForegroundColor Cyan
& $py "$root\pom\scripts\gate.py" "$root\pom\fixtures\good\paper.yaml" --draft "$root\pom\fixtures\good\draft.md"
if ($LASTEXITCODE -ne 0) { Fail "good fixture should pass but exited $LASTEXITCODE" }

Write-Host ""
Write-Host "== 3/4 gate.py on the bad fixture (expect exit 1 = hard defects found)" -ForegroundColor Cyan
& $py "$root\pom\scripts\gate.py" "$root\pom\fixtures\bad\paper.yaml" --draft "$root\pom\fixtures\bad\draft.md"
if ($LASTEXITCODE -ne 1) { Fail "bad fixture should exit 1 but exited $LASTEXITCODE" }

Write-Host ""
Write-Host "== 4/4 render the good fixture to Word" -ForegroundColor Cyan
& $py "$root\pom\scripts\render_docx.py" --draft "$root\pom\fixtures\good\draft.md" --template "$root\pom\templates\seu-thesis-2025" --title "DEMO" --out "$env:TEMP\demo-good.docx"
if ($LASTEXITCODE -ne 0) { Fail "render_docx exit $LASTEXITCODE" }

Write-Host ""
Write-Host "DEMO PASS: help / gate good / gate bad / render all behaved as expected." -ForegroundColor Green
Write-Host "Next: python pom/scripts/pipeline.py <your paper.yaml> --draft <your draft.md>"
exit 0
