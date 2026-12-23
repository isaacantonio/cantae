# Gera web/cantae.ico (icone dos atalhos) a partir do mesmo desenho de web/favicon.svg.
# Uso: powershell -NoProfile -ExecutionPolicy Bypass -File tools\make-icon.ps1
Add-Type -AssemblyName System.Drawing

function New-IconPng([int]$size) {
    $bmp = New-Object System.Drawing.Bitmap $size, $size
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = 'AntiAlias'
    $g.ScaleTransform($size / 64, $size / 64)

    function Round-Rect($x, $y, $w, $h, $r) {
        $p = New-Object System.Drawing.Drawing2D.GraphicsPath
        $d = 2 * $r
        $p.AddArc($x, $y, $d, $d, 180, 90)
        $p.AddArc($x + $w - $d, $y, $d, $d, 270, 90)
        $p.AddArc($x + $w - $d, $y + $h - $d, $d, $d, 0, 90)
        $p.AddArc($x, $y + $h - $d, $d, $d, 90, 90)
        $p.CloseFigure()
        $p
    }

    $coral = New-Object System.Drawing.SolidBrush ([System.Drawing.ColorTranslator]::FromHtml('#D85B3E'))
    $cream = [System.Drawing.ColorTranslator]::FromHtml('#F5EBDD')
    $creamBrush = New-Object System.Drawing.SolidBrush $cream
    $gold = New-Object System.Drawing.SolidBrush ([System.Drawing.ColorTranslator]::FromHtml('#E8B94F'))
    $pen = New-Object System.Drawing.Pen $cream, 4
    $pen.StartCap = 'Round'; $pen.EndCap = 'Round'

    $g.FillPath($coral, (Round-Rect 0 0 64 64 16))       # fundo
    $g.FillPath($creamBrush, (Round-Rect 25 12 14 26 7)) # corpo do microfone
    $g.DrawArc($pen, 18, 17, 28, 28, 0, 180)             # suporte em U
    $g.DrawLine($pen, 32, 45, 32, 53)                    # haste
    $g.DrawLine($pen, 24, 53, 40, 53)                    # base
    $g.FillEllipse($gold, 42, 10, 12, 12)                # bolinha dourada

    $g.Dispose()
    $ms = New-Object System.IO.MemoryStream
    $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
    $bmp.Dispose()
    , $ms.ToArray()
}

$sizes = 16, 24, 32, 48, 64, 128, 256
$pngs = $sizes | ForEach-Object { , (New-IconPng $_) }

$out = Join-Path (Split-Path $PSScriptRoot -Parent) 'web\cantae.ico'
$fs = [System.IO.File]::Create($out)
$w = New-Object System.IO.BinaryWriter $fs
$w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$sizes.Count)
$offset = 6 + 16 * $sizes.Count
for ($i = 0; $i -lt $sizes.Count; $i++) {
    $s = $sizes[$i]; $len = $pngs[$i].Length
    $w.Write([byte]($s % 256)); $w.Write([byte]($s % 256)) # 256 vira 0, como pede o formato
    $w.Write([byte]0); $w.Write([byte]0)
    $w.Write([uint16]1); $w.Write([uint16]32)
    $w.Write([uint32]$len); $w.Write([uint32]$offset)
    $offset += $len
}
foreach ($p in $pngs) { $w.Write($p) }
$w.Close()
"Icone gerado: $out"
