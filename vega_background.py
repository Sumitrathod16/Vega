import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def start_vega():

    os.chdir(BASE_DIR)

    from vega_app import VegaApp
    import customtkinter as ctk

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")

    app = VegaApp()
    app.mainloop()


if __name__ == "__main__":
    start_vega()