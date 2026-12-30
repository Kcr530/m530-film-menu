# Menu de films pour le Kodak EasyShare M530

*[English version](README.en.md)*

Ce projet ajoute des rendus de film au réglage **Mode couleur** du Kodak EasyShare M530. Tout se charge depuis la carte SD, à chaque allumage. **Rien n'est installé dans l'appareil** : on éteint, on enlève le dossier `Batch`, et il redevient comme avant.

![Simulation des 5 films](exemples/simulation-colorado.jpg)

*Simulation sur ordinateur à partir d'une photo libre de droits. Ce n'est pas une photo prise avec le M530.* D'autres simulations sont dans [exemples](exemples).

| Prêts à l'emploi | À calculer toi-même ([explications](#ajouter-les-6-modes-fujifilm)) |
|---|---|
| Gold 200, Portra 400, Kodachrome 64, Vision3 500T, Fuji C200 | PROVIA, Velvia, ASTIA, CLASSIC CHROME, REALA ACE, ACROS |

## À lire avant de commencer

- **Firmware 1.60 seulement.** Les adresses en mémoire changent d'une version et d'un modèle à l'autre. Les scripts contrôlent plusieurs valeurs avant d'écrire et s'arrêtent si elles ne correspondent pas, mais ne compte pas dessus : n'essaie pas sur une autre version.
- Un script peut figer l'appareil. Dans ce cas, retire la batterie et la carte, supprime `Batch` depuis un ordinateur, puis rallume.
- Utilise ce projet à tes risques. Il est fourni sans garantie.

**État des essais :** la version à 11 films a été essayée sur un seul M530, à ISO 80. La version à 5 films de ce dépôt utilise le même code. Elle est vérifiée dans un émulateur, **pas encore sur un appareil**. ISO 800 et plus n'a pas été essayé.

### Vérifier la version du firmware

1. Crée un dossier vide nommé `HiddenMenu` à la racine de la carte SD.
2. Sur l'appareil : Menu > Configuration (*Setup*) > À propos de (*About*), puis maintiens **Supprimer** (*Delete*) et appuie sur **droite**.
3. Ouvre `FIRMWARE VERSION`. La ligne `MAIN` doit afficher **1.6000**.
4. Quitte ce menu. **N'ouvre pas `NAND TOOL`** : il contient des commandes qui effacent le firmware.

## Installer

1. Éteins l'appareil et mets la carte SD dans un ordinateur.
2. Copie le dossier [`carte-sd/Batch`](carte-sd/Batch) à la racine de la carte, à côté de `DCIM`. Tu dois obtenir `Batch\BatchScripts.txt`, et non `Batch\Batch\...`.
3. Éjecte la carte, remets-la dans l'appareil et allume-le, USB débranché.
4. Attends une minute sans toucher aux boutons.
5. Passe en mode **P**, puis Menu > **Mode couleur**, et choisis ton film.

À savoir :

- L'écran garde ses couleurs normales avant la prise. Seule la photo enregistrée prend le rendu.
- Le choix est oublié à l'extinction. Le dossier `Batch` doit rester sur la carte.
- Il n'y a ni grain ni halo : le rendu porte sur les couleurs et le contraste.

**Enlever :** éteins l'appareil et supprime `Batch` de la carte.

**Si les films n'apparaissent pas :** regarde les fichiers `.LOG` créés dans `Batch`. `MENU.LOG` doit contenir 8 valeurs, `LISTES.LOG` 11 et `FIN.LOG` 4. S'il en manque, un contrôle a échoué et le menu ne s'est pas accroché.

## Ajouter les 6 modes Fujifilm

Ces modes sont calculés à partir des LUT officielles de Fujifilm. Je n'ai trouvé aucun texte qui autorise à les redistribuer, donc ni les LUT ni les réglages obtenus ne sont dans ce dépôt. Tu peux les calculer chez toi, pour ton usage personnel :

1. Installe [Python](https://www.python.org/downloads/) 3.10 ou plus récent.
2. Télécharge le pack **GFX ETERNA 55** sur la [page des LUT de Fujifilm](https://www.fujifilm-x.com/en-us/support/download/lut/). Laisse-le en `.zip`.
3. Ouvre un terminal dans le dossier du projet, puis lance :

   ```
   pip install -r requirements.txt
   python ajouter_fujifilm.py chemin/vers/gfx-eterna-55-3d-lut-v110.zip
   ```

4. Remplace le dossier `Batch` de la carte par `Batch-11-films/Batch`.

Garde ce dossier pour toi : ne le publie pas.

## Comment ça marche

L'appareil sait exécuter des scripts rangés dans `Batch`. Ceux-ci placent un petit programme en mémoire vive, vérifient sa somme de contrôle, puis ajoutent les films aux deux listes « Mode couleur ». Chaque film est une matrice de couleur 3x3 et une courbe de contraste, ajustées pour approcher un modèle de film. C'est donc une approximation, pas une copie exacte.

Les détails et les adresses sont dans [docs/firmware.md](docs/firmware.md).

| Fichier | Rôle |
|---|---|
| `carte-sd/Batch` | scripts prêts à copier, 5 films |
| `ajouter_fujifilm.py` | fabrique la version à 11 films |
| `m530/films.json` | réglages des 5 films |
| `m530/kit.py` | fabrique les scripts de la carte (`python -m m530.kit`) |
| `m530/rendu.py` | ajuste un rendu à ce que l'appareil sait faire |
| `outils/menu.S` | code source du menu |
| `outils/` | reconstruction, émulateur, essais, planches d'exemple |

## Licences

- Code : [GPL-3.0-or-later](LICENSE).
- Réglages des 5 films, y compris ceux contenus dans `carte-sd/Batch`, et images simulées : [CC BY-SA 4.0](LICENSES/SPEKTRAFILM_LICENSE.txt), dérivés de [spektrafilm](https://github.com/andreavolpato/spektrafilm) d'Andrea Volpato.
- Crédits complets : [CREDITS.md](CREDITS.md).

Projet indépendant, sans lien avec Kodak ni Fujifilm. Les noms de films et de marques appartiennent à leurs propriétaires et servent seulement à décrire les rendus visés.
