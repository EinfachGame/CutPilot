# Videoschnitt

Ein Plugin für Claude Code. Du nennst eine Videodatei und sagst, was daraus werden soll. Claude sieht sich das Material an, schneidet es mit FFmpeg auf deinem Rechner und kontrolliert das Ergebnis.

## Was es kann

- Langvideos, hochkante Shorts und quadratische Videos
- Rohschnitt ohne Pausen und Ähms, Versprecher und doppelte Anläufe finden, Szenenwechsel, Schnitte auf den Beat
- OBS-Aufnahmen mit getrennten Tonspuren: Mikrofon erkennen, mit dem Spiel mischen, Spiel unter der Stimme leiser
- Hören: Lachen, Schreie, Knalle und Musik erkennen, prüfen ob im fertigen Video jedes Wort zu verstehen ist
- Objekte verfolgen: Ausschnitt, Kamera, Verpixelung oder Text folgen automatisch
- Minikarte, Leben oder Platzierung im Hochformat als kleine Ausschnitte mitlaufen lassen
- Personen ohne Greenscreen freistellen, auch mit Text dahinter
- Seite zum Ansehen und Anmerken des Schnitts
- Montagen im Takt der Musik und Thumbnails
- Zahlen im Spiel mitlesen, etwa Platz, Leben oder Kills, und jede Wende finden
- Facecam finden, Siege, Kills und Tode an der Einblendung erkennen, beliebte YouTube-Stellen abfragen
- Sechs fertige Looks (`ruhig`, `gaming`, `kino`, `retro`, `neon`, `sport`) und Effekt-Pakete für Witz, Schreck, Sieg und Niederlage
- Ein Schnitt, mehrere Formate: quer, hochkant, quadratisch
- Prüfung des Schnittplans vor dem Bauen, etwa auf Schnitte mitten im Wort
- Zoom-Fahrten auf Facecam oder Details, Wackeln, Drehen, Zeitlupe, Zeitraffer, Standbild, rückwärts
- 24 Bildeffekte, 36 Übergänge, Farb-Looks, Bereiche verdecken
- Bild-im-Bild, Greenscreen, Fotos, Texte mit Animation, Pfeile, Kreise, Zähler, Fortschrittsbalken
- Untertitel mit Wortzeiten, hervorgehobenen Wörtern und Animation, dazu eine `.srt`-Datei und Kapitel für YouTube
- 14 eingebaute Soundeffekte, eigene Sounds, Sprecherstimmen, Musik, Ton-Effekte, gleichmäßige Lautstärke
- Stimmen, Geräusche und Musik mit ElevenLabs (eigenes Konto, verbraucht Credits)
- Schnitte als XML für Premiere und DaVinci Resolve

Nicht möglich: Spielfiguren freistellen, 3D-Animation, Retusche.

## Installieren

**1. Python und FFmpeg.** Unter Windows die Eingabeaufforderung öffnen (Windows-Taste, `cmd` tippen, Enter) und nacheinander eingeben:

```
winget install Python.Python.3.12
winget install Gyan.FFmpeg
```

Auf dem Mac mit Homebrew: `brew install python ffmpeg`. Danach das Fenster schließen und neu öffnen.

**2. Plugin.** In Claude Code nacheinander eingeben:

```
/plugin marketplace add EinfachGame/videoschnitt
/plugin install videoschnitt@einfachgame
```

Liegt das Plugin als Datei `videoschnitt.plugin` vor, geht es auch ohne GitHub: Datei in `videoschnitt.zip` umbenennen, in einen Ordner entpacken und statt der ersten Zeile diesen Ordner angeben, z. B. `/plugin marketplace add C:\Plugins\videoschnitt`.

**3. Einrichten.** Claude Code neu starten, dann:

```
/videoschnitt:einrichten
```

Das prüft Python und FFmpeg und richtet auf Wunsch die Spracherkennung ein. Für ElevenLabs `/mcp` öffnen und beim Eintrag `elevenlabs` anmelden.

## Benutzen

```
/videoschnitt:shorts C:\Videos\aufnahme.mp4 3
/videoschnitt:langvideo C:\Videos\aufnahme.mp4 etwa 10 Minuten
/videoschnitt:schneiden Zoom bei 1:23 auf die Facecam und Text "WAS?!" dazu
/videoschnitt:elevenlabs Soundeffekt bei jedem Zoom
/videoschnitt:montage C:\Videos\aufnahme.mp4 C:\Musik\lied.mp3
/videoschnitt:thumbnail C:\Videos\aufnahme.mp4
/videoschnitt:automatik D:\Aufnahmen shorts 3
/videoschnitt:stil Zooms nur auf Reaktionen
```

Die Befehle laufen mit Claude Opus 5.6. Das steht als `model` oben in jeder `SKILL.md` und lässt sich dort ändern.

## Gut zu wissen

- Originalvideos werden nie verändert. Arbeitsdateien liegen im Ordner `schnitt` neben dem Video.
- Viele Effekte in Full HD mit 60 Bildern brauchen auf langsamen Rechnern deutlich länger, als das Video dauert. Dafür gibt es die Vorschau und `--schnell` für die Grafikkarte.
- Der Schnitt läuft auf deinem Rechner. Einzelbilder und erkannter Text gehen an Claude, damit es entscheiden kann. An ElevenLabs geht nur, was du dort erzeugen oder erkennen lässt.

## Aufbau

| Ordner | Inhalt |
|---|---|
| `skills/` | Anleitungen für Claude |
| `referenz/` | alle Angaben für Schnittplan und Effekte |
| `looks/` | fertige Stile |
| `scripts/` | das Schnittprogramm in Python |
| `tests/` | Selbsttest: `python3 tests/test_alles.py` |
| `modelle/` | Gesichtserkennung YuNet (MIT) und Verfolgung VitTrack (Apache 2.0), Lizenzen liegen daneben |
| `.mcp.json` | Zugang zu ElevenLabs |
