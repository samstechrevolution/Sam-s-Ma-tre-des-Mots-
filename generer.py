#!/usr/bin/env python3
"""Fabrique mots.txt (dictionnaire) et niveaux.json (niveaux) pour Maître des Mots.
Usage : python3 generer.py <liste_de_mots.json> [nombre_de_niveaux]
"""
import sys, json, re, random, unicodedata, itertools
from collections import defaultdict

MIN_LEN, MAX_LEN = 3, 7
# (longueur des lettres de la roue, part des niveaux, mots minimum, mots maximum affichés)
TIERS = [(4, 0.06, 4, 8), (5, 0.19, 6, 10), (6, 0.35, 8, 12), (7, 0.40, 10, 14)]


def norm(w):
    w = w.strip().lower().replace("œ", "oe").replace("æ", "ae")
    w = unicodedata.normalize("NFD", w)
    return "".join(c for c in w if unicodedata.category(c) != "Mn").upper()


def load_words(path):
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    out = set()
    for w in raw:
        if not isinstance(w, str) or not w or w[0].isupper():
            continue
        if not re.fullmatch(r"[a-zàâäçéèêëîïôöùûüÿœæ]+", w.lower()):
            continue
        n = norm(w)
        if re.fullmatch(r"[A-Z]{%d,%d}" % (MIN_LEN, MAX_LEN), n):
            out.add(n)
    return sorted(out)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    total = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    words = load_words(sys.argv[1])
    print("Mots retenus :", len(words))
    if len(words) < 500:
        sys.exit("Liste trop petite, abandon.")

    by_sig = defaultdict(list)
    for w in words:
        by_sig["".join(sorted(w))].append(w)

    def formable(sig):
        found = set()
        L = len(sig)
        for k in range(MIN_LEN, L + 1):
            subs = {"".join(sig[i] for i in idx) for idx in itertools.combinations(range(L), k)}
            for s in subs:
                found.update(by_sig.get(s, ()))
        return found

    rng = random.Random(2026)
    levels = []
    for L, share, wmin, wcap in TIERS:
        need = round(total * share)
        cands = []
        for sig in [s for s in by_sig if len(s) == L]:
            f = formable(sig)
            if len(f) >= wmin:
                cands.append((sig, f))
        rng.shuffle(cands)
        picked = cands[:need]
        picked.sort(key=lambda c: len(c[1]))  # du plus court au plus long
        for sig, f in picked:
            lst = list(f)
            long_ = [w for w in lst if len(w) >= L - 1]
            short = [w for w in lst if len(w) < L - 1]
            rng.shuffle(long_)
            rng.shuffle(short)
            keep = sorted((long_ + short)[:wcap], key=lambda w: (len(w), w))
            letters = list(sig)
            rng.shuffle(letters)
            levels.append(["".join(letters), keep])
        print("Roue de %d lettres : %d niveaux (sur %d demandés)" % (L, len(picked), need))

    with open("mots.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(words) + "\n")
    with open("niveaux.json", "w", encoding="utf-8") as f:
        json.dump(levels, f, ensure_ascii=False, separators=(",", ":"))
    print("Total : %d niveaux, %d mots dans mots.txt" % (len(levels), len(words)))


if __name__ == "__main__":
    main()
