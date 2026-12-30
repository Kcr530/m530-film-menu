# SPDX-License-Identifier: GPL-3.0-or-later
"""Reconstruit m530/modele.json depuis menu.S. Inutile pour se servir du projet.

    python outils/construire_modele.py MAINCODE.DMP

Il faut l'assembleur binutils-arc-linux-gnu et ta propre sauvegarde du firmware 1.60
(jamais fournie ici : ce code appartient à Kodak).
"""
import hashlib, json, os, struct, subprocess, sys, tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, ".."))
from m530 import kit as k

BASE, FIN = 0x3F542C, 0x3F5C34
SHA = "6c2ec054"
NOMS = ["Gold 200", "Portra 400", "Kodachrome 64", "Vision3 500T", "Fuji C200",
        "PROVIA", "Velvia", "ASTIA", "CLASSIC CHROME", "REALA ACE", "ACROS"]
FIXES = dict(BAKM=0x3F13F8, LIST1=0x3F1578, BAKC=0x3F4C24)
CROCHETS = [(0x1D2D7C, "setfilm"), (0x1D36B0, "getfilm"), (0x2A20E2, "setfilm"), (0x2A2128, "getfilm"), (0x1395BC, "namefilm")]
W2, W1 = 0x4447B0, 0x40DC84


def lancer(*a):
    return subprocess.run(a, check=True, capture_output=True, text=True).stdout


def assembler(source, adresse, defs):
    with tempfile.TemporaryDirectory() as t:
        p = lambda n: os.path.join(t, n)
        with open(p("s.S"), "w") as f:
            f.write(source)
        lancer("arc-linux-gnu-as", "-mcpu=arc600", "-o", p("o"), p("s.S"))
        lancer("arc-linux-gnu-ld", "-e", "_start", *[f"--defsym={n}={a:#x}" for n, a in defs.items()], "-Ttext", hex(adresse), "-o", p("elf"), p("o"))
        lancer("arc-linux-gnu-objcopy", "-O", "binary", "-j", ".text", p("elf"), p("bin"))
        noms = {l.split()[2]: int(l.split()[0], 16) for l in lancer("arc-linux-gnu-nm", p("elf")).splitlines() if len(l.split()) == 3}
        with open(p("bin"), "rb") as f:
            return f.read(), noms


def menu(sym):
    with open(os.path.join(ICI, "menu.S"), encoding="utf-8") as f:
        s = f.read()
    return assembler("".join(f"        .equ {n},{a:#x}\n" for n, a in sym.items()) + s, BASE,
                     dict(COLSET=0x11A368, COLGET=0x11A408, FLUSH=k.FLUSH))


def main(chemin):
    with open(chemin, "rb") as f:
        d = f.read()
    if not hashlib.sha256(d).hexdigest().startswith(SHA):
        raise SystemExit("Cette sauvegarde n'est pas le firmware 1.60 étudié : adresses non valables.")
    off = lambda a: a - 0x40000 + 0x200 if a < 0x38BC00 else a - 0x38C000 + 0x34BE00
    rd = lambda a: struct.unpack_from("<I", d, off(a))[0]
    lu = lambda a, n: d[off(a) : off(a) + n]
    n0 = len(menu(dict.fromkeys(("FILM", "INIT", "LIST", "LIST1", "BAKC", "BAKM", "FILMS", "SEGS"), 0x3F5555))[0])
    D = k.disposition(n0, NOMS, BASE)
    assert D["FIN"] <= FIN
    code, noms = menu(dict(FIXES, SEGS=D["SEGS"], FILMS=D["FILMS"], LIST=D["LIST"], FILM=D["FLAG"], INIT=D["FLAG"] + 1))
    assert len(code) == n0
    # découpage fixe : au plus près dans le code et les listes, 11 mots par morceau dans les films
    faux = [dict(nom=n, matrice_q12=[0] * 9, courbe=[0] * 45) for n in NOMS]
    b, _, _ = k.bloc(code, NOMS, faux, BASE)
    morceaux, a = [], BASE
    while a < D["FIN"]:
        borne = next(x for x in (D["FILMS"], D["LIST"], D["FIN"]) if a < x)
        if borne == D["LIST"]:
            e = min(a + 44, borne)
        else:
            e, n = a, 0
            while e < borne:
                n += len(k.ecritures(e, struct.unpack_from("<I", b, e - BASE)[0]))
                if n > 22:
                    break
                e += 4
        garde = rd(a)
        # la garde doit changer une fois le morceau écrit, sinon une relance effacerait l'état du menu
        assert garde < 1 << 24 and (borne == D["LIST"] or garde != struct.unpack_from("<I", b, a - BASE)[0]), hex(a)
        morceaux.append([a, garde])
        a = e
    crochets = []
    for a, cible in CROCHETS:
        mot = assembler(f"        .cpu arc600\n        .text\n        .global _start\n_start: bl {cible}\n", a, {cible: noms[cible]})[0]
        assert len(mot) == 4
        z, n = a & ~3, 8 if a % 4 else 4
        m = bytearray(lu(z, n))
        m[a - z : a - z + 4] = mot
        crochets.append(dict(adresse=a, mot=struct.unpack("<I", mot)[0], zone=z, taille=n, avant=k.somme(lu(z, n)), apres=k.somme(bytes(m))))
    L = dict(choix2=W2 + 0x1C, pointeur2=W2 + 0x3C, choix1=W1 + 0x20, pointeur1=W1 + 0x3C)
    mod = dict(firmware="1.60", base=BASE, noms=NOMS, code=code.hex(), symboles={n: noms[n] for n in ("sum", "mklist", "apply")},
               morceaux=morceaux, tables=[[a, n, k.somme(lu(a, n))] for a, n in ((0x3F1278, 384), (0x3F441C, 2048))],
               crochets=crochets, listes=L, liste=D["LIST"], liste1=FIXES["LIST1"],
               listes_origine=[[a, rd(a)] for a in (L["choix2"], L["pointeur2"], L["choix1"], L["pointeur1"])],
               lectures=[0x3F1278, 0x3F441C, 0x48C048, 0x48C054, 0x3A6DCC, L["pointeur2"], BASE])
    with open(os.path.join(k.ICI, "modele.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(mod, f, indent=1)
        f.write("\n")
    print("modele.json écrit :", len(code), "octets de code,", len(morceaux), "morceaux")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
