# SPDX-License-Identifier: GPL-3.0-or-later
"""Approche un rendu de couleur avec ce que le M530 sait faire : une matrice 3x3 et une courbe.

Toutes les couleurs sont en sRGB, entre 0 et 1. La réponse de l'appareil ci-dessous est une
approximation en 21 points, et les limites de matrice sont arrondies.
"""
import numpy as np
from scipy.optimize import least_squares

X = (np.arange(21) / 20) ** 2
REPONSE = np.array([0, 0, .04, .12, .2, .28, .36, .45, .54, .61, .68, .75, .8, .85, .89, .92, .95, .97, .98, .99, 1])
MATRICE_MAX = np.array([[2.4, 1.5, .3], [.6, 2.3, .7], [.2, .9, 1.9]])  # ordre de grandeur des matrices d'origine
LIMITE = 3.7  # l'appareil code les matrices sur moins de 4
LUMA = np.array([.2126, .7152, .0722])
SEG = [(8, 4), (12, 8), (8, 16), (8, 32), (8, 64)]
NOEUDS = np.cumsum([0] + [l for n, l in SEG for _ in range(n)])

lin = lambda c: np.where(c > .04045, ((np.maximum(c, 0) + .055) / 1.055) ** 2.4, c / 12.92)
enc = lambda c: np.where(c > .0031308, 1.055 * np.clip(c, 1e-9, None) ** (1 / 2.4) - .055, 12.92 * c)


def lab(c):
    M = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
    z = lin(np.clip(c, 0, 1)) @ M.T / np.array([.9505, 1, 1.089])
    f = np.where(z > .008856, np.cbrt(np.clip(z, 1e-9, None)), 7.787 * z + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def ecart(a, b):
    return np.linalg.norm(lab(a) - lab(b), axis=-1)


def vers_lineaire(s):
    """Couleur d'un JPG neutre du M530 -> lumière vue par l'appareil avant sa courbe."""
    return np.interp(s, REPONSE + np.arange(21) * 1e-9, X)


def lire(p):
    return p[:9].reshape(3, 3), np.clip(p[9] + np.r_[0, np.cumsum(p[10:30] ** 2)], 0, 1)


def appareil(p, v):
    R, c = lire(p)
    return np.interp(np.clip(v @ R.T, 0, 1), X, c)


def echantillon(n=4000, graine=0):
    """Couleurs artificielles : surtout peu saturées, comme dans une photo ordinaire."""
    r = np.random.default_rng(graine)
    y = r.beta(1.3, 1.3, n)[:, None]
    t = r.normal(size=(n, 3)) * r.gamma(1.5, .06, n)[:, None]
    return np.clip(y + t - t.mean(1, keepdims=True), 0, 1)


def ajuster(cible, noir_et_blanc=False):
    """cible(lumière linéaire) -> couleur voulue. Renvoie les réglages compacts et l'écart moyen."""
    g = np.linspace(0, 1, 8)
    grille = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
    gris = np.repeat(np.linspace(0, 1, 40)[:, None], 3, 1)
    s = np.concatenate([grille, gris, echantillon()])
    poids = np.sqrt(np.r_[.6 * (1.3 - np.ptp(grille, axis=1)), np.full(40, 4.), np.ones(4000)])[:, None]
    v = vers_lineaire(s)
    but = lab(cible(v))
    pas = np.diff(np.sqrt(X))

    def residu(p):
        R, c = lire(p)
        trop = np.clip(np.abs(R) @ MATRICE_MAX - LIMITE, 0, None)
        return np.r_[((lab(appareil(p, v)) - but) * poids).ravel(), 20 * trop.ravel(), 60 * np.diff(np.diff(c) / pas, 2)]

    depart = np.r_[np.eye(3).ravel(), REPONSE[0], np.sqrt(np.maximum(np.diff(REPONSE), 1e-5))]
    p = least_squares(residu, depart, max_nfev=60).x
    if noir_et_blanc:
        p[:9] = np.tile(p[:9].reshape(3, 3).mean(0), 3)
    R, c = lire(p)
    if (np.abs(R) @ MATRICE_MAX).max() > 3.95:
        raise ValueError("réglage hors des limites de l'appareil")
    q = np.round(R * 4096).astype(int).ravel().tolist()
    n = np.clip(np.round(np.interp(NOEUDS / 1023, X, c) * 255), 0, 255).astype(int).tolist()
    h = vers_lineaire(echantillon(3000, 1))
    return dict(matrice_q12=q, courbe=n), float(ecart(appareil(p, h), cible(h)).mean())


def simuler(film, v):
    """Rendu d'une fiche compacte, pour les aperçus."""
    x = np.clip(v @ (np.array(film["matrice_q12"]).reshape(3, 3) / 4096).T, 0, 1)
    return np.interp(x * 1023, NOEUDS, film["courbe"]) / 255
