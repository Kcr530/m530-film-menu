# SPDX-License-Identifier: GPL-3.0-or-later
"""Fabrique les planches du dossier exemples : simulations des 5 films sur des photos CC0.

    python outils/apercus.py
"""
import glob, os, sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, RACINE)
from m530 import kit, rendu as r

films = kit.charger("films.json")["films"]
police = ImageFont.load_default(20)
for f in sorted(glob.glob(os.path.join(RACINE, "exemples", "originaux", "*.jpg"))):
    a = np.asarray(Image.open(f).convert("RGB")) / 255
    v = r.vers_lineaire(a)
    cases = [("Original", a)] + [(x["nom"] + " (simulation)", r.simuler(x, v)) for x in films]
    h, l = a.shape[:2]
    S = Image.new("RGB", (3 * l + 40, 2 * (h + 42) + 10), "#181818")
    d = ImageDraw.Draw(S)
    for i, (n, x) in enumerate(cases):
        px, py = 10 + i % 3 * (l + 10), i // 3 * (h + 42)
        d.text((px, py + 8), n, font=police, fill="#eee")
        S.paste(Image.fromarray((np.clip(x, 0, 1) * 255).round().astype("uint8")), (px, py + 38))
    S.save(os.path.join(RACINE, "exemples", "simulation-" + os.path.basename(f)), quality=88)
