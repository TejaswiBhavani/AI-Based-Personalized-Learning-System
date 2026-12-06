# finalize_word.ps1
# Opens the generated manuscript in Microsoft Word, converts every equation
# paragraph (linear UnicodeMath between the two tabs) into a professional
# Word equation, saves the .docx and exports the PDF.  Prints the page count.
param(
    [string]$Docx = (Join-Path $PSScriptRoot "ICCNOVA2027_Developmentally_Adaptive_MAS.docx"),
    [string]$Pdf  = (Join-Path $PSScriptRoot "ICCNOVA2027_Developmentally_Adaptive_MAS.pdf")
)
$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($Docx, $false, $false)
    $count = 0
    foreach ($p in @($doc.Paragraphs)) {
        if ($p.Style.NameLocal -ne "equation") { continue }
        $r = $p.Range
        $text = $r.Text
        $first = $text.IndexOf("`t")
        $last = $text.LastIndexOf("`t")
        if ($first -lt 0 -or $last -le $first) { continue }
        $number = $text.Substring($last + 1).TrimEnd("`r", "`a")
        $eq = $doc.Range($r.Start + $first + 1, $r.Start + $last)
        $null = $eq.Text
        $m = $doc.OMaths.Add($eq)
        $m.OMaths.Item(1).BuildUp()
        # Word's build-up has been seen to swallow the "<TAB>(n)" that follows a math zone: verify it survived.
        $check = $p.Range.Text.TrimEnd("`r", "`a")
        if (-not $check.EndsWith("`t$number")) { throw "equation number lost: $number" }
        $count++
    }
    $doc.Repaginate()
    $pages = $doc.ComputeStatistics(2)
    $doc.Save()
    $doc.ExportAsFixedFormat($Pdf, 17)
    Write-Output "equations=$count pages=$pages"
    $doc.Close($false)
}
finally {
    foreach ($d in @($word.Documents)) { $d.Close($false) }
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
