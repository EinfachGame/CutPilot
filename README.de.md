![Cut Pilot](bilder/cut-pilot.gif)

# Cut Pilot

[English](README.md)

**Zieh dein Video rein und sag, was du willst.** Cut Pilot ist ein Videoschnitt-Programm mit Claude darin. Es macht aus langen Aufnahmen fertige YouTube-Videos und Shorts, und es animiert ganz neue Videos auch ohne Aufnahme. Alles läuft auf deinem Rechner.

*Das bewegte Bild oben ist mit Cut Pilot gemacht, ohne Kamera: [mit Ton ansehen](https://github.com/EinfachGame/CutPilot/blob/medien/cut-pilot-trailer.mp4) oder [die Szenen anschauen](beispiele/trailer).*

```
/plugin marketplace add EinfachGame/CutPilot
/plugin install cut-pilot@einfachgame
```

Beides in Claude Code eingeben, danach öffnet `/cut-pilot:programm` das Programm. Ganz von vorn steht es unter [Installieren](#installieren).

## Das Programm

![Vorschau, Timeline, Effekte und Chat](bilder/programm.png)

*Beispiel mit dem freien Spiel SuperTuxKart. Die Antwort von Claude rechts ist für das Bild nachgestellt.*

1. **Video hineinziehen** und schreiben, was Claude daraus machen soll. Oder ohne Auftrag selbst schneiden.
2. **Oder „Neues Video von Claude“ wählen:** Du beschreibst die Idee, Claude schreibt, gestaltet und animiert alles.
3. **Etwas anklicken und sagen,** wie es anders werden soll. Rückgängig geht immer, auch bei Claude.
4. **Exportieren.** Das fertige Video liegt in `Videos/Cut Pilot`.

### Zum Anklicken

![Filter und Effekte](bilder/effekte.jpg)

*Alle 94 Filter und Effekte am selben Bild, echt gerechnet.*

| Bereich | Inhalt |
|---|---|
| Szenen | 12 animierte Vorlagen: Titel, Kapitel, Countdown, Rangliste, Balken, Duell, Schritte, Zitat, Abspann, Bauchbinde, Abo-Hinweis, Teilchen wie Konfetti und Schnee |
| Effekte | 30 Filter und 64 Effekte, jede Kachel zeigt dein eigenes Bild |
| Übergänge | 36, für einen Schnitt oder überall |
| Bewegung | 20 Kamerafahrten und 10 Tempo-Kurven |
| Text | 28 Textvorlagen, 10 Untertitel-Stile |
| Ton | 30 eingebaute Sounds, 6 Arten Musik, dazu die Soundbibliothek mit ElevenLabs |
| 3D | 3D-Schrift und eigene Modelle |

### Tasten

| Taste | Wirkung |
|---|---|
| Leertaste | abspielen |
| `S` | Clip teilen |
| `Q` / `W` | alles links oder rechts vom Abspielkopf im Clip wegschneiden |
| `F` | Standbild einsetzen |
| `Z` | Kasten im Bild ziehen, dorthin wird gezoomt |
| `Entf`, `Strg+Z`, `Strg+D` | löschen, rückgängig, verdoppeln |
| Pfeile | Bild für Bild, mit Umschalt eine Sekunde |

## Was es kostet

| | |
|---|---|
| Schneiden von Hand, Effekte, Szenen, eigene Musik | nichts |
| Claude mit deinem Claude-Abo | zählt zu den Nutzungsgrenzen des Abos |
| Claude mit eigenem API-Schlüssel | wird bei Anthropic abgerechnet. Das Programm zeigt nach jedem Auftrag die ungefähren Kosten und hält beim eingestellten Limit an |
| Lokale KI über Ollama oder LM Studio | nichts, sie läuft auf deinem Rechner. Sie macht mehr Fehler als Claude und braucht eine starke Grafikkarte |
| ElevenLabs | Credits von deinem ElevenLabs-Konto, für jeden erzeugten Ton |

Zwischen Abo, Schlüssel und lokaler KI wechselst du unter **Einstellungen**. Damit wenig Nutzungslimit draufgeht, macht dein Rechner die Vorarbeit (Sprache, Geräusche, Spielmomente, Facecam) und Claude bekommt nur eine kurze Zusammenfassung. „Sparsam“ nimmt Sonnet, „Gründlich“ nimmt Opus.

**Lokale KI einrichten:** [Ollama](https://ollama.com) installieren, ein Modell mit „tools“ laden, zum Beispiel `ollama pull qwen3.5`, in Ollama die Kontextlänge auf 64k stellen und im Programm „Lokale KI“ wählen.

 In allen Fällen muss [Claude Code](https://claude.com/claude-code) installiert sein, es führt die Aufträge aus. Schlüssel bleiben auf deinem Rechner, unter Windows für dein Benutzerkonto verschlüsselt.

### ElevenLabs-Sounds: was du darfst

Mit eigenem Schlüssel suchst du im Bereich Ton aus Vorschlägen aus oder beschreibst einen Sound, ein Musikstück oder einen Sprechertext. In deinen Videos darfst du die Ergebnisse benutzen. Einzeln oder als Sammlung weitergeben darfst du sie nicht, deshalb liegen hier auch keine. Im kostenlosen Tarif sind Videos ausgeschlossen, mit denen Geld verdient wird, und ElevenLabs muss im Titel stehen. Es gelten die [Bedingungen von ElevenLabs](https://elevenlabs.io/creative-terms).

## Alles, was es kann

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
- 56 Bildeffekte als Bausteine, daraus 30 fertige Filter und 64 fertige Effekte, 36 Übergänge, Farb-Looks, Bereiche verdecken
- Bild-im-Bild, Greenscreen, Fotos, Texte mit Animation, Pfeile, Kreise, Zähler, Fortschrittsbalken
- Untertitel mit Wortzeiten, hervorgehobenen Wörtern und Animation, dazu eine `.srt`-Datei und Kapitel für YouTube
- 30 eingebaute Soundeffekte und sechs Arten eigener Musik, eigene Sounds, Sprecherstimmen, Musik, Ton-Effekte, gleichmäßige Lautstärke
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
/cut-pilot:videos-erzeugen Kurzes Video über die fünf besten Karts, 40 Sekunden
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
| `programm/` | das Fenster, Szenen-Vorlagen, fertige Effekte, Schriften Unbounded und Figtree (SIL Open Font License) |
| `scripts/` | das Schnittprogramm in Python |
| `beispiele/trailer/` | die Szenen des Vorstellungsvideos zum Abgucken |
| `bilder/logo/` | Logo als SVG und PNG |
| `tests/` | Selbsttest: `python3 tests/test_alles.py` |
| `modelle/` | Gesichtserkennung YuNet (MIT) und Verfolgung VitTrack (Apache 2.0), Lizenzen liegen daneben |
| `.mcp.json` | Zugang zu ElevenLabs |

## Lizenz

Cut Pilot ist kostenlos unter der [MIT-Lizenz](LICENSE): benutzen, verändern und weitergeben ist erlaubt, der Urheberhinweis muss dabei bleiben. Schriften und die Modelle in `modelle/` haben ihre eigenen Lizenzen. Die Beispielbilder zeigen das freie Spiel SuperTuxKart und gehören dessen Machern.
