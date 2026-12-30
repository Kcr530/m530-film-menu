# SPDX-License-Identifier: GPL-3.0-or-later
"""Ajoute les 6 modes Fujifilm aux 5 films, à partir des LUT officielles que TU télécharges.

    python ajouter_fujifilm.py gfx-eterna-55-3d-lut-v110.zip

Page de téléchargement : https://www.fujifilm-x.com/en-us/support/download/lut/ (pack GFX ETERNA 55)

Résultat : dossier Batch-11-films/Batch, à copier sur la carte SD. Garde les LUT et ce dossier
pour ton usage personnel : rien trouvé chez Fujifilm n'autorise leur redistribution.
"""
import os, sys, zipfile
from concurrent.futures import ProcessPoolExecutor

for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ.setdefault(_k, "1")
import numpy as np
from scipy.ndimage import map_coordinates

from m530 import kit, rendu as r

MODES = {"PROVIA": "PROVIA", "Velvia": "Velvia", "ASTIA": "ASTIA", "CLASSIC CHROME": "CLASSIC-CHROME",
         "REALA ACE": "REALA-ACE", "ACROS": "ACROS"}
# Rec.709 -> Rec.2020 (mêmes primaires que F-Gamut), en lumière linéaire
VERS_2020 = np.array([[.627404, .329283, .043313], [.069097, .919540, .011362], [.016391, .088013, .895595]])


def flog2(x):
    """Courbe F-Log2 publiée par Fujifilm."""
    return np.where(x >= .000889, .245281 * np.log10(5.555556 * np.maximum(x, 1e-6) + .064829) + .384316,
                    8.799461 * x + .092864)


def lire_cube(texte):
    n, v = 0, []
    for l in texte.splitlines():
        t = l.split()
        if t and t[0] == "LUT_3D_SIZE":
            n = int(t[1])
        elif len(t) == 3 and t[0][0] in "-.0123456789":
            v.append([float(x) for x in t])
    if n < 2 or len(v) != n ** 3:
        raise ValueError("fichier .cube incomplet")
    return np.array(v).reshape(n, n, n, 3)


def chercher(chemin):
    """Lit les 6 LUT F-Log2 en 33 points dans le zip, sans rien décompresser sur le disque."""
    with zipfile.ZipFile(chemin) as z:
        res = {}
        for nom, f in MODES.items():
            c = [i for i in z.infolist() if os.path.basename(i.filename).startswith(f"FLog2_to_{f}_33grid")]
            if len(c) != 1 or c[0].file_size > 20_000_000:
                raise SystemExit(f"LUT F-Log2 {f} (33 points) introuvable : prends le pack GFX ETERNA 55.")
            res[nom] = lire_cube(z.read(c[0]).decode("ascii", "replace"))
    return res


def appliquer(lut, v, ev):
    n = len(lut)
    q = (np.clip(flog2(v @ VERS_2020.T * 2 ** ev), 0, 1) * (n - 1))[..., ::-1].reshape(-1, 3).T
    return np.stack([map_coordinates(lut[..., k], q, order=1) for k in range(3)], -1).reshape(v.shape)


def calculer(a):
    nom, lut = a
    # exposition choisie pour qu'un gris moyen sorte à 138 sur 255, comme sur le M530
    essais = []
    for ev in np.arange(-1.5, 1.01, .05):
        gris, blanc = r.lin(appliquer(lut, np.array([[.184] * 3, [1.] * 3]), ev)) @ r.LUMA
        K = r.lin(np.array(.955)) / blanc
        essais.append((abs(float(r.enc(gris * K)) * 255 - 138), ev, K))
    _, ev, K = min(essais)
    cible = lambda v: np.clip(r.enc(r.lin(np.clip(appliquer(lut, v, ev), 0, 1)) * K), 0, 1)
    f, e = r.ajuster(cible, nom == "ACROS")
    return dict(nom=nom, **f), e


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    luts = chercher(sys.argv[1])
    films = kit.charger("films.json")["films"]
    print("Calcul des 6 modes, moins d'une minute en général...")
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as p:
        for f, e in p.map(calculer, luts.items()):
            print(f"  {f['nom']:15} écart moyen avec la LUT : {e:.1f}")
            films.append(f)
    cible = os.path.join("Batch-11-films", "Batch")
    kit.ecrire_dossier(cible, films)
    print(f"Terminé : copie le dossier {cible} à la racine de la carte SD.")


if __name__ == "__main__":
    main()
