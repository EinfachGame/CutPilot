![Cut Pilot](bilder/cut-pilot.png)

# Cut Pilot

**Your AI video editor for Claude Code.** Turns raw recordings into long-form videos and Shorts, with smart cuts, zooms, effects, captions, 3D models and ElevenLabs voice support. The guide below and the plugin itself speak German.

```
/plugin marketplace add EinfachGame/CutPilot
/plugin install cut-pilot@einfachgame
```

It also comes as a desktop app with timeline and chat: run `/cut-pilot:programm`.

---

![Das Programm: Vorschau, Timeline und Chat](bilder/programm.png)

*Beispiel mit dem freien Spiel SuperTuxKart.*

Ein Plugin für Claude Code. Du nennst eine Videodatei und sagst, was daraus werden soll. Claude sieht sich das Material an, schneidet es mit FFmpeg auf deinem Rechner und kontrolliert das Ergebnis.

## Das Programm

`/cut-pilot:programm` öffnet Cut Pilot als eigenes Fenster und legt auf Wunsch ein Symbol auf den Schreibtisch.

1. Video hineinziehen, Format wählen und schreiben, was Claude daraus machen soll. Oder ohne Auftrag gleich selbst schneiden.
2. In der Timeline kürzen, teilen, verschieben und löschen. Texte, 3D-Schrift, Bilder, Töne und Musik liegen auf eigenen Spuren.
3. Etwas anklicken und rechts sagen, wie es anders werden soll. Rückgängig geht immer, auch bei Claude.
4. **Genaue Vorschau** zeigt alle Effekte, **Exportieren** legt das fertige Video in `Videos/Cut Pilot`.

Tasten: Leertaste spielt ab, `S` teilt, `Entf` löscht, `Strg+Z` macht rückgängig, Pfeile gehen Bild für Bild.

Das Programm benutzt dein angemeldetes Claude Code. Aufträge zählen zu den Nutzungsgrenzen deines Claude-Abos, ein API-Schlüssel ist nicht nötig. Schneiden von Hand kostet nichts. Es läuft nur auf deinem Rechner und braucht Microsoft Edge oder Google Chrome.

## Was es kann

- Langvideos, hochkante Shorts und quadratische Videos
- Rohschnitt ohne Pausen und Ähms, Versprecher und doppelte Anläufe finden, Szenenwechsel, Schnitte auf den Beat
- OBS-Aufnahmen mit getrennten Tonspuren: Mikrofon erkennen, mit dem Spiel mischen, Spiel unter der Stimme leiser
- Hören: Lachen, Schreie, Knalle und Musik erkennen, prüfen ob im fertigen Video jedes Wort zu verstehen ist
- Objekte verfolgen: Ausschnitt, Kamera, Verpixelung oder Text folgen automatisch
- Minikarte, Leben oder Platzierung im Hochformat als kleine Ausschnitte mitlaufen lassen
- Personen ohne Greenscreen freistellen, auch mit Text dahinter
- Seite zum Ansehen und Anmerken des Schnitts
- Timing-Feinschliff: Pausen nach Satzart, Lacher ausspielen, Luft vor der Pointe, Schnitte auf die Musik, Text und Zoom genau auf ein Wort
- 3D: eigene Modelle (STL, 3MF, OBJ, GLB, mit Blender auch BLEND und FBX), 3D-Schrift, Münzen und Würfel animiert im Bild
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

Nicht möglich: Spielfiguren freistellen, 3D-Modelle in eine bewegte Kamera einrechnen, Retusche.

## Installieren

**1. Python und FFmpeg.** Unter Windows die Eingabeaufforderung öffnen (Windows-Taste, `cmd` tippen, Enter) und nacheinander eingeben:

```
winget install Python.Python.3.12
winget install Gyan.FFmpeg
```

Auf dem Mac mit Homebrew: `brew install python ffmpeg`. Danach das Fenster schließen und neu öffnen.

**2. Plugin.** In Claude Code nacheinander eingeben:

```
/plugin marketplace add EinfachGame/CutPilot
/plugin install cut-pilot@einfachgame
```

Statt des Namens geht auch der ganze Link: `/plugin marketplace add https://github.com/EinfachGame/CutPilot`.

Liegt das Plugin als Datei `cut-pilot.plugin` vor, geht es auch ohne GitHub: Datei in `cut-pilot.zip` umbenennen, in einen Ordner entpacken und statt der ersten Zeile diesen Ordner angeben, z. B. `/plugin marketplace add C:\Plugins\cut-pilot`.

**3. Einrichten.** Claude Code neu starten, dann:

```
/cut-pilot:einrichten
```

Das prüft Python und FFmpeg und richtet auf Wunsch die Spracherkennung ein. Für ElevenLabs `/mcp` öffnen und beim Eintrag `elevenlabs` anmelden.

## Benutzen

```
/cut-pilot:shorts C:\Videos\aufnahme.mp4 3
/cut-pilot:langvideo C:\Videos\aufnahme.mp4 etwa 10 Minuten
/cut-pilot:schneiden Zoom bei 1:23 auf die Facecam und Text "WAS?!" dazu
/cut-pilot:elevenlabs Soundeffekt bei jedem Zoom
/cut-pilot:montage C:\Videos\aufnahme.mp4 C:\Musik\lied.mp3
/cut-pilot:modelle-3d "SIEG!" bei 1:23 von oben ins Bild fallen lassen
/cut-pilot:thumbnail C:\Videos\aufnahme.mp4
/cut-pilot:automatik D:\Aufnahmen shorts 3
/cut-pilot:stil Zooms nur auf Reaktionen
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
| `programm/` | das Fenster, Schriften Unbounded und Figtree (SIL Open Font License) |
| `scripts/` | das Schnittprogramm in Python |
| `tests/` | Selbsttest: `python3 tests/test_alles.py` |
| `modelle/` | Gesichtserkennung YuNet (MIT) und Verfolgung VitTrack (Apache 2.0), Lizenzen liegen daneben |
| `.mcp.json` | Zugang zu ElevenLabs |
