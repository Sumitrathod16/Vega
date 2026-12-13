import os
import logging
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr

BASE_DIR = Path(__file__).resolve().parent
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

LOG_FILE = LOG_DIR / "vega_startup.log"

def start_vega():
    os.chdir(BASE_DIR)
    
    logging.basicConfig(
        filename = LOG_FILE,
        level = logging.INFO,
        format ="%(asctime)s - %(levelname)s - %(message)s"

    )
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as log_file:
            with redirect_stdout(log_file), redirect_stderr(log_file):
                print("\n Starting VEGA background service...")
                from listener import main
                main()
    except Exception:
        logging.exception("VEGA startup failed.")

if __name__ == "__main__":
    start_vega()                    