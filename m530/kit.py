# SPDX-License-Identifier: GPL-3.0-or-later
"""Fabrique le dossier Batch de la carte SD pour le Kodak EasyShare M530, firmware 1.60 seulement.

Tout est écrit en mémoire vive (RAM) : l'effet disparaît quand on éteint l'appareil.
modele.json contient le code du menu (assemblé depuis outils/menu.S), les adresses et
les valeurs attendues sur le firmware 1.60. Aucun fichier de Kodak n'est nécessaire ici.
"""
import json, os, re, struct

ICI = os.path.dirname(os.path.abspath(__file__))
PEEK, POKE, POKE16, FLUSH, ICINV = 0x45ABA, 0x70364, 0x59C68, 0x1330F0, 0x237B68
SEGMENTS = [(8, 4), (12, 8), (8, 16), (8, 32), (8, 64)]  # (nombre, longueur) des segments de courbe
NB_MAX = 11


def charger(nom):
    with open(os.path.join(ICI, nom), encoding="utf-8") as f:
        return json.load(f)


def somme(octets):
    """Même calcul que « sum » dans menu.S, réduit à 24 bits."""
    s = 0
    for (w,) in struct.iter_unpack("<I", octets):
        s = ((s << 1 | s >> 31) + w) & 0xFFFFFFFF
    return (s ^ s >> 19) & 0xFFFFFF


def aligner(b, n=4):
    return b + b"\0" * (-len(b) % n)


def fiche(film):
    """Un film = matrice 3x3 en Q12 (9 x s16) + 45 noeuds de courbe (u8), sur 64 octets."""
    q, n = film["matrice_q12"], film["courbe"]
    if len(q) != 9 or len(n) != 45 or min(n) < 0 or max(n) > 255 or any(b < a for a, b in zip(n, n[1:])):
        raise ValueError(f"réglages invalides : {film['nom']}")
    return aligner(struct.pack("<9h", *q) + bytes(n))


def disposition(taille_code, noms_complets, base):
    """Adresses fixes, calculées pour 11 films, quel que soit le nombre de films utilisés."""
    tn = len(aligner(b"".join(n.encode("ascii") + b"\0" for n in noms_complets)))
    segs = base + taille_code
    noms = segs + 12
    films = noms + tn
    liste = films + 64 * NB_MAX
    drapeau = liste + 28 * 16
    return dict(SEGS=segs, NAMES=noms, FILMS=films, LIST=liste, FLAG=drapeau, FIN=drapeau + 4)


def bloc(code, noms_complets, films, base):
    """Renvoie (octets du bloc, nombre de choix, copie attendue de la 2e liste)."""
    D = disposition(len(code), noms_complets, base)
    segs = bytes([b for n, l in SEGMENTS for b in (l.bit_length() - 1, n)] + [0, 0])
    if [f["nom"] for f in films] != noms_complets[: len(films)]:
        raise ValueError("films dans le mauvais ordre")
    noms, pos = b"", []
    for f in films:
        pos.append(D["NAMES"] + len(noms))
        noms += f["nom"].encode("ascii") + b"\0"
    noms = noms.ljust(D["FILMS"] - D["NAMES"], b"\0")
    fiches = b"".join(map(fiche, films)).ljust(64 * NB_MAX, b"\0")
    # (texte, valeur, drapeaux) : couleurs neutres, films, puis les 4 réglages d'origine
    choix = [(0x188, 0, 12)] + [(p, 16 + i, 4) for i, p in enumerate(pos)]
    choix += [(0x187, 1, 4), (0x189, 2, 4), (0x73, 6, 4), (0x74, 5, 4)]
    complet = choix + [(0, 0, 0)] * (16 - len(choix))
    liste = b"".join(struct.pack("<7I", 0, 0, t, 0, v, 0, f) for t, v, f in complet)
    liste1 = b"".join(struct.pack("<5I", 0, 0, t, v, 0) for t, v, f in complet)
    b = code + segs + noms + fiches + liste + b"\0" * 4
    if base + len(b) != D["FIN"]:
        raise ValueError("taille de bloc inattendue")
    return b, len(choix), liste1


def ecritures(a, x):
    if a % 4 or x >= 1 << 31:  # l'interpréteur de l'appareil n'accepte pas les grands nombres
        return [(POKE16, a, x & 0xFFFF), (POKE16, a + 2, x >> 16)]
    return [(POKE, a, x)]


def appel(v, f, n, a, x=0):
    return f"FOREIGN {v} = Run_SpecifyFunc({f}, {n}, 0, {a}, {x}, 0, 0, 0, 0)"


def lettres():
    return iter("abcdefghijklmnopqrstuvwxyz")


def scripts(films):
    """Renvoie ({nom: texte du script}, dans l'ordre) et les journaux attendus."""
    m = charger("modele.json")
    S = m["symboles"]
    base = m["base"]
    b, nopt, liste1 = bloc(bytes.fromhex(m["code"]), m["noms"], films, base)
    out = {}

    def ecrire(n, L):
        out[n] = "".join(f"{10 * (i + 1)} {l}\r\n" for i, l in enumerate(L)) + "RUN\r\n"

    V = lettres()
    L = ["REM LIRE: lecture seule"]
    for a in m["lectures"]:
        v = next(V)
        L += [appel(v, PEEK, 1, a), f"LOG_PRINT VERIFY {v}"]
    ecrire("LIRE", L + ["END"])

    # 1. charger le bloc par morceaux ; chaque morceau vérifie d'abord la valeur d'origine
    lim = [x[0] for x in m["morceaux"]] + [base + len(b)]
    for i, (a0, garde) in enumerate(m["morceaux"]):
        mots = [(a, struct.unpack_from("<I", b, a - base)[0]) for a in range(a0, lim[i + 1], 4)]
        P = [p for a, x in mots[1:] + mots[:1] for p in ecritures(a, x)]  # le mot gardé est écrit en dernier
        if len(P) > 22:
            raise ValueError("morceau trop long")
        V = lettres()
        L = [f"REM T{i:02d}: menu partie {i}, RAM seulement", appel(next(V), PEEK, 1, a0),
             f"IF a == {garde} THEN 60", "LOG_PRINT VERIFY a", "END"]
        L += [appel(next(V), f, 2, a, x) for f, a, x in P]
        v = next(V)
        ecrire(f"T{i:02d}", L + [appel(v, PEEK, 1, mots[-1][0]), f"LOG_PRINT VERIFY {v}", "END"])
    ecrire("NET", ["REM NET: vider les caches, RAM seulement", appel("a", FLUSH, 2, base, len(b)),
                   appel("b", ICINV, 1, 0), "END"])

    def garder(L, V, G):
        for a, n, s in G:
            v = next(V)
            k = len(L)
            L += [appel(v, S["sum"], 2, a, n), f"LOG_PRINT VERIFY {v}", f"IF {v} == {s} THEN {10 * (k + 5)}", "END"]

    # 2. détourner les 5 appels du menu, seulement si toutes les sommes sont justes
    G1 = [(base, len(b), somme(b))] + [tuple(x) for x in m["tables"]]
    G1 += [(c["zone"], c["taille"], c["avant"]) for c in m["crochets"]]
    V = lettres()
    L = ["REM MENU: detourne les appels si tout est correct, RAM seulement"]
    garder(L, V, G1)
    for c in m["crochets"]:
        L += [appel(next(V), f, 2, a, x) for f, a, x in ecritures(c["adresse"], c["mot"])]
    L += [appel(next(V), FLUSH, 2, c["zone"], c["taille"]) for c in m["crochets"]]
    ecrire("MENU", L + [appel(next(V), ICINV, 1, 0), "END"])

    # 3. brancher les deux listes « Mode couleur »
    W = m["listes"]
    nouveau = {W["choix2"]: 0x20220500 | nopt, W["pointeur2"]: m["liste"],
               W["choix1"]: 0x0100001A | nopt << 8, W["pointeur1"]: m["liste1"]}
    G2 = [(base, len(b), somme(b))] + [(c["zone"], c["taille"], c["apres"]) for c in m["crochets"]]
    G2 += [(a, 4, somme(struct.pack("<I", x))) for a, x in m["listes_origine"]]
    V = lettres()
    L = [f"REM LISTES: ajoute les {len(films)} films aux deux listes, RAM seulement"]
    garder(L, V, G2)
    L.append(appel(next(V), S["mklist"], 1, 0))
    G3 = [(m["liste1"], len(liste1), somme(liste1))]
    garder(L, V, G3)
    for a in (W["pointeur2"], W["choix2"], W["pointeur1"], W["choix1"]):
        L += [appel(next(V), f, 2, x, y) for f, x, y in ecritures(a, nouveau[a])]
    ecrire("LISTES", L + ["END"])
    V = lettres()
    L = ["REM FIN: tout est charge"]
    fin = []
    for a, _ in m["listes_origine"]:
        v = next(V)
        L += [appel(v, S["sum"], 2, a, 4), f"LOG_PRINT VERIFY {v}"]
        fin.append(somme(struct.pack("<I", nouveau[a])))
    ecrire("FIN", L + ["END"])
    attendu = dict(MENU=[s for *_, s in G1], LISTES=[s for *_, s in G2 + G3], FIN=fin)
    verifier(out, m, b)
    return out, attendu


def verifier(out, m, b):
    """Relit les scripts : fonctions connues, adresses alignées et toutes dans les zones prévues."""
    base = m["base"]
    zones = [(base, base + len(b))] + [(a, a + 4) for a, _ in m["listes_origine"]]
    zones += [(c["adresse"], c["adresse"] + 4) for c in m["crochets"]]
    lecture = {PEEK, FLUSH, ICINV, m["symboles"]["sum"], m["symboles"]["mklist"]}
    memoire = {}
    for n, t in out.items():
        t.encode("ascii")
        vus = []
        for v, args in re.findall(r"FOREIGN (\w) = Run_SpecifyFunc\((.*)\)", t):
            f, _, _, a, x, *_ = map(int, args.split(","))
            vus.append(v)
            if f in lecture:
                continue
            if f not in (POKE, POKE16):
                raise ValueError(f"{n} : fonction inconnue {f:#x}")
            k = 4 if f == POKE else 2
            if a % k or not 0 <= x < (1 << 31 if k == 4 else 1 << 16) or not any(p <= a and a + k <= q for p, q in zones):
                raise ValueError(f"{n} : écriture interdite en {a:#x}")
            for i in range(k):
                memoire[a + i] = x >> 8 * i & 255
        if len(vus) != len(set(vus)):
            raise ValueError(f"{n} : variable utilisée deux fois")
        lignes = {int(l.split()[0]) for l in t.splitlines() if l[0].isdigit()}
        if not {int(x) for x in re.findall(r"THEN (\d+)", t)} <= lignes:
            raise ValueError(f"{n} : saut vers une ligne absente")
    if bytes(memoire[base + i] for i in range(len(b))) != b:
        raise ValueError("le bloc relu ne correspond pas")


def ecrire_dossier(dossier, films):
    """Écrit les scripts dans un dossier neuf ou déjà fabriqué par cet outil."""
    out, attendu = scripts(films)
    os.makedirs(dossier, exist_ok=True)
    for f in os.listdir(dossier):
        if not re.fullmatch(r"(LIRE|T\d\d|NET|MENU|LISTES|FIN)\.(srt|LOG)|BatchScripts\.txt", f, re.I):
            raise SystemExit(f"{dossier} contient autre chose ({f}) : choisis un dossier vide.")
    for f in os.listdir(dossier):
        os.remove(os.path.join(dossier, f))
    for n, t in out.items():
        with open(os.path.join(dossier, n + ".srt"), "wb") as f:
            f.write(t.encode("ascii"))
    with open(os.path.join(dossier, "BatchScripts.txt"), "wb") as f:
        f.write("".join(n + "\r\n" for n in out).encode("ascii"))
    return attendu


if __name__ == "__main__":
    import sys

    cible = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ICI, "..", "carte-sd", "Batch")
    print("Journaux attendus :", ecrire_dossier(cible, charger("films.json")["films"]))
