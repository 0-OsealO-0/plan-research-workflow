param([string]$Work = "$env:TEMP\pom-demo")

$ErrorActionPreference = 'Stop'
$py = "C:\Users\30139\AppData\Local\Programs\Python\Python312\python.exe"
$pom = Join-Path $PSScriptRoot '..' | Resolve-Path

Write-Host '[1/4] prepare workspace' -ForegroundColor Cyan
if (Test-Path $Work) { Remove-Item -Recurse -Force $Work }
New-Item -ItemType Directory -Force $Work | Out-Null
Copy-Item (Join-Path $pom 'fixtures\good\paper.yaml') $Work
Copy-Item (Join-Path $pom 'fixtures\good\draft.md') $Work
Write-Host "      $Work"

Write-Host '[2/4] help: what is missing' -ForegroundColor Cyan
& $py (Join-Path $pom 'scripts\help.py') --dir $Work
if ($LASTEXITCODE -ne 0) { throw "help.py exit $LASTEXITCODE" }

Write-Host '[3/4] pipeline: gate + checks + report' -ForegroundColor Cyan
& $py (Join-Path $pom 'scripts\pipeline.py') (Join-Path $Work 'paper.yaml') --draft (Join-Path $Work 'draft.md') --out (Join-Path $Work 'out')
if ($LASTEXITCODE -ne 0) { throw "pipeline.py exit $LASTEXITCODE" }

Write-Host '[4/4] artifacts' -ForegroundColor Cyan
Get-ChildItem (Join-Path $Work 'out') | Select-Object Name, Length | Format-Table -AutoSize | Out-String | Write-Host
Write-Host "open: $Work\out\report.html"
Write-Host 'DEMO PASS'
