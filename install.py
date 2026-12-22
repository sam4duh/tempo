#!/usr/bin/env python3
import os, shutil, subprocess, sys, venv
from pathlib import Path

src, home = Path(__file__).resolve().parent, Path.home()
app = home / ".local/share/tempo"
app.mkdir(parents=True, exist_ok=True)
for f in ("tempo.py", "media.py"): shutil.copy(src / f, app / f)
venv.create(app / "venv", with_pip=True)
win = sys.platform == "win32"
py = app / "venv" / ("Scripts/python.exe" if win else "bin/python")
deps = ["PySide6"]
if win:
    deps += ["winrt-runtime"] + [f"winrt-Windows.{n}" for n in
             ("Foundation", "Foundation.Collections", "Media", "Media.Control", "Storage.Streams")]
subprocess.check_call([py, "-m", "pip", "install", "-q", *deps])
main = app / "tempo.py"
if win:
    link = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Tempo.lnk"
    q = lambda p: str(p).replace("'", "''")
    subprocess.check_call(["powershell", "-NoProfile", "-Command",
        f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{q(link)}');"
        f"$s.TargetPath='{q(py.with_name('pythonw.exe'))}';$s.Arguments='\"{q(main)}\"';$s.Save()"])
elif sys.platform == "darwin":
    cmd = home / "Applications/Tempo.command"; cmd.parent.mkdir(exist_ok=True)
    cmd.write_text(f'#!/bin/sh\nexec "{py}" "{main}"\n'); cmd.chmod(0o755)
else:
    icon = app / "tempo.png"
    subprocess.check_call([py, main, "--icon", icon])
    d = home / ".local/share/applications"; d.mkdir(parents=True, exist_ok=True)
    (d / "tempo.desktop").write_text("[Desktop Entry]\nType=Application\nName=Tempo\n"
        f'Exec="{py}" "{main}"\nIcon={icon}\nStartupWMClass=tempo\nCategories=Utility;\n')
    if not shutil.which("playerctl"):
        print("For music controls, install playerctl (pacman, apt, dnf or zypper).")
print("Done. Open Tempo from your apps.")
