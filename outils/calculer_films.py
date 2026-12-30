# SPDX-License-Identifier: GPL-3.0-or-later
"""Recalcule les 5 films avec spektrafilm (https://github.com/andreavolpato/spektrafilm, GPLv3).

    python outils/calculer_films.py            affiche les écarts
    python outils/calculer_films.py sortie.json

spektrafilm doit être installé (Python 3.13). Les réglages livrés dans m530/films.json ont été
ajustés avec la même méthode, mais sur des photos privées : le résultat ici en est proche, pas identique.
"""
import json, os, sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from m530 import kit, rendu as r


def rendu_film(profil, v):
    from spektrafilm import init_params, simulate

    diapo = profil == "kodak_kodachrome_64"
    p = init_params(film_profile=profil, print_profile=PAPIER[profil])
    p.io.scan_film = diapo
    p.io.input_color_space, p.io.input_cctf_decoding = "sRGB", False
    p.camera.auto_exposure = False
    p.camera.exposure_compensation_ev = 0. if diapo else .45
    p.enlarger.y_filter_shift = -6. if profil == "kodak_gold_200" else 0.  # Gold 200 : tirage chaud
    p.debug.lut_mode = True
    return np.asarray(simulate(np.asarray(v, float).reshape(1, -1, 3), p)).reshape(np.shape(v))


def papiers():
    import spektrafilm

    d = os.path.join(os.path.dirname(spektrafilm.__file__), "data", "profiles")
    res = {}
    for f in kit.charger("films.json")["films"]:
        with open(os.path.join(d, f["source"] + ".json"), encoding="utf-8") as h:
            res[f["source"]] = json.load(h)["info"].get("target_print") or "kodak_portra_endura"
    return res


if __name__ == "__main__":
    PAPIER = papiers()
    base = kit.charger("films.json")
    v = r.vers_lineaire(r.echantillon(1500, 2))
    for f in base["films"]:
        n = f["source"]
        K = r.lin(np.array(.955)) / (r.lin(rendu_film(n, np.ones((1, 3))))[0] @ r.LUMA)
        g, e = r.ajuster(lambda x: np.clip(r.enc(r.lin(rendu_film(n, x)) * K), 0, 1))
        d = r.ecart(r.simuler(f, v), r.simuler(g, v)).mean()
        print(f"{f['nom']:14} écart avec spektrafilm {e:.1f}, avec les réglages livrés {d:.1f}")
        f.update(g)
    if len(sys.argv) > 1:
        with open(sys.argv[1], "w", encoding="utf-8") as h:
            json.dump(base, h, indent=1, ensure_ascii=False)
