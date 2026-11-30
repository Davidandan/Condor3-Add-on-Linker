# Condor3 Add-on Linker

Petit outil Windows pour **Condor 3** : passer d'un clic de « Condor d'origine » à un add-on
(mod, overlay…) et revenir, sans mélanger les fichiers des add-ons avec ceux de Condor.

## Principe

- Les add-ons sont rangés **hors** du dossier de Condor, un dossier par add-on, qui reproduit
  l'arborescence de Condor (ex. `Mon add-on\LibOVR.dll`, `Mon add-on\Effects\fx\...`).
- **Activer** un add-on pose des **liens symboliques** dans Condor. Un fichier d'origine remplacé
  est d'abord copié dans une réserve « Condor originaux » (vérifiée par empreinte SHA-256).
- **Condor d'origine** enlève tous les liens et remet les vrais fichiers d'origine, puis vérifie
  leurs empreintes (seulement les fichiers touchés par les add-ons : c'est rapide).
- Un journal permet de tout remettre après un plantage ou une coupure.
- Les mises à jour de Condor ou du hangar sont repérées ; l'outil demande avant de les accepter
  comme nouveaux originaux.
- Un petit veilleur avertit si Condor démarre avec un add-on actif (pour ne pas voler en ligne
  avec), puis s'éteint.

## Utilisation

- Windows 10/11, Python 3.12 (`pyw -3.12`), « Mode développeur » de Windows activé (liens
  symboliques sans droits administrateur).
- Lancer `Condor3 Add-on Linker.bat`. Au premier lancement : choisir le dossier de Condor, la
  réserve des originaux et la bibliothèque d'add-ons.
- Secours sans fenêtre : `REMETTRE CONDOR D'ORIGINE.bat`.
- Mode d'emploi complet : `A LIRE - MODE EMPLOI.txt`.

## Fichiers

- `moteur.py` : liens, réserve, empreintes, journal, mises à jour.
- `condor3_addon_linker.pyw` : la fenêtre.
- `veilleur.pyw` : l'avertissement au lancement de Condor.
- `theme.py` : thème clair / sombre selon Windows.
