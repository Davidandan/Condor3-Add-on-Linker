"""Condor3 Add-on Linker : la fenêtre (30/11/2026).

Une seule fonction : choisir la version de Condor (« Condor d'origine » ou un add-on) et
l'appliquer d'un clic. Voir moteur.py pour le principe, A LIRE.txt pour le mode d'emploi.
"""

import ctypes
import os
import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
import moteur  # noqa: E402
import theme   # noqa: E402

_MUTEX = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\Condor3AddonLinker_fenetre")
ALREADY = ctypes.windll.kernel32.GetLastError() == 183
GREEN, ORANGE, RED = "#3fb950", "#e3a03a", "#e5484d"


def start_watcher():
    """Lance le veilleur (une seule copie ; il s'éteint seul après l'avertissement)."""
    pyw = Path(sys.executable).with_name("pythonw.exe")
    subprocess.Popen([str(pyw if pyw.exists() else sys.executable), str(HERE / "veilleur.pyw")],
                     cwd=str(HERE), creationflags=0x00000008 | 0x00000200)   # détaché


class Setup(tk.Toplevel):
    """Premier lancement (ou « Changer les dossiers ») : les trois dossiers."""

    def __init__(self, root, cfg):
        super().__init__(root)
        self.title("Condor3 Add-on Linker — dossiers")
        self.result = None
        cfg = cfg or {"condor": r"C:\Condor3",
                      "originaux": r"C:\Mes Documents\CONDOR\Condor originaux",
                      "addons": r"C:\Mes Documents\CONDOR\Add-ons Condor"}
        f = ttk.Frame(self, padding=18)
        f.pack(fill="both", expand=True)
        ttk.Label(f, text="Où sont les dossiers ?", style="Title.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(f, style="Muted.TLabel", wraplength=620, justify="left", text=(
            "Les originaux de Condor et les add-ons restent HORS du dossier de Condor. "
            "Les deux derniers dossiers sont créés s'ils n'existent pas.")).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(2, 12))
        self.vars = {}
        rows = (("condor", "Dossier de Condor 3"), ("originaux", "Réserve « Condor originaux »"),
                ("addons", "Bibliothèque d'add-ons (un dossier par add-on)"))
        for i, (k, label) in enumerate(rows, start=2):
            ttk.Label(f, text=label).grid(row=i, column=0, sticky="w", padx=(0, 10), pady=4)
            v = self.vars[k] = tk.StringVar(value=cfg[k])
            ttk.Entry(f, textvariable=v, width=55).grid(row=i, column=1, sticky="ew", pady=4)
            ttk.Button(f, text="Parcourir…", command=lambda v=v: self._browse(v)).grid(row=i, column=2, padx=(8, 0))
        b = ttk.Frame(f)
        b.grid(row=6, column=0, columnspan=3, sticky="e", pady=(16, 0))
        ttk.Button(b, text="Annuler", command=self.destroy).pack(side="right", padx=(8, 0))
        ttk.Button(b, text="Valider", style="Accent.TButton", command=self._ok).pack(side="right")
        self.grab_set()

    def _browse(self, v):
        d = filedialog.askdirectory(parent=self, initialdir=v.get() or "C:\\")
        if d:
            v.set(str(Path(d)))

    def _ok(self):
        c, o, a = (Path(self.vars[k].get().strip()) for k in ("condor", "originaux", "addons"))
        if not (c / "Condor.exe").exists():
            messagebox.showerror("Dossiers", f"Condor.exe introuvable dans « {c} ».", parent=self)
            return
        for p in (o, a):
            try:
                inside = p.resolve().is_relative_to(c.resolve())
            except OSError:
                inside = False
            if inside:
                messagebox.showerror("Dossiers", f"« {p} » est DANS le dossier de Condor : choisissez un "
                                                 "dossier ailleurs.", parent=self)
                return
        if o.resolve() == a.resolve():
            messagebox.showerror("Dossiers", "La réserve et la bibliothèque doivent être deux dossiers "
                                             "différents.", parent=self)
            return
        moteur.save_config(str(c), str(o), str(a))
        self.result = True
        self.destroy()


class App:
    def __init__(self, root):
        self.root = root
        root.title("Condor3 Add-on Linker")
        self.c = theme.style_theme(root, ttk.Style(root), theme.windows_dark())
        ttk.Style(root).configure("Status.TLabel", font=("Segoe UI", 13, "bold"))
        k = root.winfo_fpixels("1i") / 96
        root.geometry(f"{int(760 * k)}x{int(620 * k)}")
        cfg = moteur.load_config()
        if cfg is None:
            # Premier lancement : seule la fenêtre des dossiers est visible (avant, la fenêtre
            # principale, encore vide, s'affichait en noir à côté)
            root.withdraw()
            s = Setup(root, None)
            root.wait_window(s)
            cfg = moteur.load_config()
            if cfg is None:
                root.destroy()
                return
            root.deiconify()
        self.m = moteur.Manager(cfg)
        self._build()
        self.refresh()
        root.after(300, self._startup_checks)

    # ---------------------------------------------------------- fenêtre
    def _build(self):
        c = self.c
        top = ttk.Frame(self.root, padding=(18, 14, 18, 6))
        top.pack(fill="x")
        ttk.Button(top, text="⚙  Réglages", command=self.settings).pack(side="right", anchor="n")
        self.status = ttk.Label(top, text="", style="Status.TLabel")
        self.status.pack(anchor="w")
        self.status2 = ttk.Label(top, text="", style="Muted.TLabel", wraplength=700, justify="left")
        self.status2.pack(anchor="w", pady=(2, 0))

        def section(title):
            ttk.Label(body, text=title.upper(), foreground=theme.INFO_BLUE[1],
                      font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(14, 2))
            ttk.Separator(body).pack(fill="x", pady=(0, 6))
        body = ttk.Frame(self.root, padding=(18, 0, 18, 0))
        body.pack(fill="x")
        section("Version de Condor")
        row = ttk.Frame(body)
        row.pack(fill="x")
        self.choice = tk.StringVar(value=moteur.ORIGINE)
        self.combo = ttk.Combobox(row, textvariable=self.choice, state="readonly", width=40)
        self.combo.pack(side="left")
        self.combo.bind("<<ComboboxSelected>>", lambda e: self._show_choice())
        self.apply_btn = ttk.Button(row, text="Appliquer", style="Accent.TButton", command=self.apply)
        self.apply_btn.pack(side="left", padx=10)
        self.detail = ttk.Label(body, text="", style="Muted.TLabel", wraplength=700, justify="left")
        self.detail.pack(anchor="w", pady=(6, 0))
        section("Bibliothèque d'add-ons")
        row = ttk.Frame(body)
        row.pack(fill="x")
        ttk.Button(row, text="Ajouter un add-on depuis un dossier…", command=self.add).pack(side="left")
        ttk.Button(row, text="Ouvrir la bibliothèque", command=lambda: os.startfile(self.m.addons)).pack(side="left", padx=8)
        ttk.Button(row, text="Actualiser", command=self.refresh).pack(side="left")
        section("Vérification")
        row = ttk.Frame(body)
        row.pack(fill="x")
        ttk.Button(row, text="Vérifier que Condor est d'origine", command=self.verify).pack(side="left")
        log = tk.Frame(self.root, bg=c["field"], highlightthickness=1, highlightbackground=c["border"])
        log.pack(side="bottom", fill="both", expand=True, padx=18, pady=(12, 14))
        self.log_text = tk.Text(log, height=7, bg=c["field"], fg=c["fg"], bd=0, font=("Segoe UI", 9),
                                padx=8, pady=6, state="disabled", wrap="word")
        self.log_text.pack(fill="both", expand=True)

    def log(self, msg):
        import time
        self.log_text.configure(state="normal")
        self.log_text.insert("end", time.strftime("%H:%M:%S  ") + msg + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")
        self.root.update_idletasks()

    # ---------------------------------------------------------- état
    def refresh(self):
        names = [moteur.ORIGINE] + self.m.list_addons()
        self.combo.configure(values=names)
        st = self.m.state()
        if st["actif"] and st["actif"] in names:
            self.choice.set(st["actif"])
        elif self.choice.get() not in names:
            self.choice.set(moteur.ORIGINE)
        if st["en_cours"]:
            self.status.configure(text="⚠  Opération interrompue", foreground=RED)
            self.status2.configure(text="Choisissez « Condor d'origine » et cliquez « Appliquer » pour tout remettre.")
        elif st["actif"]:
            self.status.configure(text=f"Add-on actif : {st['actif']} — vol en SOLO seulement", foreground=ORANGE)
            self.status2.configure(text="Avant de voler en ligne : « Condor d'origine », puis « Appliquer ».")
        elif st["origine_liens"]:
            self.status.configure(text="Condor d'origine EN LIENS (essai) — vol en solo conseillé", foreground=ORANGE)
            self.status2.configure(text="Réglage « Développement » : les originaux touchés sont des liens vers la "
                                        "réserve. Pour le vol en ligne, décochez-le dans ⚙ Réglages.")
        else:
            self.status.configure(text="Condor d'origine — prêt pour le vol en ligne", foreground=GREEN)
            self.status2.configure(text="Aucun add-on actif.")
        self._show_choice()

    def _show_choice(self):
        name = self.choice.get()
        if name == moteur.ORIGINE:
            self.detail.configure(text=(
                "Retire tous les liens d'add-ons et met les originaux EN LIENS vers la réserve "
                "(réglage d'essai « Développement »), puis vérifie leur empreinte.") if self.m.links_mode else
                "Retire tous les liens et remet les vrais fichiers d'origine, puis vérifie leur empreinte.")
            return
        try:
            d = self.m.describe(name)
        except OSError as e:
            self.detail.configure(text=f"Impossible de lire l'add-on : {e}")
            return
        parts = []
        if d["remplace"]:
            parts.append("Remplace (l'original part en réserve) : " + ", ".join(d["remplace"][:6]) +
                         (" …" if len(d["remplace"]) > 6 else ""))
        if d["ajoute"]:
            parts.append("Ajoute : " + ", ".join(d["ajoute"][:6]) + (" …" if len(d["ajoute"]) > 6 else ""))
        self.detail.configure(text="\n".join(parts) or "Add-on vide.")

    def _startup_checks(self):
        st = self.m.state()
        if st["en_cours"] and messagebox.askyesno(
                "Opération interrompue", "Une opération a été interrompue (plantage, coupure…).\n\n"
                "Remettre Condor d'origine maintenant ?", parent=self.root):
            self._do(lambda: self.m.restore(self.log))
        elif st["actif"]:
            start_watcher()                          # au cas où il ne tournerait plus
        else:
            self.check_updates()
        if not moteur.symlinks_allowed(self.m.orig):
            self.log("Windows refuse les liens symboliques : activez le « Mode développeur » "
                     "(Paramètres > Système > Espace développeurs).")
            if messagebox.askyesno("Mode développeur", "Windows refuse encore les liens symboliques.\n\n"
                                   "Ouvrir la page des Paramètres pour activer le « Mode développeur » ?",
                                   parent=self.root):
                os.startfile("ms-settings:developers")

    # ---------------------------------------------------------- actions
    def _do(self, action):
        self.root.configure(cursor="watch")
        self.apply_btn.state(["disabled"])
        try:
            action()
        except moteur.Problem as e:
            self.log(str(e))
            messagebox.showwarning("Condor3 Add-on Linker", str(e), parent=self.root)
        except Exception as e:
            self.log(f"Erreur : {e}")
            messagebox.showerror("Condor3 Add-on Linker", f"Erreur inattendue :\n{e}", parent=self.root)
        finally:
            self.root.configure(cursor="")
            self.apply_btn.state(["!disabled"])
            self.refresh()

    def apply(self):
        name = self.choice.get()
        ask = lambda q: messagebox.askyesno("Question", q, parent=self.root)   # noqa: E731
        if name == moteur.ORIGINE:
            self._do(lambda: self.m.restore(self.log))
        else:
            def go():
                self.m.activate(name, ask=ask, log=self.log)
                start_watcher()
            self._do(go)

    def check_updates(self) -> bool:
        """Mise à jour de Condor ou du hangar repérée : on PRÉVIENT et on DEMANDE (jamais seul)."""
        items = self.m.pending_updates()
        if not items:
            return False
        lines = "\n".join(f"  • {rel} ({kind})" for rel, kind in items[:12]) + \
                (f"\n  … et {len(items) - 12} autre(s)" if len(items) > 12 else "")
        self.log(f"Mise à jour de Condor repérée : {len(items)} fichier(s) d'origine ont changé.")
        if messagebox.askyesno(
                "Mise à jour de Condor", "Des fichiers d'origine de Condor ont changé depuis leur mise en "
                f"réserve (mise à jour de Condor ou du hangar ?) :\n\n{lines}\n\n"
                "Accepter ces nouvelles versions comme fichiers d'origine ?\n"
                "(Oui : la réserve est mise à jour. Non : rien ne change, la question reviendra.)",
                parent=self.root):
            self._do(lambda: self.m.accept_updates(items, self.log))
        else:
            self.log("Mise à jour non acceptée pour l'instant.")
        return True

    def verify(self):
        if self.check_updates():
            return
        ok, problems = self.m.verify()
        if ok:
            self.log("Vérification : Condor est d'origine (fichiers touchés par les add-ons relus).")
        else:
            self.log("Vérification : " + " ; ".join(problems))

    def add(self):
        src = filedialog.askdirectory(parent=self.root, title="Dossier de l'add-on (rangé comme le dossier de Condor)")
        if not src:
            return
        src = Path(src)
        name = simpledialog.askstring("Nom de l'add-on", "Nom affiché dans la liste :", initialvalue=src.name,
                                      parent=self.root)
        if not name or not name.strip():
            return
        name = name.strip()
        if name == moteur.ORIGINE or any(ch in name for ch in '\\/:*?"<>|'):
            messagebox.showwarning("Nom de l'add-on", "Ce nom n'est pas possible.", parent=self.root)
            return
        self._do(lambda: (self.m.import_addon(src, name), self.log(f"Add-on ajouté : {name}")))

    def change_folders(self, parent=None):
        st = self.m.state()
        if st["actif"] or st["en_cours"] or st["origine_liens"]:
            messagebox.showinfo("Dossiers", "Remettez d'abord « Condor d'origine » avec les vrais fichiers "
                                            "(réglage « Développement » décoché).", parent=parent or self.root)
            return False
        s = Setup(parent or self.root, moteur.load_config())
        self.root.wait_window(s)
        if s.result:
            self.m = moteur.Manager(moteur.load_config())
            self.refresh()
        return bool(s.result)

    # ---------------------------------------------------------- roue crantée
    def settings(self):
        win = tk.Toplevel(self.root)
        win.title("Réglages")
        win.transient(self.root)
        f = ttk.Frame(win, padding=18)
        f.pack(fill="both", expand=True)

        def section(title):
            ttk.Label(f, text=title.upper(), foreground=theme.INFO_BLUE[1],
                      font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(4, 2))
            ttk.Separator(f).pack(fill="x", pady=(0, 6))
        section("Dossiers")
        paths = ttk.Label(f, style="Muted.TLabel", justify="left")
        paths.pack(anchor="w")

        def show_paths():
            paths.configure(text=f"Condor : {self.m.condor}\nRéserve « Condor originaux » : {self.m.orig}\n"
                                 f"Bibliothèque d'add-ons : {self.m.addons}")
        show_paths()
        ttk.Button(f, text="Changer les dossiers…",
                   command=lambda: self.change_folders(win) and show_paths()).pack(anchor="w", pady=(6, 14))
        section("Développement")
        links = tk.BooleanVar(value=self.m.links_mode)
        ttk.Checkbutton(f, text="  En « Condor d'origine » : originaux en liens vers la réserve (essai)",
                        variable=links, command=lambda: self._toggle_links(links, win)).pack(anchor="w")
        ttk.Label(f, style="Muted.TLabel", wraplength=560, justify="left", text=(
            "Décoché (conseillé) : les VRAIS fichiers d'origine sont remis dans Condor.\n"
            "Coché : les originaux touchés par les add-ons restent des liens symboliques vers la réserve "
            "(rien n'est recopié). Le contenu est identique, mais ce sont des liens : un anti-triche "
            "pourrait le voir. Pour essayer en solo seulement ; décochez avant de voler en ligne."
        )).pack(anchor="w", padx=(30, 0), pady=(4, 0))
        ttk.Button(f, text="Fermer", command=win.destroy).pack(anchor="e", pady=(16, 0))

    def _toggle_links(self, var, win):
        moteur.set_option("origine_en_liens", bool(var.get()))
        self.m = moteur.Manager(moteur.load_config())
        st = self.m.state()
        mode = "originaux en liens" if var.get() else "vrais fichiers d'origine"
        self.log(f"Réglage « Développement » : {mode}.")
        if not st["actif"] and not st["en_cours"] and (st["origine_liens"] or var.get()) and \
                messagebox.askyesno("Réglages", f"Appliquer maintenant à Condor d'origine ({mode}) ?\n"
                                                "(Condor doit être fermé.)", parent=win):
            self._do(lambda: self.m.restore(self.log))
        self.refresh()


if __name__ == "__main__":
    if ALREADY:
        r = tk.Tk()
        r.withdraw()
        messagebox.showinfo("Condor3 Add-on Linker", "Condor3 Add-on Linker est déjà ouvert.")
        os._exit(0)
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    App(root)
    try:
        root.mainloop()
    finally:
        os._exit(0)
