---
name: shorts
description: Macht aus einem Video einen oder mehrere hochkante Shorts für YouTube Shorts, TikTok oder Reels. Verwenden bei "mach Shorts daraus", "such die besten Momente", "schneid das hochkant", "mach drei Clips".
argument-hint: "[videodatei] [anzahl]"
model: claude-opus-5-6
allowed-tools: Read Write Edit Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# Shorts schneiden

Auftrag: $ARGUMENTS

Zuerst `${CLAUDE_PLUGIN_ROOT}/skills/schneiden/SKILL.md` lesen: Werkzeug, Ablauf und Regeln gelten auch hier. Dann `${CLAUDE_PLUGIN_ROOT}/referenz/plan.md`.

## Momente finden

1. `analyse`, `text`, `geraeusche` und `regie` ausführen, `regiebuch.txt` lesen. Lachen, Schreie und Knalle sind die besten Hinweise.
2. Bei Spielen `momente` ausführen und mit `anzeige` die Zahl verfolgen, um die es geht (Platz, Leben, Kills). Jede Änderung ist eine mögliche Wende. Dazu bei schon veröffentlichten eigenen Videos nach dem Link fragen und `beliebt` nutzen.
3. Kandidaten sammeln: laute Momente, Lacher, überraschende Wendungen, starke Sätze, klare Aufgaben mit Ergebnis.
4. Jeden Kandidaten mit `bilder` ansehen und von 1 bis 5 bewerten: Versteht man ihn ohne Vorwissen? Passiert in den ersten 2 Sekunden etwas? Gibt es ein Ende, das sich lohnt? Unter 10 Punkten zusammen weglassen.
5. Ohne Zahl im Auftrag die besten drei nehmen. Gibt es weniger gute, weniger liefern und das sagen.

## Geschichte

Vor dem Plan die Geschichte in einem Satz aufschreiben: Wer will was, was kommt dazwischen, wie geht es aus? Fehlt der Satz, anderen Moment nehmen. Spricht niemand, erzählen kurze Texte: höchstens einer je Abschnitt und nichts, was das Spiel schon selbst einblendet. Wie das aussieht, zeigt `${CLAUDE_PLUGIN_ROOT}/referenz/beispiel.md`; vor dem ersten Gaming-Short lesen.

## Aufbau

- **Anfang:** Kein "Hallo Leute". Direkt mit dem spannendsten Satz oder Bild beginnen. Den besten Moment darf man kurz vorwegnehmen.
- **Vorgriff, der gut funktioniert:** 0,4 s vom Höhepunkt zeigen, Standbild mit kurzem Text, dann von vorn erzählen.
- **Länge:** so kurz wie möglich, meist 15 bis 45 Sekunden, höchstens 180.
- **Tempo:** Leerlauf raus. Alle paar Sekunden soll sich etwas ändern: Schnitt, Ausschnitt oder Zoom.
- **Timing:** `timing PLAN --tempo schnell --pointe N`: vor der Pointe kurz Luft, sonst fast keine Pausen. Text, Zoom und Sound mit `"on": "wort"` genau auf das Wort legen.
- **Ende:** direkt nach der Pointe. Passt das letzte Bild zum ersten, läuft der Short rund in Schleife.

## Hochkant machen

| Lage | `layout` |
|---|---|
| Das Wichtige ist an einer Stelle | `crop` mit `x`, `y` auf diese Stelle |
| Das Wichtige bewegt sich | `verfolgen`, dann `crop` mit `follow: "spur-1.json"` |
| Es gibt eine Facecam | `split` mit `cam` |
| Das ganze Bild zählt (Menü, Karte, Text) | `blur` |

Prüfen, dass Fadenkreuz, Lebensanzeige oder Chat nicht halb abgeschnitten sind. Erzählt eine Anzeige am Rand mit (Platz, Leben, Minikarte, Killfeed), mit `hud` ins Bild holen und Texte darunter setzen. Ist die Figur klein (Jump-and-Run, Draufsicht), mit `zoom`, `x` und `y` im Abschnitt näher heran; das geht zusammen mit `moments`. Texte dorthin setzen, wo sich die Figur in keinem Abschnitt bewegt, und in der Vorschau prüfen. Wiederholt sich etwas (Tode, Versuche), mit Zählern wie "VERSUCH 3" daraus einen Running Gag machen.

## Text im Bild

- `captions: true`, höchstens 3 Wörter gleichzeitig. Vorher `text.json` auf falsch erkannte Namen durchsehen und über `replace` berichtigen, z. B. Minecraft, Creeper, Netherite, Spielernamen.
- Wichtige Wörter groß und farbig: `emphasis` mit 1 bis 2 Wörtern je Satz, für untereinander aufgebaute Wörter `stack` und `animation: "build"`.
- Aufhänger mit `text` im ersten Abschnitt: höchstens 6 Wörter, keine Lüge.
- Unteres Fünftel und rechten Rand frei lassen, dort liegen die Knöpfe der Apps.

Soll das Ergebnis auch auf anderen Plattformen laufen: `fassungen short-1.json square long`, jede Vorschau ansehen und Ausschnitte nachstellen.

Jeder Short bekommt einen eigenen Plan `short-1.json`, `short-2.json` und so weiter. Am Ende je Short: Datei, Länge, ein Titelvorschlag.
