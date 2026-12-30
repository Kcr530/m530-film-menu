# Notes sur le firmware 1.60 du M530

Ces adresses ne valent que pour la version **1.60**. Elles ont été trouvées par étude d'une sauvegarde personnelle, qui n'est pas fournie.

Adresses en RAM. Dans une sauvegarde `MAINCODE.DMP` : code = fichier - 0x200 + 0x40000, données = fichier - 0x34be00 + 0x38c000.

## Fonctions utilisées par les scripts

`Run_SpecifyFunc(adresse, nombre d'arguments, 0, a, b, ...)` appelle une fonction du firmware.

| Adresse | Rôle |
|---|---|
| 0x45aba | lire un mot de 32 bits |
| 0x70364 | écrire un mot de 32 bits |
| 0x59c68 | écrire un mot de 16 bits |
| 0x1330f0 | vider le cache de données (adresse, taille) |
| 0x237b68 | invalider le cache d'instructions |

L'interpréteur compare en virgule flottante 32 bits : les sommes de contrôle sont donc réduites à 24 bits. Il n'accepte pas les grands nombres : les mots supérieurs ou égaux à 2^31 sont écrits en deux moitiés.

## Couleurs des photos

| Adresse | Contenu |
|---|---|
| 0x3f1278 + 48*i | 8 matrices de capture 3x4, format Q16 |
| 0x3f441c | courbe des photos, 1024 valeurs de 16 bits, sortie de 0 à 255 |
| 0x48c054 | pointeur vers la courbe utilisée à ISO 800 et plus |
| 0x3f11e8, 0x3f1218, 0x3f1248 | matrices de l'écran : sans effet sur les photos |

## Les deux listes « Mode couleur »

| | Ligne fermée (gauche/droite) | Liste ouverte avec OK |
|---|---|---|
| Objet | 0x40dc84 | 0x4447b0 |
| Nombre de choix | 0x40dca4 | 0x4447cc |
| Pointeur de liste | 0x40dcc0 | 0x4447ec |
| Taille d'une fiche | 20 octets | 28 octets |
| Appels détournés | 0x1d2d7c, 0x1d36b0 | 0x2a20e2, 0x2a2128 |

Un cinquième appel, en 0x1395bc, donne le nom affiché dans le menu principal.

## Place du programme

- 0x3f542c à 0x3f5c2c : code, noms, films et liste. C'est une courbe que le firmware n'utilise pas.
- 0x3f4c24 et 0x3f13f8 : copies de la courbe et des matrices d'origine, pour revenir aux couleurs neutres.
- 0x3f1578 : liste de la ligne fermée.

Un film tient dans 64 octets : 9 coefficients de 16 bits (Q12), puis 45 points de courbe.

## Ordre de chargement

1. `LIRE` lit quelques valeurs, pour le diagnostic.
2. `T00` à `T33` chargent le programme. Chaque script vérifie d'abord la valeur d'origine.
3. `NET` vide les caches.
4. `MENU` contrôle la somme du programme, des tables et des appels d'origine, puis détourne les 5 appels.
5. `LISTES` contrôle tout à nouveau, puis branche les deux listes.
6. `FIN` relit le résultat.

Au moindre écart, le script concerné s'arrête avant d'écrire.

## Reconstruire et vérifier

```
python outils/construire_modele.py MAINCODE.DMP       # demande binutils-arc-linux-gnu
python -m m530.kit                                    # refait carte-sd/Batch
python outils/tester.py MAINCODE.DMP carte-sd/Batch   # essai dans l'émulateur
```
