param([string]$Doc)
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$doc = $word.Documents.Open($Doc, $false, $false)
$doc.Fields.Update() | Out-Null
$doc.Repaginate()
$doc.Save()
$doc.Close(0)
$word.Quit()
Write-Output "TOC updated"
