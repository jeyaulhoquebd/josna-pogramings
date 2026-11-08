# Word দিয়ে .docx খুলে সূচিপত্রের পৃষ্ঠা নম্বর বসানো, আবার সেভ, আর যাচাইয়ের জন্য PDF
param([string]$Docx, [string]$CheckPdf)
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($Docx)
    $doc.Repaginate()
    foreach ($t in $doc.TablesOfContents) { $t.Update() }
    $doc.Fields.Update() | Out-Null
    $doc.Save()
    $doc.ExportAsFixedFormat($CheckPdf, 17)
    "পৃষ্ঠা: " + $doc.ComputeStatistics(2)
    $doc.Close()
} finally {
    $word.Quit()
}
