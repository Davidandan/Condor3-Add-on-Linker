"""Condor3 Add-on Linker : le moteur (sans fenêtre).

Principe (décidé avec le pilote le 30/11/2026) :
- Condor reste dans son dossier (C:\\Condor3). Les add-ons sont rangés AILLEURS, un dossier par
  add-on, qui reproduit l'arborescence de Condor (ex. « Overlay Condor\\LibOVR.dll »).
- ACTIVER un add-on : pour chaque fichier de l'add-on, un LIEN SYMBOLIQUE est posé dans Condor.
  Si Condor a déjà un fichier à cet endroit (ex. LibOVR.dll), l'original est d'abord copié dans la
  réserve « Condor originaux » (vérifié par empreinte), puis retiré de Condor.
  Un dossier entier qui n'existe pas dans Condor (ex. un nouveau paysage) = un seul lien de dossier.
- CONDOR D'ORIGINE : tous les liens sont enlevés et les VRAIS fichiers d'origine sont remis en
  place (pas de lien), puis tout est vérifié par empreinte. Seuls les fichiers touchés par des
  add-ons sont vérifiés : c'est rapide.
- Chaque opération est notée tout de suite dans « etat.json » (dossier de la réserve) : après un
  plantage ou une coupure, « Condor d'origine » sait tout défaire.

Ligne de commande (secours, sans fenêtre) :  pyw -3.12 moteur.py --origine
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import sys
from ctypes import wintypes
from pathlib import Path

CONFIG = Path(os.environ.get("APPDATA", Path.home())) / "Condor3AddonLinker" / "config.json"
_OLD_CONFIG = Path(os.environ.get("APPDATA", Path.home())) / "GestionnaireAddonsCondor" / "config.json"
if not CONFIG.exists() and _OLD_CONFIG.exists():          # ancien nom (avant le 30/11/2026) : réglages repris
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_bytes(_OLD_CONFIG.read_bytes())
ORIGINE = "Condor d'origine"


# ------------------------------------------------------------------ réglages
def load_config() -> dict | None:
    try:
        c = json.loads(CONFIG.read_text(encoding="utf-8"))
        if all(c.get(k) for k in ("condor", "originaux", "addons")):
            return c
    except (OSError, ValueError):
        pass
    return None


def save_config(condor: str, originaux: str, addons: str):
    old = load_config() or {}
    old.update({"condor": condor, "originaux": originaux, "addons": addons})
    _write_config(old)


def set_option(key: str, value):
    """Réglage de la roue crantée (ex. « origine_en_liens »)."""
    cfg = load_config() or {}
    cfg[key] = value
    _write_config(cfg)


def _write_config(cfg: dict):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=1, ensure_ascii=False), encoding="utf-8")


# ------------------------------------------------------------------ outils
def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def condor_running() -> bool:
    """Condor.exe est-il lancé ? (lecture de la liste des programmes, sans rien installer)."""
    psapi, k32 = ctypes.windll.psapi, ctypes.windll.kernel32
    pids = (wintypes.DWORD * 4096)()
    got = wintypes.DWORD()
    if not psapi.EnumProcesses(pids, ctypes.sizeof(pids), ctypes.byref(got)):
        return False
    for pid in pids[:got.value // ctypes.sizeof(wintypes.DWORD)]:
        h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            continue
        try:
            buf = ctypes.create_unicode_buffer(520)
            size = wintypes.DWORD(520)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) and \
                    buf.value.lower().endswith("\\condor.exe"):
                return True
        finally:
            k32.CloseHandle(h)
    return False


def symlinks_allowed(folder: Path) -> bool:
    """Windows autorise-t-il les liens symboliques (Mode développeur) ?"""
    folder.mkdir(parents=True, exist_ok=True)
    t, l = folder / "_essai_lien_cible.tmp", folder / "_essai_lien.tmp"
    try:
        t.write_text("x")
        if l.is_symlink() or l.exists():
            l.unlink()
        os.symlink(t, l)
        return True
    except OSError:
        return False
    finally:
        for p in (l, t):
            try:
                p.unlink()
            except OSError:
                pass


class Problem(Exception):
    """Erreur expliquée en français pour le pilote."""


# ------------------------------------------------------------------ le gestionnaire d'add-ons
class Manager:
    def __init__(self, cfg: dict):
        self.condor = Path(cfg["condor"])
        self.orig = Path(cfg["originaux"])
        self.addons = Path(cfg["addons"])
        self.orig.mkdir(parents=True, exist_ok=True)
        self.addons.mkdir(parents=True, exist_ok=True)
        self.state_file = self.orig / "etat.json"
        self.prints_file = self.orig / "empreintes.json"
        # RÉGLAGE DE DÉVELOPPEMENT (30/11/2026, essai) : en « Condor d'origine », les originaux
        # touchés par des add-ons sont des LIENS vers la réserve au lieu des vrais fichiers.
        # Décoché par défaut : vrais fichiers (le plus sûr pour le vol en ligne).
        self.links_mode = bool(cfg.get("origine_en_liens", False))

    # ---------------------------------------------------------- fichiers d'état
    def state(self) -> dict:
        try:
            s = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            s = {}
        for k, v in (("actif", None), ("en_cours", False), ("liens", []), ("remplaces", []),
                     ("dossiers_crees", []), ("origine_liens", [])):
            s.setdefault(k, v)
        return s

    def _save_state(self, s: dict):
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.state_file)

    def prints(self) -> dict:
        try:
            return json.loads(self.prints_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_prints(self, p: dict):
        tmp = self.prints_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(p, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.prints_file)

    # ---------------------------------------------------------- bibliothèque
    def list_addons(self) -> list[str]:
        return sorted(d.name for d in self.addons.iterdir()
                      if d.is_dir() and not d.name.startswith(("_", ".")))

    def entries(self, name: str) -> list[tuple[str, Path, bool]]:
        """[(chemin relatif, source, est_un_dossier)] : un dossier absent de Condor = un seul lien."""
        root = self.addons / name
        out = []

        def walk(src: Path, rel: str):
            for child in sorted(src.iterdir()):
                r = f"{rel}\\{child.name}" if rel else child.name
                if child.is_dir():
                    # Un dossier qui existe VRAIMENT dans Condor : on regarde dedans. S'il n'existe
                    # pas, ou si c'est un lien posé par l'outil : un seul lien de dossier.
                    t = self.condor / r
                    if t.exists() and not t.is_symlink():
                        walk(child, r)
                    else:
                        out.append((r, child, True))
                else:
                    out.append((r, child, False))
        if root.is_dir():
            walk(root, "")
        return out

    def describe(self, name: str) -> dict:
        """Ce que fait un add-on : fichiers qui remplacent un original, fichiers / dossiers ajoutés."""
        rep, add = [], []
        st, prints = self.state(), self.prints()
        if st["actif"] == name and not st["en_cours"]:          # déjà actif : on lit ce qui a été fait
            for rel in st["liens"]:
                is_dir = (self.addons / name / rel).is_dir()
                (rep if rel in st["remplaces"] else add).append(rel + ("\\" if is_dir else ""))
            return {"remplace": rep, "ajoute": add}
        for rel, src, is_dir in self.entries(name):
            original = rel in prints or rel in st["remplaces"] or \
                ((self.condor / rel).exists() and not (self.condor / rel).is_symlink())
            (rep if (original and not is_dir) else add).append(rel + ("\\" if is_dir else ""))
        return {"remplace": rep, "ajoute": add}

    def import_addon(self, src: Path, name: str):
        dest = self.addons / name
        if dest.exists():
            raise Problem(f"Un add-on « {name} » existe déjà dans la bibliothèque.")
        shutil.copytree(src, dest)

    # ---------------------------------------------------------- vérifications
    def checks(self):
        if condor_running():
            raise Problem("Condor est ouvert. Fermez Condor, puis recommencez.")
        if not symlinks_allowed(self.orig):
            raise Problem("Windows refuse les liens symboliques : activez le « Mode développeur » "
                          "(Paramètres > Système > Espace développeurs), puis recommencez.")

    # ---------------------------------------------------------- activer
    def activate(self, name: str, ask=lambda question: False, log=print):
        """Pose les liens de l'add-on « name ». ask(question) -> bool pour les questions au pilote."""
        if name == ORIGINE:
            return self.restore(log)
        self.checks()
        if self.state()["actif"] or self.state()["en_cours"]:
            self.restore(log)
        ents = self.entries(name)
        if not ents:
            raise Problem(f"L'add-on « {name} » est vide.")
        prev_links = self.state()["origine_liens"]          # originaux en liens (réglage d'essai)
        s = {"actif": name, "en_cours": True, "liens": [], "remplaces": [], "dossiers_crees": [],
             "origine_liens": list(prev_links)}
        self._save_state(s)
        prints = self.prints()
        try:
            for rel, src, is_dir in ents:
                target = self.condor / rel
                if target.is_symlink() and rel in prev_links and not is_dir:
                    # Original en lien vers la réserve : la réserve est déjà là, on retire le lien.
                    if not (self.orig / rel).exists() or sha256(self.orig / rel) != prints.get(rel, {}).get("sha256"):
                        raise Problem(f"La réserve de « {rel} » ne correspond pas à son empreinte.")
                    s["remplaces"].append(rel)
                    self._save_state(s)
                    os.unlink(target)
                elif target.is_symlink():
                    raise Problem(f"{rel} est déjà un lien dans Condor (pas posé par cet outil).")
                elif target.exists() and not is_dir:
                    self._keep_original(rel, target, prints, ask, log)
                    s["remplaces"].append(rel)
                    self._save_state(s)                     # noté AVANT de retirer l'original
                    target.unlink()
                # dossiers parents manquants
                missing = []
                p = target.parent
                while not p.exists():
                    missing.append(p)
                    p = p.parent
                for p in reversed(missing):
                    p.mkdir()
                    s["dossiers_crees"].append(str(p.relative_to(self.condor)))
                    self._save_state(s)
                os.symlink(src, target, target_is_directory=is_dir)
                s["liens"].append(rel)
                self._save_state(s)
            s["en_cours"] = False
            self._save_state(s)
            log(f"« {name} » activé : {len(s['liens'])} lien(s), {len(s['remplaces'])} original(aux) en réserve.")
        except Exception:
            log("Problème pendant l'activation : retour à Condor d'origine.")
            self.restore(log)
            raise

    def _keep_original(self, rel, target: Path, prints: dict, ask, log):
        """Copie l'original de Condor dans la réserve (vérifié), ou vérifie la copie déjà faite."""
        h = sha256(target)
        known = prints.get(rel)
        dest = self.orig / rel
        if known and known["sha256"] == h and dest.exists() and sha256(dest) == h:
            return                                          # réserve déjà à jour
        if known and known["sha256"] != h:
            if not ask(f"Le fichier d'origine de Condor « {rel} » a changé depuis la dernière fois "
                       "(mise à jour de Condor ?).\n\nGarder cette nouvelle version comme fichier "
                       "d'origine ?"):
                raise Problem(f"Arrêté : « {rel} » a changé et n'a pas été accepté comme original.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".copie")
        shutil.copy2(target, tmp)
        if sha256(tmp) != h:
            tmp.unlink()
            raise Problem(f"La copie de réserve de « {rel} » est fausse : rien n'a été changé pour ce fichier.")
        os.replace(tmp, dest)
        prints[rel] = {"sha256": h, "taille": target.stat().st_size}
        self._save_prints(prints)
        log(f"Original mis en réserve : {rel}")

    # ---------------------------------------------------------- Condor d'origine
    def restore(self, log=print, as_links=None):
        """Enlève tous les liens d'add-ons et remet les originaux, puis vérifie.
        as_links (réglage « Développement ») : originaux en LIENS vers la réserve au lieu des vrais
        fichiers. Par défaut : le réglage de la roue crantée (décoché = vrais fichiers)."""
        if as_links is None:
            as_links = self.links_mode
        if condor_running():
            raise Problem("Condor est ouvert. Fermez Condor, puis recommencez.")
        s = self.state()
        s["en_cours"] = True
        self._save_state(s)
        prints = self.prints()
        for rel in reversed(s["liens"]):
            p = self.condor / rel
            if p.is_symlink():
                (os.rmdir if p.is_dir() else os.unlink)(p)
        touched = list(dict.fromkeys(s["remplaces"] + s["origine_liens"]))
        for rel in touched:
            p, src = self.condor / rel, self.orig / rel
            want = prints.get(rel, {}).get("sha256")
            if not src.exists() and not (p.exists() and not p.is_symlink()):
                raise Problem(f"Original introuvable dans la réserve : {rel}. Rien n'est perdu ailleurs : "
                              f"vérifiez le dossier « {self.orig} ».")
            if src.exists() and want and sha256(src) != want:
                raise Problem(f"La réserve de « {rel} » ne correspond pas à son empreinte.")
            if as_links:
                if p.is_symlink() and Path(os.path.realpath(p)) == Path(os.path.realpath(src)):
                    continue                                # déjà un lien vers la réserve
                if p.is_symlink() or p.exists():
                    os.unlink(p)
                os.symlink(src, p)
                continue
            if p.is_symlink():
                os.unlink(p)
            if p.exists() and want and sha256(p) == want:
                continue
            tmp = p.with_name(p.name + ".remise")
            shutil.copy2(src, tmp)
            if want and sha256(tmp) != want:
                tmp.unlink()
                raise Problem(f"La copie d'origine de « {rel} » ne correspond pas à son empreinte.")
            os.replace(tmp, p)
        for rel in reversed(s["dossiers_crees"]):
            p = self.condor / rel
            try:
                p.rmdir()                                   # seulement s'il est vide
            except OSError:
                pass
        was = s["actif"]
        self._save_state({"actif": None, "en_cours": False, "liens": [], "remplaces": [], "dossiers_crees": [],
                          "origine_liens": touched if as_links else []})
        ok, problems = self.verify()
        if was:
            log(f"« {was} » désactivé.")
        if not ok:
            log("Condor remis, mais la vérification signale : " + " ; ".join(problems))
        elif as_links and touched:
            log(f"Condor d'origine EN LIENS (essai) : {len(touched)} original(aux) en lien vers la réserve. "
                "Vol en solo conseillé.")
        else:
            log("Condor d'origine vérifié : prêt pour le vol en ligne.")
        return ok, problems

    # ---------------------------------------------------------- mises à jour de Condor
    def pending_updates(self) -> list[tuple[str, str]]:
        """Originaux de la réserve qui ne correspondent plus à Condor (mise à jour de Condor ou du
        hangar). Seulement en « Condor d'origine ». [(chemin, « modifié » | « supprimé »)]"""
        s = self.state()
        if s["actif"] or s["en_cours"]:
            return []
        out = []
        for rel, info in self.prints().items():
            p = self.condor / rel
            if not p.exists():
                out.append((rel, "supprimé"))
            elif p.stat().st_size != info["taille"] or sha256(p) != info["sha256"]:
                out.append((rel, "modifié"))
        return out

    def accept_updates(self, items, log=print):
        """Le pilote a accepté : les nouvelles versions de Condor deviennent les originaux de la
        réserve (copie vérifiée), les fichiers supprimés par la mise à jour sortent de la réserve."""
        if condor_running():
            raise Problem("Condor est ouvert. Fermez Condor, puis recommencez.")
        prints, s = self.prints(), self.state()
        for rel, kind in items:
            p, dest = self.condor / rel, self.orig / rel
            if kind == "supprimé":
                prints.pop(rel, None)
                if p.is_symlink():
                    os.unlink(p)
                if rel in s["origine_liens"]:
                    s["origine_liens"].remove(rel)
                if dest.exists():
                    old = dest.with_name(dest.name + ".ancien")
                    os.replace(dest, old)           # gardé à côté, au cas où
                log(f"Mise à jour acceptée : {rel} n'existe plus dans Condor.")
                continue
            if p.is_symlink():                      # la mise à jour a écrit à travers le lien
                h = sha256(dest)
                size = dest.stat().st_size
            else:
                h = sha256(p)
                dest.parent.mkdir(parents=True, exist_ok=True)
                tmp = dest.with_name(dest.name + ".copie")
                shutil.copy2(p, tmp)
                if sha256(tmp) != h:
                    tmp.unlink()
                    raise Problem(f"Copie de réserve fausse pour « {rel} » : rien n'a été changé.")
                os.replace(tmp, dest)
                size = p.stat().st_size
            prints[rel] = {"sha256": h, "taille": size}
            log(f"Mise à jour acceptée : nouvelle version d'origine de {rel}.")
        self._save_prints(prints)
        self._save_state(s)

    # ---------------------------------------------------------- vérification rapide
    def verify(self) -> tuple[bool, list[str]]:
        """Condor est-il d'origine ? Seuls les fichiers touchés par des add-ons sont relus."""
        problems = []
        s = self.state()
        if s["en_cours"]:
            problems.append("une opération a été interrompue")
        if s["actif"]:
            problems.append(f"add-on actif : {s['actif']}")
        addons_root = Path(os.path.realpath(self.addons))
        for rel, info in self.prints().items():
            p = self.condor / rel
            if p.is_symlink():
                # Lien vers la réserve (réglage « Développement ») : accepté s'il mène au bon original
                if rel in s["origine_liens"] and not s["actif"] and \
                        Path(os.path.realpath(p)) == Path(os.path.realpath(self.orig / rel)) and \
                        sha256(p) == info["sha256"]:
                    continue
                if not s["actif"]:
                    problems.append(f"{rel} est un lien")
            elif not p.exists():
                problems.append(f"{rel} manque")
            elif p.stat().st_size != info["taille"] or sha256(p) != info["sha256"]:
                problems.append(f"{rel} n'est pas l'original")
        prints = self.prints()
        for name in self.list_addons():
            for rel, src, is_dir in self.entries(name):
                p = self.condor / rel
                if p.is_symlink():
                    if Path(os.path.realpath(p)).is_relative_to(addons_root):
                        problems.append(f"lien de l'add-on « {name} » encore présent : {rel}")
                elif not is_dir and rel not in prints and p.exists() and \
                        p.stat().st_size == src.stat().st_size and sha256(p) == sha256(src):
                    problems.append(f"« {name} » semble installé à la main : {rel}")
        return (not problems), problems


# ------------------------------------------------------------------ secours en ligne de commande
if __name__ == "__main__":
    if "--origine" in sys.argv:
        cfg = load_config()
        if cfg is None:
            print("Outil pas encore réglé : rien à remettre.")
            sys.exit(0)
        try:
            ok, pb = Manager(cfg).restore()
            sys.exit(0 if ok else 1)
        except Problem as e:
            print(e)
            sys.exit(2)
