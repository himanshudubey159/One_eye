"""Entry point for the One Eye safety surveillance application."""

import tkinter as tk

from one_eye.ui import OneEyeApp


def main():
    root = tk.Tk()
    app = OneEyeApp(root)
    if getattr(app, "running", False):
        root.protocol("WM_DELETE_WINDOW", app.on_closing)
        root.mainloop()


if __name__ == "__main__":
    main()