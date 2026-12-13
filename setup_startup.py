import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
VEGA_SCRIPT = BASE_DIR / "vega_background.py"
PYTHONW = Path(sys.executable).with_name("pythonw.exe")

STARTUP_FOLDER =(
    Path(os.environ["APPDATA"])
    /"Microsoft"
    /"Windows"
    /"Start Menu"
    /"Programs"
    /"Startup"
)
STARTUP_FILE = STARTUP_FOLDER / "VEGA.vbs"

def install():
    if not pythonw.exists():
        print("pythonw.exe not found in your active environment.")
        return

    if not VEGA_SCRIPT.exists():
        print("vega_background.py not found.")    
        return

    STARTUP_FOLDER.mkdir(parents=True, exist_ok=True)
    vbs_code =(
        'Set WshShell = CreateObject("WScript.Shell")\n'
        f'WshShell.CurrentDirectory = "{BASE_DIR}"\n'
        f'WshShell.Run """{PYTHONW} {VEGA_SCRIPT}""", 0, False\n'
    )    
    
    STARTUP_FILE.write_text(
        vbs_code,
        encoding ="utf-8"
    )
    print("VEGA has been added to Windows startup.")

def uninstall():

    if STARTUP_FILE.exists():
        STARTUP_FILE.unlink()
        print("VEGA removed from Windows startup.")
    else:
        print("VEGA Startup entry was not found.")

if __name__ == "__main__":
    choice = input(
        "1. Enable VEGA Startup\n"
        "2. Disable VEGA Startup\n"
        "Choose: "
    ).strip()

    if choice == "1":
        install()
    elif choice == "2":
        uninstall()
    else:
        print("Invalid Choice.")                    