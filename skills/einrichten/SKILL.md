---
name: einrichten
description: Prüft und installiert, was Cut Pilot braucht (FFmpeg, Python, Spracherkennung, ElevenLabs-Anmeldung). Verwenden beim ersten Start, bei "richte Cut Pilot ein" oder wenn ein Werkzeug fehlt.
---

# Cut Pilot einrichten

Schritt für Schritt vorgehen, mit einfachen Worten. Vor jeder Installation sagen, was installiert wird.

1. **Python:** `python3 --version`, sonst `python --version` oder `py --version`. Nötig ist 3.9 oder neuer. Fehlt es: Windows `winget install Python.Python.3.12`, Mac `brew install python`, Ubuntu `sudo apt install python3 python3-venv`.
2. **Prüfen:** `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" einrichten`
3. **FFmpeg fehlt:** Windows `winget install Gyan.FFmpeg`, Mac `brew install ffmpeg`, Ubuntu `sudo apt install ffmpeg`. Danach muss Claude Code neu gestartet werden, damit es gefunden wird. Stehen Einträge unter `ffmpeg_missing`, fehlen dieser FFmpeg-Fassung einzelne Funktionen: auf Windows und Mac die genannte Fassung nehmen, sonst sagen, welche Effekte nicht gehen.
4. **Spracherkennung:** Nach einem Ja `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/schnitt.py" einrichten --sprache`. Sie landet in `~/.cutpilot` und lädt beim ersten Benutzen ein Sprachmodell aus dem Internet. Braucht Ubuntu `python3-venv`, das zuerst installieren.
5. **Bilderkennung (für Facecam und Spielmomente):** Nach einem Ja `einrichten --bild`. Für Lachen, Schreie und Knalle `einrichten --ton`. `freistellen` lädt beim ersten Mal ein Modell (15 MB, GPL-3.0) von GitHub. Für 3D-Modelle `einrichten --modelle` (klein; für `.blend` und `.fbx` zusätzlich Blender von blender.org). Für beliebte YouTube-Stellen `einrichten --youtube`.
6. **ElevenLabs (freiwillig):** In Claude Code `/mcp` öffnen, den Eintrag mit elevenlabs wählen, im Browser anmelden.
7. Noch einmal prüfen. Bei `"ready": true` in einem Satz sagen, wie es losgeht: `/cut-pilot:shorts mein-video.mp4 3` oder `/cut-pilot:langvideo mein-video.mp4`, oder mit `/cut-pilot:programm` das Fenster mit Timeline öffnen.
