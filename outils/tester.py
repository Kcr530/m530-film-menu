# SPDX-License-Identifier: GPL-3.0-or-later
"""Essaie un dossier Batch dans l'émulateur, avec le vrai code de l'appareil.

    python outils/tester.py MAINCODE.DMP dossier/Batch

Il faut binutils-arc-linux-gnu et ta propre sauvegarde du firmware 1.60 (jamais fournie ici).
"""
import os, re, struct, sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from m530 import kit as k
from outils import emulateur as emu

emu.charger(sys.argv[1])
B = sys.argv[2]
m = k.charger("modele.json")
MATS, COURBE, PTR800, STOCK800 = 0x3F1278, 0x3F441C, 0x48C054, 0x3F5C34
W2, W1 = 0x4447B0, 0x40DC84
FLAG = k.disposition(len(m["code"]) // 2, m["noms"], m["base"])["FLAG"]
ordre = open(os.path.join(B, "BatchScripts.txt")).read().split()


def script(c, n):
    """Interprète un .srt comme l'appareil (comparaisons en flottant 32 bits)."""
    L = {int(x[1]): x[2] for x in re.finditer(r"^(\d+) (.*?)\r?$", open(os.path.join(B, n + ".srt"), newline="").read(), re.M)}
    ks, i, v, out = sorted(L), 0, {}, []
    while i < len(ks):
        s = L[ks[i]]
        i += 1
        if s == "END":
            break
        if s.startswith("REM"):
            continue
        if x := re.match(r"FOREIGN (\w) = Run_SpecifyFunc\((.*)\)$", s):
            a = [int(y) for y in x[2].split(",")]
            assert len(a) == 9 and a[1] in (1, 2)
            v[x[1]] = c.run(a[0], *a[3 : 3 + a[1]])
        elif x := re.match(r"LOG_PRINT VERIFY (\w)$", s):
            out.append(v[x[1]])
        else:
            x = re.match(r"IF (\w) == (\d+) THEN (\d+)$", s)
            assert x, s
            if np.float32(v[x[1]]) == np.float32(int(x[2])):
                i = ks.index(int(x[3]))
    return out


def appareil():
    c = emu.Cpu()
    c.hook[k.FLUSH] = c.hook[k.ICINV] = c.hook[0x11A440] = lambda s: None
    for a in (0xD46CC, 0xD42D0, 0xD42E0, 0x58188):
        c.hook[a] = lambda s: s.r.__setitem__(0, 0)
    c.couleur = []
    def reglage(s):
        c.couleur.append(s.r[0])
        s.m[0x3A6DC9] = s.r[0] & 255
    c.hook[0x11A368] = reglage
    t = emu.d[0x460204:0x468C00]  # textes, chargés plus tard par l'appareil
    c.m[0x455C5C : 0x455C5C + len(t)] = t
    return c


c = appareil()
origine = bytes(c.m)
journaux = {n: script(c, n) for n in ordre}
assert ordre[-3:] == ["MENU", "LISTES", "FIN"] and all(len(journaux[n]) == x for n, x in (("MENU", 8), ("LISTES", 11), ("FIN", 4))), journaux
zones = [(m["base"], FLAG + 4), (m["liste1"], m["liste1"] + 320)] + [(a, a + 4) for a, _ in m["listes_origine"]] + [(x["adresse"], x["adresse"] + 4) for x in m["crochets"]]
change = [a for a in range(0x5F0000) if origine[a] != c.m[a]]
assert all(any(p <= a < q for p, q in zones) for a in change)
nopt = c.m[W2 + 0x1C]
nf = nopt - 5
print(nf, "films,", len(change), "octets changés, tous dans les zones prévues")
c.c.clear()
c.m[0x3A4B80] = 0
c.m[c.rd((0x7347A & ~3) - 232, 4) + 4] = 1  # « textes chargés »
texte = lambda i: bytes(c.m[(p := c.run(0x12F33C, i)) : p + 40]).split(b"\0")[0].decode()
mats = lambda: np.frombuffer(bytes(c.m[MATS : MATS + 384]), "<i4").reshape(8, 3, 4)
courbe = lambda: np.frombuffer(bytes(c.m[COURBE : COURBE + 2048]), "<u2").astype(int)
M0, C0 = mats().copy(), courbe().copy()
films = k.disposition(len(m["code"]) // 2, m["noms"], m["base"])["FILMS"]
G = [0]
for n, l in k.SEGMENTS:
    G += [G[-1] + l * (i + 1) for i in range(n)]
for v in [0] + list(range(16, 16 + nf)) + [5, 17, 1, 15 + nf, 0]:
    # voie gauche/droite
    c.hook[0x1D2D80] = c.hook[0x1D36B4] = lambda s: s.r.__setitem__(31, 0xFFFFFFFC)
    c.run(0x1D2D7C, v)
    vu = mats().tobytes() + courbe().tobytes()
    assert c.run(0x1D36B0) == v
    ix = c.run(0x1C66E8, W1, v)
    nom1 = bytes(c.m[(q := c.run(0x12CD38, c.rd(c.rd(W1 + 0x3C, 4) + 20 * ix + 8, 4))) : q + 40]).split(b"\0")[0].decode()
    c.run(0x2A20CC, W2, 0 if v else 16, 0)
    # voie « liste ouverte avec OK »
    c.couleur.clear()
    assert c.run(0x2A20CC, W2, v, 0) == 1 and c.sav[0] == c.sav[1]
    assert c.couleur == [v if v < 16 else 0]
    if v >= 16:
        a = films + 64 * (v - 16)
        q = np.frombuffer(bytes(c.m[a : a + 18]), "<i2").reshape(3, 3).astype(int)
        n = c.m[a + 18 : a + 63]
        T = [(n[i] * (l - j) + n[i + 1] * j + l // 2) // l for i in range(44) for l in [G[i + 1] - G[i]] for j in range(l)]
        assert (courbe() == T).all() and c.rd(PTR800, 4) == COURBE
        assert (mats()[:, :, :3] == ((q @ (M0[:, :, :3] >> 2)) + 512) >> 10).all() and (mats()[:, :, 3] == M0[:, :, 3]).all()
        assert np.abs(mats()[:, :, :3]).max() < 3.98 * 65536
    else:
        assert (mats() == M0).all() and (courbe() == C0).all() and c.rd(PTR800, 4) == STOCK800
    assert vu == mats().tobytes() + courbe().tobytes()
    c.run(0x2A2110, W2, 0, 0x5F8000)
    assert c.rd(0x5F8000, 4) == v
    ix = c.run(0x12E00C, W2, v)
    nom = texte(c.rd(c.run(0x12DE48, W2, ix) + 8, 4))
    assert ix < nopt and nom == nom1
    print(f"  {v:2} {nom}")
print("liste :", [texte(c.rd(c.rd(W2 + 0x3C, 4) + 28 * i + 8, 4)) for i in range(nopt)])
c.run(0x2A20CC, W2, 18, 0)
avant = bytes(c.m[:0x5F0000])
for n in ordre:
    script(c, n)
assert bytes(c.m[:0x5F0000]) == avant
print("relance sans éteindre : rien ne change")
for quoi, ou in (("bloc abîmé", films + 6), ("autre firmware", m["crochets"][2]["adresse"])):
    e = appareil()
    if quoi != "bloc abîmé":
        e.m[ou] ^= 4
    ref = bytes(e.m)
    for n in ordre:
        if n == "MENU" and quoi == "bloc abîmé":
            e.m[ou] ^= 4
        script(e, n)
    assert all(bytes(e.m[a : a + 4]) == ref[a : a + 4] for a in [x["adresse"] for x in m["crochets"]] + [a for a, _ in m["listes_origine"]])
    print(quoi, ": le menu ne s'accroche pas")
print("TOUT EST BON")
