---
name: automatik
description: Überwacht einen Ordner und bereitet neue Aufnahmen automatisch vor oder schneidet sie gleich. Verwenden bei "überwach meinen Aufnahme-Ordner", "schneid neue Videos automatisch", "Automatik einrichten".
argument-hint: "[ordner] [auftrag, z. B. shorts 3]"
model: claude-opus-5-6
allowed-tools: Read Write Edit Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# Neue Aufnahmen automatisch bearbeiten

Auftrag: $ARGUMENTS

Der Befehl `wache` schaut regelmäßig in einen Ordner. Eine Datei wird erst angefasst, wenn die Aufnahme fertig geschrieben ist. Vorhandene Videos bleiben liegen, außer mit `--alle`.

1. Ordner erfragen, falls er fehlt. Bei Streamlabs steht er in den Einstellungen unter Ausgabe.
2. Klären, was passieren soll:
   - **Vorbereiten:** Analyse und Texterkennung, verbraucht nichts. `wache ORDNER --lang de`
   - **Gleich schneiden:** startet Claude Code je Video selbst und verbraucht jedes Mal Kontingent der Person. Das vorher sagen und ein Ja abwarten. `wache ORDNER --lang de --auftrag "shorts 3"`
3. Den fertigen Befehl mit vollem Pfad zeigen, damit die Person ihn in einem eigenen Fenster startet und offen lässt:

`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" wache "ORDNER" --lang de`

Beenden mit Strg+C. Nach einem Update des Plugins kann sich der Pfad ändern, dann den Befehl neu holen. Berichte stehen in `schnitt/VIDEONAME/claude.txt`. Fertige Videos immer ansehen, bevor sie hochgeladen werden.
