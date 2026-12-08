#!/usr/bin/env python3
"""Windows: create Desktop and Start Menu shortcuts that open the app in its own window,
without a console window (pythonw.exe + app.py --window). Run once; run again after moving
the folder. Remove with --remove."""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
NAME = "Hisse Özeti"


def pythonw():
    exe = sys.executable
    cand = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return cand if os.path.isfile(cand) else exe


def _ps_quote(s):
    return "'" + s.replace("'", "''") + "'"


def shortcut_dirs():
    ps = ("[Environment]::GetFolderPath('Desktop'); "
          "Join-Path ([Environment]::GetFolderPath('Programs')) ''")
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, check=True)
    return [line.strip().rstrip("\\") for line in out.stdout.splitlines() if line.strip()]


def create(link, target, args, workdir, icon, description):
    ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({_ps_quote(link)});"
          f"$s.TargetPath={_ps_quote(target)};$s.Arguments={_ps_quote(args)};"
          f"$s.WorkingDirectory={_ps_quote(workdir)};$s.IconLocation={_ps_quote(icon)};"
          f"$s.Description={_ps_quote(description)};$s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, capture_output=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--remove", action="store_true", help="delete the shortcuts")
    a = ap.parse_args(argv)
    if sys.platform != "win32":
        print("This installer is for Windows. On macOS double-click start.command; on Linux run start.sh.")
        return 1
    links = [os.path.join(d, NAME + ".lnk") for d in shortcut_dirs()]
    if a.remove:
        for link in links:
            if os.path.exists(link):
                os.remove(link)
                print("removed", link)
        return 0
    target = pythonw()
    args = f'"{os.path.join(ROOT, "scripts", "app.py")}" --window'
    icon = os.path.join(ROOT, "assets", "icon.ico")
    for link in links:
        create(link, target, args, ROOT, icon, "BIST ve ABD hisseleri için kaynaklı özet")
        print("created", link)
    return 0


if __name__ == "__main__":
    sys.exit(main())
