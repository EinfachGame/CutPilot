---
name: programm
description: Öffnet Cut Pilot als eigenes Fenster mit Vorschau, Timeline und Chat, in das man Videos hineinzieht. Verwenden bei "öffne Cut Pilot", "starte das Programm", "zeig mir die Timeline", "ich will selbst schneiden" oder "leg mir Cut Pilot auf den Desktop".
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# Das Programm öffnen

1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" programm --start` öffnet das Fenster und kommt sofort zurück. Auf Windows `python` oder `py`, wenn `python3` nicht geht.
2. Beim ersten Mal fragen, ob ein Symbol auf den Schreibtisch soll. Nach einem Ja: `... programm --verknuepfung`. Danach geht es ohne Claude Code per Doppelklick.
3. In einem Satz sagen, wie es geht: Video hineinziehen oder „Neues Video von Claude“ wählen, Wunsch eintippen, in der Timeline anklicken und ändern oder rechts Claude sagen, was anders werden soll. Effekte, Übergänge, Bewegung, Szenen und Töne stehen links.
4. Schlüssel für die Claude-API oder ElevenLabs trägt die Person selbst in den Einstellungen des Programms ein, nie im Chat.

Fehlt FFmpeg, zuerst den Skill `einrichten` befolgen. Öffnet sich kein Fenster: Es braucht Microsoft Edge oder Google Chrome, sonst erscheint es als normaler Tab im Browser. Fehlermeldungen stehen in `~/.cutpilot/programm-fehler.txt`.
