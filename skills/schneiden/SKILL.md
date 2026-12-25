---
name: schneiden
description: Schneidet Videodateien wie ein Cutter. Verwenden bei "schneide das Video", "mach Zooms auf die Facecam", "füg Effekte, Übergänge, Text oder Musik ein", "ändere den Schnitt" oder wenn unklar ist, ob Langvideo oder Short gewünscht ist.
argument-hint: "[videodatei] [was daraus werden soll]"
model: claude-opus-5-6
allowed-tools: Read Write Edit Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# Video schneiden

Auftrag: $ARGUMENTS

Arbeite wie ein erfahrener Cutter: erst ansehen, dann entscheiden, dann schneiden, dann prüfen. Sprich Deutsch, kurz und ohne Fachbegriffe.

## Werkzeug

Alle Befehle laufen so (auf Windows `python` oder `py` statt `python3`, wenn das nicht geht):

`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" BEFEHL ...`

Vor dem ersten Schnitt einer Sitzung `einrichten` aufrufen. Steht dort nicht `"ready": true`, den Skill `einrichten` befolgen. Gibt es die Datei unter `style_file`, zuerst lesen: Das ist der Stil der Person und geht den Vorgaben hier vor.

| Befehl | Zweck |
|---|---|
| `analyse VIDEO` | Länge, Format, Pausen, laute Momente |
| `text VIDEO --lang de` | Gesprochenes mit Zeiten, Ergebnis in `text.txt` |
| `bilder VIDEO --von 1:00 --bis 2:00 --anzahl 12` | Übersichtsbild, danach mit Read ansehen; `--at` für genaue Zeiten |
| `suche VIDEO "worte"` | Wo wird etwas gesagt |
| `doppelt VIDEO` | Sätze, die neu angesetzt wurden |
| `szenen VIDEO` | Szenenwechsel |
| `rohschnitt VIDEO --nach sprache` | Plan ohne lange Pausen als Startpunkt |
| `takt MUSIK` | Schläge für Schnitte auf den Beat |
| `sync VIDEO1 VIDEO2` | Versatz zweier Aufnahmen vom selben Moment |
| `schneiden PLAN --vorschau` | schnelle kleine Vorschau |
| `schneiden PLAN` | fertiges Video |
| `pruefen PLAN` | Endkontrolle mit Übersichtsbild |
| `standbild VIDEO --at 1:23` | Einzelbild, z. B. fürs Thumbnail |
| `ton VIDEO`, `laden LINK ZIEL` | Ton speichern, Datei von ElevenLabs holen |
| `xml PLAN` | Schnitte an Premiere oder DaVinci Resolve übergeben |

## Nachschlagen

- `${CLAUDE_PLUGIN_ROOT}/referenz/plan.md`: Aufbau des Schnittplans. Vor dem ersten Plan ganz lesen.
- `${CLAUDE_PLUGIN_ROOT}/referenz/effekte.md`: Kamera, Effekte, Übergänge, Ebenen, Texte, Ton. Lesen, sobald mehr als harte Schnitte gebraucht wird.

## Ablauf

1. **Verstehen.** Fehlt die Videodatei oder das Ziel, genau eine Frage stellen. Sonst sinnvoll annehmen und in einem Satz sagen. Hochkant bis 3 Minuten: weiter mit dem Skill `shorts`. Querformat: Skill `langvideo`. Stimme, Soundeffekte oder Musik erzeugen: Skill `elevenlabs`.
2. **Sichten.** `analyse`, dann `text`. Danach nur für Stellen, die in Frage kommen, `bilder` holen. Lange Aufnahmen nicht komplett in Bildern durchgehen, das kostet viel Kontingent. Bei Gameplay ohne Sprache führen laute Momente und Szenenwechsel.
3. **Facecam suchen.** Auf einem Standbild nachsehen, ob es eine gibt und wo. Position als `[x, y, breite, höhe]` von 0 bis 1 merken. Gibt es keine, nie so tun, als gäbe es eine: Dann auf Spielfigur, Gegner, Chat oder Inventar zoomen.
4. **Plan schreiben.** JSON in den Arbeitsordner `schnitt/VIDEONAME/`. Jede Zeit muss aus Text, Analyse oder einem Bild stammen, nie geraten sein.
5. **Vorschau.** `schneiden PLAN --vorschau`, dann `bilder` von der Vorschau an allen Zooms, Texten und Effekten. Sitzt ein Zoom daneben oder verdeckt ein Text Wichtiges, Plan ändern.
6. **Fertig bauen** mit `schneiden PLAN`, dann `pruefen PLAN` und das Übersichtsbild ansehen. Gemeldete Probleme beheben. Absichtliches Schwarz ist kein Fehler.
7. **Übergeben.** Dateipfad, Länge und in zwei, drei Sätzen, was geschnitten wurde. Offen sagen, was nicht geprüft werden konnte: Du siehst Bilder und liest Text, hörst den Ton aber nicht.

Lange Videos brauchen lange. `schneiden` über einer Minute Ergebnis im Hintergrund starten und warten, nicht doppelt starten.

## Änderungswünsche

Nur das ändern, was gesagt wurde, im selben Plan. Vor größeren Umbauten den Plan kopieren (`plan-v2.json`) und `output` umbenennen, damit die alte Fassung bleibt. `--ersetzen` nur für eigene Ergebnisse. Originale nie überschreiben, verschieben oder löschen.

## Guter Schnitt

- Erst die Geschichte, dann die Effekte. Jeder Effekt braucht einen Grund: ein Lacher, ein Schreck, ein Hinweis.
- Ohne anderen Wunsch: wenige Effekte, meist harte Schnitte, Untertitel schlicht.
- Mitten im Wort nie schneiden. Vor dem ersten Wort etwa 0,1 s, nach dem letzten etwa 0,2 s Luft lassen.
- Pausen nicht blind entfernen. Spannung, Reaktion und Spielgeschehen brauchen Zeit.
- Fremde Musik, Clips und Bilder nur nehmen, wenn die Person sie liefert, und auf Rechte hinweisen, wenn sie erkennbar fremd sind.
- Namen, Adressen, Passwörter, Mails oder private Chats im Bild mit `hide` verdecken und das melden.

## Grenzen offen sagen

Nicht möglich sind: Personen ohne Greenscreen freistellen, Objekte automatisch verfolgen (Punkte setzt du von Hand nach Bildern), 3D-Animation, Retusche von Bild zu Bild. Dafür `xml` anbieten und in DaVinci Resolve weitermachen.
