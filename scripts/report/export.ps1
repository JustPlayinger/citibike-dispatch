# Windows, Python with python-docx and Pillow, Microsoft Word
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '../..')
try {
    python scripts/report/charts.py
    if ($LASTEXITCODE) { throw 'Report data verification or rendering failed' }
    python scripts/report/compose.py
    if ($LASTEXITCODE) { throw 'Word document generation failed' }
    $dir = (Resolve-Path 'build/report').Path
    $word = New-Object -ComObject Word.Application
    try {
        $word.Visible = $false
        $word.DisplayAlerts = 0
        $doc = $word.Documents.Open("$dir\report.docx", $false, $true)
        try {
            $doc.Repaginate()
            $doc.ExportAsFixedFormat("$dir\report.pdf",17,$false,0,0,1,1,0,$true,$true,1)
        } finally { $doc.Close(0) }
    } finally { $word.Quit() }
    Write-Output "Generated $dir\report.docx and $dir\report.pdf"
} finally { Pop-Location }

