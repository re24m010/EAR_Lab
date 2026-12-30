# Erzeugt praesentation\mrpt_icp_cafe1-1.pptx (5 Folien, Deutsch) mit dem installierten PowerPoint.
# Stil wie Raffaels slides/build_slides.py, damit sich die Folien in die Gruppenpraesentation einfuegen lassen.
# Vorher: python src\cafe_abbildungen.py
# Aufruf: powershell -NoProfile -ExecutionPolicy Bypass -File src\cafe_folien.ps1 [-Vorschau <Ordner>]
param([string]$Vorschau = '')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$abb = Join-Path $root 'praesentation'
$ziel = Join-Path $abb 'mrpt_icp_cafe1-1.pptx'
function Get-Farbe([string]$h) { [Convert]::ToInt32($h.Substring(0,2),16) + 256*[Convert]::ToInt32($h.Substring(2,2),16) + 65536*[Convert]::ToInt32($h.Substring(4,2),16) }
$INK = Get-Farbe '14323C'; $TEAL = Get-Farbe '0F7F86'; $ORANGE = Get-Farbe 'C8560F'; $MUTE = Get-Farbe '5A6B70'; $PALE = Get-Farbe 'E8F3F3'; $WEISS = Get-Farbe 'FFFFFF'

$vorher = @(Get-Process POWERPNT -ErrorAction SilentlyContinue).Count
$app = New-Object -ComObject PowerPoint.Application
$pres = $app.Presentations.Add(0)
try {
    $pres.PageSetup.SlideWidth = 960; $pres.PageSetup.SlideHeight = 540
    $fs = $pres.SlideMaster.Theme.ThemeFontScheme
    $fs.MajorFont.Item(1).Name = 'Calibri'; $fs.MinorFont.Item(1).Name = 'Calibri'
    $cs = $pres.SlideMaster.Theme.ThemeColorScheme
    $cs.Colors(1).RGB = $INK; $cs.Colors(3).RGB = $INK; $cs.Colors(5).RGB = $TEAL; $cs.Colors(6).RGB = $ORANGE
    $lay = $null
    foreach ($l in $pres.SlideMaster.CustomLayouts) { if ($l.Shapes.Placeholders.Count -ge 1 -and $l.Index -eq 6) { $lay = $l } }
    $t = $lay.Shapes.Title
    $t.Left = 43; $t.Top = 26; $t.Width = 871; $t.Height = 66
    $t.TextFrame.TextRange.Font.Size = 32; $t.TextFrame.TextRange.Font.Bold = -1; $t.TextFrame.TextRange.Font.Color.RGB = $INK
    $t.TextFrame.MarginLeft = 0; $t.TextFrame.VerticalAnchor = 3; $t.TextFrame2.AutoSize = 0

    function New-Folie([string]$titel, [string]$notiz) {
        $s = $pres.Slides.AddSlide($pres.Slides.Count + 1, $lay)
        $s.Shapes.Title.TextFrame.TextRange.Text = $titel
        $s.HeadersFooters.SlideNumber.Visible = -1
        $s.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text = $notiz
        $s
    }
    # Text mit **fett**-Auszeichnung; Absaetze durch `r getrennt
    function Add-Text($s, $x, $y, $w, $h, [string]$text, $groesse = 18, $farbe = $INK, $fuellung = $null, $ausr = 1, $anker = 0) {
        if ($null -eq $fuellung) { $b = $s.Shapes.AddTextbox(1, $x, $y, $w, $h) } else {
            $b = $s.Shapes.AddShape(5, $x, $y, $w, $h); $b.Fill.ForeColor.RGB = $fuellung; $b.Line.Visible = 0
            $b.Adjustments.Item(1) = [Math]::Min(0.5, 6.5 / [Math]::Min($w, $h)) }
        $f = $b.TextFrame; $f.WordWrap = -1; $f.AutoSize = 0; $b.Height = $h
        if ($null -eq $fuellung) { $f.MarginLeft = 0; $f.MarginRight = 0 } else { $f.MarginLeft = 13; $f.MarginRight = 13 }
        if ($anker -eq 0) { if ($null -eq $fuellung) { $anker = 1 } else { $anker = 3 } }
        $f.VerticalAnchor = $anker
        $r = $f.TextRange; $r.Text = $text -replace '\*\*', ''
        $r.Font.Size = $groesse; $r.Font.Color.RGB = $farbe; $r.ParagraphFormat.Alignment = $ausr; $r.ParagraphFormat.SpaceAfter = 6
        $pos = 1; $fett = $false
        foreach ($teil in ($text -split '\*\*')) {
            if ($fett -and $teil.Length) { $r.Characters($pos, $teil.Length).Font.Bold = -1 }
            $pos += $teil.Length; $fett = -not $fett }
        $b
    }
    function Add-Bild($s, [string]$datei, $x, $y, $w, $h, [string]$alt) {
        $p = $s.Shapes.AddPicture((Join-Path $abb $datei), 0, -1, $x, $y); $p.LockAspectRatio = -1
        $k = [Math]::Min($w / $p.Width, $h / $p.Height); $p.Width = $p.Width * $k
        $p.Left = $x + ($w - $p.Width) / 2; $p.Top = $y + ($h - $p.Height) / 2; $p.AlternativeText = $alt
    }
    function Add-Tabelle($s, $zeilen, $x, $y, $breiten, $hoehe, $groesse, $hervor = -1) {
        $sum = ($breiten | Measure-Object -Sum).Sum
        $T = $s.Shapes.AddTable($zeilen.Count, $breiten.Count, $x, $y, $sum, $hoehe * $zeilen.Count).Table
        for ($j = 0; $j -lt $breiten.Count; $j++) { $T.Columns($j + 1).Width = $breiten[$j] }
        for ($i = 0; $i -lt $zeilen.Count; $i++) { for ($j = 0; $j -lt $breiten.Count; $j++) {
            $c = $T.Cell($i + 1, $j + 1); $r = $c.Shape.TextFrame.TextRange; $r.Text = $zeilen[$i][$j]
            $r.Font.Size = $groesse; $r.Font.Bold = $(if ($i -eq 0 -or $j -eq 0 -or $i -eq $hervor) { -1 } else { 0 })
            $r.Font.Color.RGB = $(if ($i -eq 0) { $WEISS } else { $INK }); $c.Shape.TextFrame.VerticalAnchor = 3
            $r.ParagraphFormat.Alignment = $(if ($j -eq 0) { 1 } else { 3 })
            $c.Shape.Fill.Solid(); $c.Shape.Fill.ForeColor.RGB = $(if ($i -eq 0) { $INK } elseif ($i -eq $hervor) { Get-Farbe 'BFE3D3' } elseif ($i % 2) { $PALE } else { $WEISS }) }
            $T.Rows($i + 1).Height = $hoehe }
    }

    # 1 ------------------------------------------------------------
    $s = New-Folie 'MRPT ICP korrigiert die Radodometrie mit dem Laser' ("Die Radodometrie liefert den Startwert, der Laser korrigiert ihn. (50 s)`r" +
        "Alle 20 Zentimeter oder 5 Grad sucht ICP zu jedem f$([char]0xFC)nften Scanpunkt den n$([char]0xE4)chsten Kartenpunkt und verschiebt den Scan, bis die Abst$([char]0xE4)nde klein sind.`r" +
        "Alle 1,2 Meter kommt ein Scan in die Karte, insgesamt 26.`r" +
        "Wichtig: Es gibt keine Loop Closure. Der R$([char]0xFC)ckweg profitiert nur davon, dass er gegen dieselbe Karte ausgerichtet wird.`r" +
        "Wir nutzen die offizielle Beispielkonfiguration, erg$([char]0xE4)nzt um ein Grid mit 5 cm. Drei Wiederholungen waren bitgleich.")
    $kasten = @(@('Radodometrie', 'Startwert, 20 Hz'), @('Laserscan', '180° mit 40 Hz'), @('ICP', 'alle 0,2 m oder 5°'), @('Karte', 'alle 1,2 m oder 45°'))
    $sh = @(); for ($i = 0; $i -lt 4; $i++) { $sh += Add-Text $s (43 + $i * 226) 128 193 100 ("**" + $kasten[$i][0] + "**`r" + $kasten[$i][1]) 16 $INK $PALE 2
        $sh[$i].TextFrame.TextRange.Paragraphs(1).Font.Size = 22 }
    for ($i = 0; $i -lt 3; $i++) { $c = $s.Shapes.AddConnector(1, 0, 0, 10, 10); $c.ConnectorFormat.BeginConnect($sh[$i], 4); $c.ConnectorFormat.EndConnect($sh[$i + 1], 2)
        $c.Line.ForeColor.RGB = $TEAL; $c.Line.Weight = 2.25; $c.Line.EndArrowheadStyle = 2 }
    $null = Add-Text $s 43 262 871 110 ("**Prinzip:** Jedem Scanpunkt wird der nächste Kartenpunkt zugeordnet. Der Scan wird verschoben und gedreht, bis die Abstände minimal sind.`r" +
        "**Keine Loop Closure:** Frühere Posen werden nicht nachträglich korrigiert.") 20
    $zahlen = @(@('2 277', 'Scans, jeder mit Pose'), @('176', 'ICP-Korrekturen'), @('0,2 ms', 'Rechenzeit je Scan (Mittel)'), @('3', 'Läufe, bitgleich'))
    for ($i = 0; $i -lt 4; $i++) { $b = Add-Text $s (43 + $i * 226) 392 205 58 $zahlen[$i][0] 40 $TEAL; $b.TextFrame.TextRange.Font.Bold = -1
        $null = Add-Text $s (43 + $i * 226) 446 205 34 $zahlen[$i][1] 15 $MUTE }

    # 2 ------------------------------------------------------------
    $s = New-Folie 'MRPT ICP halbiert den Fehler der Radodometrie' ("Die gr$([char]0xFC)ne Bahn liegt fast auf der grauen Ground Truth. (60 s)`r" +
        "ATE 6,3 cm gegen$([char]0xFC)ber 12 cm bei der Radodometrie und 53 cm bei RTAB-Map. Mit korrigierter Tiefe kommt RTAB-Map auf 15 cm.`r" +
        "Der gr$([char]0xF6)$([char]0xDF)te Einzelfehler von MRPT ICP betr$([char]0xE4)gt 16,5 cm; er liegt genau an einem Sprung der Ground Truth. In den ersten 10 Sekunden ist die ATE 1,7 cm.`r" +
        "Vorsicht beim Vergleich: MRPT darf die Radodometrie nutzen, RTAB-Map nicht. Und die Ground Truth kommt aus demselben Laser, siehe letzte Folie.")
    Add-Bild $s 'abb_trajektorien.png' 36 112 500 290 'Trajektorien von MRPT ICP, Radodometrie und RTAB-Map über der Ground Truth'
    Add-Tabelle $s @(@('Verfahren', 'ATE (m)', 'RPE (m)', 'Maßstab'), @('MRPT ICP', '0,063', '0,034', '0,99'), @('Radodometrie', '0,120', '0,049', '1,01'),
        @('RTAB-Map, Tiefe korr.', '0,151', '0,038', '1,03'), @('RTAB-Map', '0,530', '0,078', '1,15')) 556 128 @(152, 68, 68, 70) 42 15 1
    $null = Add-Text $s 556 350 358 48 'RPE je 1 s. Maßstab über 1: Bahn zu kurz geschätzt.' 14 $MUTE
    $null = Add-Text $s 43 424 871 62 '**Beachten:** MRPT nutzt die Radodometrie als Startwert, RTAB-Map nicht. Der Abstand zeigt also nicht nur Laser gegen Kamera.' 18 $INK $PALE

    # 3 ------------------------------------------------------------
    $s = New-Folie 'Die Laserkarte stützt den Befund zur Tiefenkamera' ("Schwarz ist unsere Laserkarte, orange die Referenz aus der Tiefenkamera. (60 s)`r" +
        "Gegen die Referenz mit Originaltiefe erreichen wir F1 0,53, gegen die mit korrigierter Tiefe 0,74.`r" +
        "Der Laser ist ein anderer Sensor als die Kamera. Dass er besser zur korrigierten Tiefe passt, st$([char]0xFC)tzt Raffaels Befund.`r" +
        "Ganz unabh$([char]0xE4)ngig ist das nicht: Auch die Referenz nutzt Ground-Truth-Posen, und die kommen aus dem Laser.`r" +
        "Bewertet wird nur, was die Kamera sehen konnte. Die grauen Zellen z$([char]0xE4)hlen nicht mit.")
    Add-Bild $s 'abb_karte.png' 36 104 500 384 'Laserkarte über der Referenzkarte mit korrigierter Tiefe'
    Add-Tabelle $s @(@('F1 gegen Kameratiefe', 'Original', 'Korrigiert'), @('MRPT ICP', '0,53', '0,74'), @('RTAB-Map', '0,42', '0,34'), @('RTAB-Map, Tiefe korr.', '0,59', '0,57')) 556 128 @(158, 98, 102) 42 15 1
    $null = Add-Text $s 556 304 358 30 'Zufallsniveau MRPT ICP: 0,18 und 0,20' 14 $MUTE
    $null = Add-Text $s 556 346 358 140 ("**Lesart:** Ein zweiter Sensor passt besser zur korrigierten als zur originalen Tiefe.`r**Grenze:** Beide Referenzen nutzen Posen aus der laserbasierten Ground Truth.") 17 $INK $PALE

    # 4 ------------------------------------------------------------
    $s = New-Folie 'Acht von zehn Änderungen bleiben unter 7 cm Fehler' ("Wir haben je Lauf genau einen Parameter ge$([char]0xE4)ndert, jeweils zwei Wiederholungen. (50 s)`r" +
        "Zwei $([char]0xC4)nderungen verdoppeln den Fehler: zu h$([char]0xE4)ufiges ICP und eine zu enge Zuordnung. Warum, haben wir nicht untersucht.`r" +
        "Die $([char]0xFC)brigen acht liegen zwischen 4,7 und 6,0 cm. Das ist ein Unterschied von gut einem Zentimeter, bei einer Ground Truth, die selbst rund 3 cm ungenau ist.`r" +
        "Deshalb behaupten wir keine bessere Einstellung und geben die Baseline ab.")
    Add-Bild $s 'abb_parameterstudie.png' 36 104 560 384 'Balkendiagramm: ATE der Baseline und der zehn Varianten'
    $null = Add-Text $s 622 128 292 165 ("**Zwei Änderungen schaden**`rICP zu oft oder Zuordnung zu eng: Der Fehler steigt auf das Niveau der Radodometrie.") 18 $INK $PALE
    $null = Add-Text $s 622 311 292 165 ("**Kein Sieger bei den übrigen**`rDie Unterschiede sind kleiner als der Fehler der Ground Truth (rund 3 cm). Abgegeben wird die Baseline.") 18 $INK $PALE

    # 5 ------------------------------------------------------------
    $s = New-Folie 'Grenzen: Die Ground Truth stammt aus demselben Laser' ("Unser gr$([char]0xF6)$([char]0xDF)ter Vorbehalt: Die Ground Truth wurde mit einem Hector-Verfahren aus Laserdaten desselben Roboters berechnet. (60 s)`r" +
        "Fehler, die beide Laserverfahren gemeinsam machen, sehen wir nicht. Laserverfahren sind dadurch im Vorteil.`r" +
        "Der Datensatz nennt als Bezugspunkt die Robotermitte. Unsere Tests sprechen f$([char]0xFC)r den Laser. Mit der Robotermitte w$([char]0xE4)re unsere ATE 20,8 statt 6,3 cm. RTAB-Map l$([char]0xE4)ge bei 58,6 cm.`r" +
        "Zum Sichtwinkel: Das Paper nennt 270 Grad, in der Bag sind nur 720 Strahlen, also 180 Grad nach vorne. Auf dem R$([char]0xFC)ckweg blickt der Laser in fast die Gegenrichtung, die Sichtbereiche $([char]0xFC)berlappen also nur teilweise.")
    Add-Bild $s 'abb_sichtwinkel.png' 43 112 330 300 'Sichtwinkel: Laser in der Bag 180 Grad, im Paper 270 Grad, Kamera 69 Grad'
    $null = Add-Text $s 43 420 330 66 'Aufgezeichnet sind 720 Strahlen von −90° bis +89,75° (Raster 0,25°).' 15 $MUTE $null 2
    $punkte = @("**Keine unabhängige Referenz:** Gemeinsame Laserfehler bleiben unsichtbar. Das begünstigt LiDAR-Verfahren.",
        "**Bezugspunkt erschlossen:** Mit dem Laser als Bezug ist die ATE 0,063 m, mit der angegebenen Robotermitte 0,208 m.",
        "**Begrenzte Genauigkeit:** Die Ground Truth ist laut Datensatzpaper auf rund 3 cm genau.",
        "**Eine Fahrt:** Bitgleiche Läufe zeigen Wiederholbarkeit, keine statistische Sicherheit.")
    for ($i = 0; $i -lt 4; $i++) { $null = Add-Text $s 400 (112 + $i * 95) 514 84 $punkte[$i] 18 $INK $PALE }

    $pres.SaveAs($ziel, 24)
    if ($Vorschau) { $pres.Export($Vorschau, 'PNG', 1280, 720) }
    Write-Output "$ziel : $($pres.Slides.Count) Folien"
} finally {
    $pres.Close()
    if ($vorher -eq 0 -and $app.Presentations.Count -eq 0) { $app.Quit() }
}
