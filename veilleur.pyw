"""Veilleur : averti quand Condor démarre avec un add-on actif (décidé avec le pilote le 30/11/2026).

- Lancé par Condor3 Add-on Linker quand un add-on est activé ; une seule copie à la fois.
- Il regarde toutes les 2 secondes si Condor.exe est lancé.
- Condor lancé avec un add-on actif : petite fenêtre d'AVERTISSEMENT (elle ne change rien,
  elle ne prend pas le clavier à Condor). « J'ai compris » : le veilleur s'éteint.
- Plus d'add-on actif (Condor d'origine remis) : il s'éteint tout seul.
"""

import ctypes
import os
import sys
import time
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import moteur  # noqa: E402

_MUTEX = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\Condor3AddonLinker_veilleur")
if ctypes.windll.kernel32.GetLastError() == 183:
    os._exit(0)                                   # déjà un veilleur en route


def active_addon():
    cfg = moteur.load_config()
    if cfg is None:
        return None
    try:
        return moteur.Manager(cfg).state()["actif"]
    except Exception:
        return None


def warn(name):
    import theme
    from tkinter import ttk
    root = tk.Tk()
    root.withdraw()
    theme.style_theme(root, ttk.Style(root), theme.windows_dark())
    root.title("Condor : add-on actif")
    root.attributes("-topmost", True)
    root.resizable(False, False)
    f = ttk.Frame(root, padding=(22, 18))
    f.pack()
    ttk.Label(f, text="⚠  Condor démarre avec un add-on actif", foreground=theme.ORANGE,
              font=("Segoe UI", 13, "bold")).pack(anchor="w")
    ttk.Label(f, text=f"Add-on actif : {name}", font=("Segoe UI", 11)).pack(anchor="w", pady=(10, 4))
    ttk.Label(f, justify="left", wraplength=460, text=(
        "Pour un vol en solo, tout va bien.\n\n"
        "Pour voler EN LIGNE : quittez Condor, ouvrez Condor3 Add-on Linker, choisissez "
        "« Condor d'origine » et cliquez « Appliquer », puis relancez Condor."
    )).pack(anchor="w")
    ttk.Button(f, text="J'ai compris", style="Accent.TButton", command=root.destroy).pack(anchor="e", pady=(16, 0))
    root.update_idletasks()
    w, h = root.winfo_reqwidth(), root.winfo_reqheight()
    root.geometry(f"+{(root.winfo_screenwidth() - w) // 2}+{(root.winfo_screenheight() - h) // 3}")
    root.update_idletasks()
    hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
    ctypes.windll.user32.ShowWindow(hwnd, 4)       # affichée SANS prendre le clavier à Condor
    root.mainloop()


while True:
    name = active_addon()
    if not name:
        break                                      # Condor d'origine : plus rien à surveiller
    if moteur.condor_running():
        warn(name)
        break                                      # approuvé : le veilleur s'éteint
    time.sleep(2)
os._exit(0)
