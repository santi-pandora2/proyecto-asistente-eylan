#!/usr/bin/env python3
"""Activa o desactiva el inicio automático de Eylan.

Uso:
    python tools/autostart.py enable
    python tools/autostart.py disable
    python tools/autostart.py status
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

APP_NAME = "Eylan"
ROOT = Path(__file__).resolve().parents[1]
LINUX_DESKTOP = Path.home() / ".config" / "autostart" / "eylan.desktop"


def _linux_enable() -> int:
    LINUX_DESKTOP.parent.mkdir(parents=True, exist_ok=True)
    run_sh = ROOT / "run.sh"
    if not run_sh.exists():
        print(f"No se encontró {run_sh}")
        return 1
    content = f"""[Desktop Entry]
Type=Application
Name={APP_NAME}
Comment=Asistente personal Eylan
Exec="{run_sh}"
Path={ROOT}
Terminal=false
X-GNOME-Autostart-enabled=true
"""
    LINUX_DESKTOP.write_text(content, encoding="utf-8")
    LINUX_DESKTOP.chmod(0o644)
    print(f"Inicio automático activado: {LINUX_DESKTOP}")
    return 0


def _linux_disable() -> int:
    if LINUX_DESKTOP.exists():
        LINUX_DESKTOP.unlink()
        print(f"Inicio automático desactivado: {LINUX_DESKTOP}")
    else:
        print("El inicio automático ya estaba desactivado.")
    return 0


def _linux_status() -> int:
    print("activado" if LINUX_DESKTOP.exists() else "desactivado")
    return 0


def _windows_startup_dir() -> Path:
    appdata = Path.home() / "AppData" / "Roaming"
    return appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def _windows_enable() -> int:
    run_bat = ROOT / "run.bat"
    if not run_bat.exists():
        print(f"No se encontró {run_bat}")
        return 1
    startup = _windows_startup_dir()
    startup.mkdir(parents=True, exist_ok=True)
    lnk = startup / "Eylan.lnk"
    ps = f"""
$ws = New-Object -ComObject WScript.Shell
$s = $ws.CreateShortcut('{lnk}')
$s.TargetPath = '{run_bat}'
$s.WorkingDirectory = '{ROOT}'
$s.Description = 'Asistente personal Eylan'
$s.Save()
"""
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)
    print(f"Inicio automático activado: {lnk}")
    return 0


def _windows_disable() -> int:
    lnk = _windows_startup_dir() / "Eylan.lnk"
    if lnk.exists():
        lnk.unlink()
        print(f"Inicio automático desactivado: {lnk}")
    else:
        print("El inicio automático ya estaba desactivado.")
    return 0


def _windows_status() -> int:
    lnk = _windows_startup_dir() / "Eylan.lnk"
    print("activado" if lnk.exists() else "desactivado")
    return 0


def main() -> int:
    action = (sys.argv[1] if len(sys.argv) > 1 else "status").lower()
    if sys.platform.startswith("win"):
        return {"enable": _windows_enable, "disable": _windows_disable, "status": _windows_status}.get(
            action, lambda: print("Uso: enable|disable|status") or 1
        )()
    return {"enable": _linux_enable, "disable": _linux_disable, "status": _linux_status}.get(
        action, lambda: print("Uso: enable|disable|status") or 1
    )()


if __name__ == "__main__":
    raise SystemExit(main())
