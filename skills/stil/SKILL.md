---
name: stil
description: Merkt sich den Schnitt-Stil der Person und verbessert ihn nach Rückmeldungen. Verwenden bei "merk dir meinen Stil", "das nächste Mal weniger Zooms", "so will ich das immer", "schau dir an, wie ich schneide".
argument-hint: "[wunsch oder beispielvideo]"
model: claude-opus-5-6
allowed-tools: Read Write Edit Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(python "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *) Bash(py "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" *)
---

# Eigenen Stil merken

Auftrag: $ARGUMENTS

Der Stil steht in `~/.videoschnitt/stil.md` (genauer Pfad: `style_file` beim Befehl `einrichten`). Er gilt für alle künftigen Schnitte.

- **Wunsch gesagt:** als kurze, klare Regel eintragen, z. B. "Zooms nur auf Reaktionen, höchstens 4 pro Minute". Widerspricht sie einer alten Regel, die alte ersetzen. Gilt der Wunsch nur für das aktuelle Video, nicht eintragen.
- **Beispielvideo:** mit `analyse`, `szenen` und `bilder` messen: Schnitte pro Minute, Länge der Einstellungen, Zooms, Textstil, Farben, Musik. Ergebnis zeigen, nach einem Ja eintragen. Den Stil fremder Kanäle nur als grobe Richtung nehmen, keine Logos oder Vorlagen kopieren.
- **Rückmeldung nach einem Schnitt:** fragen, ob es nur dieses Mal oder immer so sein soll.

Aufbau der Datei: Überschriften `Allgemein`, `Langvideo`, `Shorts`, `Untertitel`, `Ton`, `Wörter` (richtige Schreibweise von Namen für `replace`). Höchstens 40 Zeilen. Am Ende sagen, was eingetragen wurde.
