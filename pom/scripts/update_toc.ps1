$ErrorActionPreference = 'Continue'
$target = $env:TOC_DOC
if (-not $target -and $args.Count -gt 0) { $target = $args[0] }
if (-not $target) { "toc-fail: no path"; exit 1 }
if (-not (Test-Path -LiteralPath $target)) { "toc-fail: not found"; exit 1 }
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
  $doc = $word.Documents.Open($target)
  "opened: $($doc -ne $null) fields=$($doc.Fields.Count)"
  $doc.Fields.Update() | Out-Null
  $doc.Save()
  $pages = $doc.ComputeStatistics(2)
  $doc.Close($false)
  "toc-updated pages=$pages"
} catch {
  "toc-fail: " + $_.Exception.Message
  exit 1
} finally {
  try { $word.Quit() } catch {}
}
