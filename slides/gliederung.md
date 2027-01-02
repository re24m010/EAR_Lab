# Gliederung der Präsentation (ca. 10 min, 11 Folien und 1 Reservefolie)

Automatisch erzeugt von `slides/build_slides.py`; Zeiten stehen in den Notizen. Orange Felder und eckige Klammern sind Platzhalter für das Team.

## 1. Visuelles und LiDAR-basiertes SLAM im Innenraum
**Inhalt:** Titel, Namen, Betreuer.  
**Abbildung:** Szenenbild aus cafe1-1

**Sprechernotizen:**

> Begrüßung, Namen, Aufteilung. (20 s)  
> Wir vergleichen vier SLAM-Verfahren auf derselben Fahrt durch ein Café. Zwei nutzen eine Tiefenkamera, zwei einen Laserscanner. Wir zeigen, wer wie genau ist, und vor allem warum.  

## 2. Reicht eine Kamera, oder braucht der Roboter einen Laser?
**Inhalt:** Fragestellung: Wie genau sind die Verfahren? Woher kommen die Fehler? Datensatz in vier Zahlen.  
**Abbildung:** Szenenbilder

**Sprechernotizen:**

> Zwei Fragen: Wie genau sind vier Verfahren auf derselben Fahrt, und woher kommen die Fehler? (50 s)  
> Die Sequenz ist knapp eine Minute lang: hin, wenden, zurück. Schwierig sind Gegenlicht, Bewegungsunschärfe beim Drehen und sitzende Personen.  
> Die Ground Truth kommt aus LiDAR-SLAM und ist eben. Deshalb bewerten wir in 2D.  

## 3. Vier Verfahren decken zwei Sensoren und drei Prinzipien ab
**Inhalt:** Tabelle: Sensor, Front-End, Back-End, warum gewählt.  
**Abbildung:** Tabelle

**Sprechernotizen:**

> Je Verfahren ein Satz von der Person, die es umgesetzt hat. (60 s)  
> RTAB-Map und Open3D nutzen Farbe und Tiefe. RTAB-Map vergleicht einzelne auffällige Punkte, Open3D das ganze Bild. ICP und RBPF nutzen den 2D-Laser.  
> Wichtig für später: Nur ein Posengraph mit echter Loop Closure oder ein Partikelfilter kann alte Fehler nachträglich korrigieren.  
> Verworfen: ORB-SLAM3, weil es keine dichte Karte liefert.  

## 4. RTAB-Map: Front-End misst, Back-End gleicht aus
**Inhalt:** Pipeline: Merkmale, PnP, Posengraph, Loop Closure, Karte.  
**Abbildung:** Ablaufdiagramm

**Sprechernotizen:**

> Front-End: bis zu 1000 Ecken je Bild, ORB-Deskriptoren, Abgleich mit einer lokalen Merkmalskarte, Pose mit PnP und RANSAC. (60 s)  
> Der entscheidende Punkt: Die 3D-Punkte kommen aus der gemessenen Tiefe. Ist die Tiefe zu kurz, ist jeder Schritt zu kurz.  
> Back-End: Der Posengraph verteilt den Fehler, aber nur, wenn eine Loop Closure einen Widerspruch liefert. Ohne sie ist der Graph eine Kette und ändert nichts.  

## 5. RTAB-Map unter Windows: sechs Hürden, sechs Lösungen
**Inhalt:** Tabelle Problem/Lösung.  
**Abbildung:** Tabelle

**Sprechernotizen:**

> RTAB-Map wird meist mit ROS unter Linux benutzt. Wir wollten es nativ unter Windows. (60 s)  
> Die ersten drei Punkte sind Build-Probleme. Interessanter sind die letzten drei:  
> Der Absturz kam erst beim Speichern: Windows gibt einem Programm 1 MB Stack, Linux 8 MB. Der Graph-Export ist rekursiv, wir haben 64 MB gesetzt.  
> Die Posen kommen gedreht aus dem Werkzeug. Das fällt in der Form der Bahn nicht auf, verfälscht aber den RPE.  
> Verlorene Bilder fehlen in der Datenbank. Zählt man falsch, hat eine kaputte Konfiguration scheinbar null Verluste.  

## 6. Open3D: Ganze Bilder ausrichten, Teilstücke zusammensetzen
**Inhalt:** Pipeline von Open3D, Begründung der Wahl, größtes Problem und Lösung.  
**Abbildung:** Ablaufdiagramm

**Sprechernotizen:**

> Open3D vergleicht nicht einzelne Punkte, sondern richtet jedes Bild als Ganzes am vorigen aus, über Farbe und Tiefe. (50 s)  
> Je 100 Bilder werden zu einem Fragment, also einem kleinen 3D-Teilstück. Die Fragmente werden mit farbigem ICP verbunden, der Posengraph gleicht sie aus.  
> Gewählt habe ich es als Gegenstück zu RTAB-Map: gleiche Kamera, anderes Prinzip. Zeigen beide denselben Fehler, spricht das für den Sensor.  
> Das größte Problem war der Bezugspunkt: Die Posen lagen im Kamera-Frame. Erst die vollständige Umrechnung liefert die Bahn des Roboters.  
> Nachteil: Es läuft offline. 23 Minuten Rechenzeit für 57 Sekunden Fahrt, auf einer CPU mit 4 Threads.  

## 7. Gleiche Regeln für alle: ein Auswertungsablauf
**Inhalt:** Drei Schritte: gemeinsamer Bezug, Trajektorie, Karte.  
**Abbildung:** Drei Karten

**Sprechernotizen:**

> Alles läuft mit einem Befehl, für alle vier Verfahren gleich. (50 s)  
> Bezugspunkt: Der Datensatz nennt das Roboterzentrum. Zwei Tests sprechen für den Laser. Das ändert die ATE um einige Zentimeter, die Rangfolge aber nicht.  
> Wir skalieren nicht mit, weil alle Sensoren metrisch messen. Der Maßstab ist für uns eine Diagnose.  
> Bei Karten vergleichen wir mit einem Zufallsniveau, sonst wirken dichte Karten besser, als sie sind.  

## 8. Beide Kameraverfahren schätzen den Weg 9 bis 13 % zu kurz
**Inhalt:** Trajektorien, ATE je Verfahren, Platzhalter für das Team.  
**Abbildung:** figures/folien/trajektorien_full.png

**Sprechernotizen:**

> RTAB-Map und Open3D verlieren kein einziges Bild, trotz Gegenlicht und Personen. (70 s)  
> Die ATE von RTAB-Map ist 0,53 m. Die Form stimmt, aber die Bahn ist zu klein. Ohne Maßstabsfehler blieben nur 0,15 m.  
> Die Radodometrie macht diesen Fehler nicht, also liegt er nicht an der Ground Truth. Ob Verfahren oder Sensor schuld ist, zeigen wir auf Folie 10.  
> Open3D kommt auf 0,37 m und zeigt dasselbe Muster: Die Bahn ist 9 % zu kurz, ohne Maßstabsfehler blieben 0,09 m.  
> [ALI, STEFAN: je ein Satz zum eigenen Ergebnis]  

## 9. Derselbe Ort, anderer Blick: Loop Closure kann nicht greifen
**Inhalt:** Bildpaar vom selben Ort auf Hin- und Rückweg.  
**Abbildung:** slides/media/hinweg.jpg, rueckweg.jpg

**Sprechernotizen:**

> Beide Bilder sind vom selben Punkt, nur 2 cm auseinander. Einmal auf dem Hinweg, einmal auf dem Rückweg. (60 s)  
> Die Kamera sieht nichts Gemeinsames. Bei jedem Wiederbesuch sind es mindestens 122 Grad Unterschied, das Bildfeld hat 69.  
> Ergebnis: null Loop Closures. Schaltet man sie ganz ab, bleibt die ATE gleich.  
> Open3D findet ebenfalls keine: Im ausgewerteten Lauf war der einzige Kandidat falsch und wurde vom Posengraphen verworfen, im Lauf auf dem Laptop gab es gar keinen.  
> Vorsicht bei der Zahl der Loop Closures: Macht man jedes Bild zum Knoten, meldet RTAB-Map 187 Stück. Sie verbinden aber Bilder, die im Median nur 1,2 Sekunden auseinanderliegen. Der Fehler sinkt dadurch nicht.  
> Ein Laser mit großem Sichtwinkel hat hier einen Vorteil. Das ist unsere Hypothese für ICP und RBPF.  

## 10. Die Ursache ist der Sensor: Die Kamera misst zu kurz
**Inhalt:** Tiefenmessung ohne SLAM, Korrektur, Kontrolle auf zweiter Sequenz.  
**Abbildung:** figures/folien/tiefenfehler.png

**Sprechernotizen:**

> Wir haben die Tiefe ohne SLAM geprüft: Bildpaare mit bekanntem Abstand aus der Radodometrie, Punkte triangulieren, mit der Kamera vergleichen. (80 s)  
> Ab zweieinhalb Metern ist die wahre Entfernung 10 bis 13 Prozent größer als die gemessene. Das entspricht nur einem halben Pixel Disparität.  
> Mit einem einzigen Korrekturwert sinkt die ATE von 0,53 auf 0,15 m.  
> Einwand: Der Wert kommt aus derselben Fahrt. Deshalb die Kontrolle auf cafe1-2 mit demselben Wert: 0,48 auf 0,16 m.  
> Open3D bestätigt das mit einem anderen Verfahren: 0,37 auf 0,11 m. Gleiche Kamera und gleicher Korrekturwert, also eine Stütze, aber kein unabhängiger Beweis.  
> Ehrlich dazusagen: Das Modell ist eine Näherung, und eine andere Studie fand bei der D435 eher zu große Werte. Der Fehler gilt also für dieses Gerät.  

## 11. Fazit: Erst den Sensor prüfen, dann das Verfahren
**Inhalt:** Karte, drei Kernaussagen, Platzhalter für Kamera gegen LiDAR, Ausblick.  
**Abbildung:** figures/folien/karte_overlay_raffael_rtabmap.png, karte_overlay_sameh_open3d.png

**Sprechernotizen:**

> Links die Karten: oben RTAB-Map, unten Open3D, hell die Referenz. Rechts laufen die Wände auseinander, weil die Bahn zu kurz ist. (60 s)  
> F1 ist 0,42 bei einem Zufallsniveau von 0,20. Mit korrigierter Tiefe 0,59.  
> Open3D erreicht 0,49 bei einem Zufallsniveau von 0,25, mit korrigierter Tiefe 0,51. Die Karte ist dichter und trifft deshalb mehr Wände.  
> Erstens: Der Hauptfehler lag im Sensor. Zweitens: Loop Closure hilft nur, wenn man dasselbe sieht. Drittens: Radodometrie ist billig und hält den Maßstab.  
> [TEAM: Fazit Kamera gegen LiDAR ergänzen]  
> Grenzen: eine kurze Fahrt, keine unabhängige Referenzkarte.  

## 12. Reserve: Open3D im Detail
**Inhalt:** Parameterstudie und Sprünge an Fragmentgrenzen, nur für Fragen.  
**Abbildung:** figures/folien/open3d_fragmentspruenge.png

**Sprechernotizen:**

> Nur zeigen, wenn gefragt wird.  
> Abgegeben ist der erste Lauf mit der vorher festgelegten Einstellung. Nur mit Farbe wäre die ATE kleiner. Wir nehmen diese Variante nicht, weil wir sonst die Einstellung nach dem Ergebnis auf derselben Fahrt auswählen würden.  
> An 9 von 17 Fragmentgrenzen springt die Pose stärker als innerhalb der Fragmente, höchstens um 24 cm. Die höhere Rotations-RPE erklären diese Sprünge nicht, die Ursache ist offen.  
> Ist das echtes SLAM? Ja, mit Posengraph und Schleifensuche, aber offline.  
