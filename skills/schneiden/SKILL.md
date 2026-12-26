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
| `analyse VIDEO` | Länge, Format, Pausen, laute Momente. `sound` sagt bei mehreren Tonspuren, welche das Mikrofon ist; Text, Pausen und Geräusche nehmen sie dann von selbst |
| `sichten VIDEO --spiel NAME` | Die ganze Vorarbeit in einem Aufruf, spart viel Nutzungslimit |
| `feinschliff PLAN --tempo schnell` | `timing` und `kritik` in einem, ändert den Plan direkt |
| `text VIDEO --lang de --namen "Netherite, Zabex"` | Gesprochenes mit Zeiten, Ergebnis in `text.txt`. Bei vielen Fehlern `--neu --modell large-v3-turbo` (genauer, langsamer) |
| `bilder VIDEO --von 1:00 --bis 2:00 --anzahl 12` | Übersichtsbild, danach mit Read ansehen; `--at` für genaue Zeiten |
| `suche VIDEO "worte"` | Wo wird etwas gesagt |
| `doppelt VIDEO` | Sätze, die neu angesetzt wurden, und direkt doppelt Gesagtes |
| `vorlagen [GRUPPE] [NAME]` | Fertige Filter, Effekte, Kamerafahrten, Tempo-Kurven, Texte und Untertitel. `camera` darin hat `p` von 0 bis 1 statt `t`: mal Länge des Abschnitts rechnen |
| `szene`, `musik` | Eigene animierte Szenen und Musik ohne Kosten, siehe Skill `videos-erzeugen` |
| `szenen VIDEO` | Szenenwechsel und schwarze Stellen (in Spielen oft Tod, Neustart oder Laden) |
| `rohschnitt VIDEO` | Plan ohne lange Pausen und ohne Ähs und Ähms als Startpunkt. Nennt jedes entfernte Wort: kurz gegenlesen, ob ein echtes dabei war. `--aehs-lassen` behält sie |
| `geraeusche VIDEO` | dein Gehör: Lachen, Schreie, Knalle, Musik, Husten mit Zeiten |
| `regie VIDEO` | Regiebuch: Text, Geräusche, Lautstärke und Spielmomente auf einer Zeitachse |
| `verfolgen VIDEO --von 12 --bis 18 --bereich x,y,b,h` | verfolgt ein Objekt, Ergebnis ist eine Spur |
| `hoertest PLAN --lang de` | prüft, ob im fertigen Video jedes Wort zu verstehen ist |
| `facecam VIDEO` | findet die Facecam und zeichnet sie zur Kontrolle ein |
| `momente VIDEO --spiel minecraft` | Siege, Kills, Tode an der Einblendung erkennen |
| `anzeige VIDEO --bereich x,y,b,h --name Platz` | liest eine Zahl im Spiel über das ganze Video (Platz, Leben, Kills, Münzen) und meldet jede Änderung |
| `beliebt YOUTUBE-LINK` | Stellen, die Zuschauer oft wiederholen |
| `timing PLAN` | Feinschliff: Luft nach Satzart, Lacher ausspielen, Schnitte auf die Musik. Schreibt `PLAN-timing.json` |
| `modell DATEI` oder `modell "text:SIEG!"` | 3D-Modell, 3D-Schrift, Münze oder Würfel als Ebene, siehe Skill `modelle-3d` |
| `takt MUSIK` | Tempo, Schläge und die Eins im Takt |
| `montage VIDEO MUSIK --zeiten 12,48` | Höhepunkte genau auf die Schläge legen |
| `thumbnail PLAN BILD.jpg` | Vorschaubild mit Text und Effekten |
| `sync VIDEO1 VIDEO2` | Versatz zweier Aufnahmen vom selben Moment |
| `looks`, `sfx` | fertige Looks und eingebaute Soundeffekte |
| `kritik PLAN` | prüft den Plan wie ein Cutter, dauert Sekunden |
| `fassungen PLAN short square` | rechnet einen Plan auf andere Formate um |
| `schneiden PLAN --vorschau` | schnelle kleine Vorschau |
| `schneiden PLAN` | fertiges Video; `--schnell` nutzt die Grafikkarte, wenn es geht |
| `pruefen PLAN` | Endkontrolle mit Übersichtsbild |
| `standbild VIDEO --at 1:23` | Einzelbild in voller Größe. Mit `--raster` liegt ein beschriftetes Messraster darüber, mit `--bereich` nur ein Ausschnitt, feiner unterteilt |
| `ton VIDEO`, `laden LINK ZIEL` | Ton speichern, Datei von ElevenLabs holen |
| `freistellen VIDEO --von 5 --bis 12` | schneidet echte Personen ohne Greenscreen aus, Ergebnis ist eine Ebene |
| `ansicht PLAN` | Seite, auf der die Person den Schnitt ansieht und Stellen anmerkt |
| `wache ORDNER` | neue Aufnahmen in einem Ordner von selbst vorbereiten, siehe Skill `automatik` |
| `xml PLAN` | Schnitte an Premiere oder DaVinci Resolve übergeben, Mikrofon und Spiel auf eigenen Spuren |

## Nachschlagen

- `${CLAUDE_PLUGIN_ROOT}/referenz/plan.md`: Aufbau des Schnittplans. Vor dem ersten Plan ganz lesen.
- `${CLAUDE_PLUGIN_ROOT}/referenz/effekte.md`: Kamera, Effekte, Übergänge, Ebenen, Texte, Ton. Lesen, sobald mehr als harte Schnitte gebraucht wird.
- `${CLAUDE_PLUGIN_ROOT}/referenz/beispiel.md`: ein fertiger Short mit Begründung jeder Entscheidung.

## Ablauf

1. **Verstehen.** Fehlt die Videodatei oder das Ziel, genau eine Frage stellen. Sonst sinnvoll annehmen und in einem Satz sagen. Hochkant bis 3 Minuten: weiter mit dem Skill `shorts`. Querformat: Skill `langvideo`. Stimme, Soundeffekte oder Musik erzeugen: Skill `elevenlabs`.
2. **Sichten.** Ein Aufruf genügt: `sichten VIDEO --spiel minecraft --lang de`. Er macht Lautstärke, Text, Geräusche, Spielmomente, Facecam und Regiebuch und gibt alles kurz aus, dazu ein Übersichtsbild. Die einzelnen Befehle nur, wenn etwas fehlt. Zählt eine Zahl im Spiel, `anzeige` und danach `regie`. Danach nur für Stellen, die in Frage kommen, `bilder` holen. Lange Aufnahmen nicht komplett in Bildern durchgehen, das kostet viel Kontingent. Zeigt das Spiel Tod oder Neustart ohne Text, `regie --szenen` nehmen: Schwarze Stellen verraten ihn. Bei Gameplay ohne Sprache führen laute Momente, Szenenwechsel und Anzeigen, die sich ändern (Platz, Leben, Punkte). Hat die Aufnahme gar keinen Ton, `bilder` über alles, dann dichter an den Wendepunkten.
3. **Facecam suchen.** `facecam` ausführen und das Kontrollbild ansehen. `cam` ist der Bereich für `split` und `focus`. Stehen Seiten unter `guessed_edges`, dort genau hinsehen und korrigieren. Ein gefundenes Gesicht kann auch eine Spielfigur sein. Gibt es keine Facecam, nie so tun, als gäbe es eine: Dann auf Spielfigur, Gegner, Chat oder Inventar zoomen.
4. **Koordinaten messen.** Für jeden Kreis, Pfeil, `focus`, `hide`, `hud` und jede Spur zuerst `standbild --raster` ansehen und die Werte ablesen. Nach Augenmaß geschätzte Stellen sitzen fast immer daneben. Formen und Texte liegen im fertigen Bild: Bei Hochformat oder Zoom die Vorschau mit `--raster` messen, nicht das Original.
5. **Plan schreiben.** JSON in den Arbeitsordner `schnitt/VIDEONAME/`. Jede Zeit muss aus Text, Analyse oder einem Bild stammen, nie geraten sein.
6. **Kritik.** `kritik PLAN` ausführen. Schnitte im Wort und Blitze immer beheben, den Rest abwägen: Es sind Hinweise, keine Pflichten.
   **Timing.** Steht die Reihenfolge, `timing PLAN --tempo normal` (`schnell` für Shorts, `ruhig` für Erzähltes) und mit dem neuen Plan weiterarbeiten. Es rückt jede Schnittkante an die wirkliche Stimme: nach einer Frage länger, nach einem Komma kaum, Lachen darf zu Ende gehen. Die Pointen selbst bestimmen und nennen: `--pointe 4,9` lässt vor diesen Abschnitten einen Moment Luft. Läuft Musik, landen Schnitte auf dem Schlag, wo Platz dafür ist. Stellen mit mehr als 1 s ohne Worte bleiben, denn das ist meist Spiel oder Spannung. `pauses_inside` nennt Pausen mitten in Abschnitten: ansehen, Leerlauf dort teilen, dann `timing` noch einmal.
7. **Vorschau.** `schneiden PLAN --vorschau`, dann `bilder` von der Vorschau an allen Zooms, Texten und Effekten. Sitzt ein Zoom daneben oder verdeckt ein Text Wichtiges, Plan ändern.
8. **Fertig bauen** mit `schneiden PLAN`, dann `pruefen PLAN` und das Übersichtsbild ansehen. Wird gesprochen, auch `hoertest PLAN`: Unter 95 % die genannten Stellen lauter oder die Musik leiser machen. Gemeldete Probleme beheben. Absichtliches Schwarz ist kein Fehler.
9. **Übergeben.** `ansicht PLAN` ausführen und die Seite nennen: Dort kann die Person Stellen anklicken, Anmerkungen schreiben und hier einfügen. Dazu Dateipfad, Länge und in zwei, drei Sätzen, was geschnitten wurde. Offen sagen, was nicht geprüft werden konnte: Du erkennst Geräusche und Wörter, aber ob Musik und Timing sich gut anfühlen, muss die Person selbst hören.

Lange Videos brauchen lange. `schneiden` über einer Minute Ergebnis im Hintergrund starten und warten, nicht doppelt starten. Unveränderte Abschnitte werden beim nächsten Mal aus `zwischenspeicher` geholt, Korrekturen gehen deshalb schnell.

## Änderungswünsche

Eingefügte `Anmerkungen zum Schnitt` nennen Plan, Zeit und Abschnitt. Alle abarbeiten, "Genau so!" unverändert lassen und am Ende je Anmerkung sagen, was geändert wurde. Dauerhafte Vorlieben mit dem Skill `stil` merken.

Nur das ändern, was gesagt wurde, im selben Plan. Vor größeren Umbauten den Plan kopieren (`plan-v2.json`) und `output` umbenennen, damit die alte Fassung bleibt. `--ersetzen` nur für eigene Ergebnisse. Originale nie überschreiben, verschieben oder löschen.

## Guter Schnitt

- Erst die Geschichte, dann die Effekte. Jeder Effekt braucht einen Grund: ein Lacher, ein Schreck, ein Hinweis.
- Ohne anderen Wunsch: wenige Effekte, meist harte Schnitte, Untertitel schlicht.
- Mitten im Wort nie schneiden. Vor dem ersten Wort etwa 0,1 s, nach dem letzten etwa 0,2 s Luft lassen.
- Pausen nicht blind entfernen. Spannung, Reaktion und Spielgeschehen brauchen Zeit.
- Nach dem ersten Entwurf selbst durchsehen: Was würde ein Zuschauer überspringen? Das kürzen, dann erst verzieren.
- Übersicht hilft mehr als Tempo: Bei jedem Schnitt muss klar sein, wo man ist und worauf man schauen soll.
- Bei schnellen Bewegungen in dichten Abständen Bilder holen (etwa alle 0,3 s), um den genauen Moment zu treffen.
- Fremde Musik, Clips und Bilder nur nehmen, wenn die Person sie liefert, und auf Rechte hinweisen, wenn sie erkennbar fremd sind.
- Namen, Adressen, Passwörter, Mails oder private Chats im Bild mit `hide` verdecken und das melden.

## Grenzen offen sagen

Nicht möglich sind: Spielfiguren freistellen (nur echte Menschen gehen), 3D-Modelle in eine bewegte Kamera einrechnen, Retusche von Bild zu Bild. Dafür `xml` anbieten und in DaVinci Resolve weitermachen.
