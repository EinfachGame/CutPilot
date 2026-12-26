---
name: elevenlabs
description: Erzeugt mit ElevenLabs Sprecherstimmen, Soundeffekte, Musik und genaue Texterkennung und setzt sie passend ins Video. Verwenden bei "ElevenLabs", "mach eine Stimme dazu", "Voiceover", "Soundeffekte einfügen", "Musik erzeugen", "Rauschen entfernen", "übersetz den Ton".
argument-hint: "[video oder plan] [was dazu soll]"
model: claude-opus-5-6
allowed-tools: Read Write Edit Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# Ton mit ElevenLabs

Auftrag: $ARGUMENTS

Zuerst `${CLAUDE_PLUGIN_ROOT}/skills/schneiden/SKILL.md` lesen, falls noch nicht geschehen.

## Zugang

Das Plugin bringt den ElevenLabs-Zugang mit (`elevenlabs`, nur Kreativ-Werkzeuge). Hat die Person schon einen eigenen ElevenLabs-Konnektor, den benutzen und nicht beide mischen. Fehlt die Anmeldung: die Person bittet Claude Code mit `/mcp` um die Liste, wählt den Eintrag mit elevenlabs und meldet sich im Browser an. Nie nach Passwort oder Schlüssel im Chat fragen.

Der Konnektor aus dem Claude-Verzeichnis kann keine Musik. Dafür ist der Zugang des Plugins da.

## Kosten

Jede Erzeugung verbraucht Credits der Person. Darum:

- Vorher in einem Satz sagen, was erzeugt wird und wie viel (z. B. "1 Sprechertext mit 40 Wörtern, 3 Soundeffekte"), und auf ein Ja warten. Ein klarer Auftrag für genau das zählt als Ja.
- Läuft etwas noch, nicht erneut starten. Stattdessen den Stand abfragen, sonst kostet es doppelt.
- Vorhandene Dateien im Ordner `ton/` neben dem Video wiederverwenden.

## Werkzeuge

Die Beschreibungen der geladenen Werkzeuge gehen vor, Namen und Angaben können sich ändern. Üblich sind:

| Aufgabe | Werkzeug |
|---|---|
| Stimme aussuchen | `creative_list_voices` |
| Sprechertext | `creative_generate_speech`, liefert zwei Fassungen |
| Soundeffekte, Musik, Übersetzung | `creative_generate_in_flow`, vorher `creative_get_flow_node_types` |
| Texterkennung | `creative_transcribe_audio` |
| Stand und Ergebnisse | `creative_get_flow_run_status`, `creative_get_generations` |

## Mit eigenem Schlüssel

Hat die Person im Programm Cut Pilot ihren ElevenLabs-Schlüssel eingetragen, geht es auch direkt: `elevenlabs stand` zeigt Guthaben und schon Erzeugtes (zuerst ansehen, das kostet nichts mehr), `elevenlabs sound "beschreibung" --dauer 3 --ja`, `elevenlabs musik "beschreibung" --dauer 30 --ja`, `elevenlabs stimmen`, `elevenlabs stimme "text" --stimme KENNUNG --ja`. `--ja` nur, wenn die Person genau dieser Erzeugung zugestimmt hat.

## Was erlaubt ist

Im eigenen Video dürfen die Töne vorkommen, einzeln oder als Sammlung weitergeben darf man sie nicht. Im kostenlosen Tarif keine Videos, mit denen Geld verdient wird, und `elevenlabs.io` gehört in den Titel. Das der Person einmal sagen, wenn sie veröffentlichen will.

## Vom Link ins Video

1. Ergebnis kommt als Link, der nur etwa zwei Stunden gilt. Sofort speichern: `laden "LINK" ton/01-einstieg.mp3`. Ist er abgelaufen, die Erzeugung neu abrufen, nicht neu erzeugen.
2. Im Plan unter `sounds` eintragen. Angaben stehen in `${CLAUDE_PLUGIN_ROOT}/referenz/effekte.md`.
3. Vorschau bauen, Zeiten prüfen.

**Sprecherstimme:** Text zuerst zeigen und bestätigen lassen. Etwa 2,3 Wörter pro Sekunde, passend zur Länge der Stelle. Eintrag mit `"duck": true`. Für Untertitel `text ton/01.mp3 --lang de` ausführen und `"captions": true` setzen. Keine echten Personen nachmachen, außer die Person nutzt ihre eigene Stimme.

**Soundeffekte:** Zuerst schauen, ob ein eingebauter reicht (`sfx`), der kostet nichts. Sonst erzeugen: kurz und sparsam, genau auf den Moment. Zeitpunkt mit `bilder --at` bestimmen. Lautstärke meist zwischen -14 und -6 dB.

**Musik:** Länge und Stimmung vorgeben, ohne Gesang, wenn gesprochen wird. Unter `music` eintragen. Für Schnitte auf den Beat danach `takt` benutzen.

**Sauberer Ton:** Erst kostenlos versuchen: `audio_effects` mit `denoise` und `low_cut`. Reicht das nicht und bietet ElevenLabs das Entfernen von Hintergrund an, mit `ton VIDEO` den ganzen Ton ausgeben, bereinigen lassen und im Abschnitt als `audio` eintragen. Die Datei muss so lang sein wie das Original, sonst läuft der Ton versetzt.

## Genauere Texterkennung

Für Untertitel braucht der Schnitt Zeiten je Wort. Drei Wege, in dieser Reihenfolge:

1. `text VIDEO --lang de`: kostenlos auf dem eigenen Rechner.
2. Ergebnis von `creative_transcribe_audio` als `.json`, `.srt` oder `.vtt` speichern, dann `text VIDEO --importieren DATEI`. Fehlen Wortzeiten, werden sie nur grob verteilt.
3. `text VIDEO --elevenlabs --lang de`: genaue Wortzeiten, kostet Credits, braucht die Umgebungsvariable `ELEVENLABS_API_KEY`, die die Person selbst setzt.
