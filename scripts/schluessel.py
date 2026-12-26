"""Zugangsschluessel der Person. Sie liegen nur auf diesem Rechner und erscheinen nie im Chat oder in einer Ausgabe."""
import json
import os
import re
import subprocess

from basis import HOME, Fehler

FILE = HOME / "schluessel.json"
KINDS = {"claude": "ANTHROPIC_API_KEY", "elevenlabs": "ELEVENLABS_API_KEY"}
QUIET = {"creationflags": 0x08000000} if os.name == "nt" else {}


def settings():
    try:
        got = json.loads((HOME / "einstellungen.json").read_text("utf-8"))
    except (OSError, ValueError):
        got = {}
    return {"claude": "abo", "limit": 5, "claude_elevenlabs": False, "local_url": "http://localhost:11434", "local_model": "", **got}


def change_settings(**values):
    now = {**settings(), **values}
    if now["claude"] not in ("abo", "api", "lokal"):
        raise Fehler("Die Verbindung ist abo, api oder lokal.")
    now["local_url"] = str(now["local_url"]).strip().rstrip("/").removesuffix("/v1") or "http://localhost:11434"
    if not re.fullmatch(r"https?://[\w.\-\[\]:]+", now["local_url"]):
        raise Fehler("Die Adresse sieht so aus: http://localhost:11434")
    now["local_model"] = str(now["local_model"])[:200]
    now["limit"] = max(0.5, min(100, float(now["limit"])))
    now["claude_elevenlabs"] = bool(now["claude_elevenlabs"])
    HOME.mkdir(parents=True, exist_ok=True)
    (HOME / "einstellungen.json").write_text(json.dumps(now), encoding="utf-8")


def windows(code, text):
    """Windows verschluesselt fuer genau dieses Benutzerkonto (DPAPI)."""
    p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", code], input=text.encode(), stdout=subprocess.PIPE,
                       stderr=subprocess.DEVNULL, timeout=60, **QUIET)
    out = p.stdout.decode("utf-8", "replace").strip()
    if p.returncode or not out:
        raise Fehler("Windows konnte den Schlüssel nicht schützen.")
    return out


def lock(text):
    if os.name != "nt":
        return text
    return windows("$t=[Console]::In.ReadToEnd().Trim();ConvertFrom-SecureString (ConvertTo-SecureString $t -AsPlainText -Force)", text)


def unlock(text):
    if os.name != "nt":
        return text
    return windows("$t=[Console]::In.ReadToEnd().Trim();$s=ConvertTo-SecureString $t;"
                   "[Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s))", text)


def stored():
    try:
        return json.loads(FILE.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def has_key(kind):
    return bool(stored().get(kind))


def get_key(kind):
    """Gespeicherter Schluessel, sonst der aus der Umgebung."""
    data = stored().get(kind)
    return unlock(data) if data else os.environ.get(KINDS[kind]) if kind != "claude" else None


def set_key(kind, value):
    if kind not in KINDS:
        raise Fehler("Diesen Zugang gibt es nicht.")
    data = stored()
    if value:
        value = value.strip()
        if not 16 <= len(value) <= 300 or not value.isascii() or any(c.isspace() for c in value):
            raise Fehler("Das sieht nicht nach einem Schlüssel aus.")
        data[kind] = lock(value)
    else:
        data.pop(kind, None)
    HOME.mkdir(parents=True, exist_ok=True)
    handle = os.open(FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as f:
        json.dump(data, f)
    if os.name != "nt":
        os.chmod(FILE, 0o600)
