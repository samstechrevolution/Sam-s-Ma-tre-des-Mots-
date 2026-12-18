#!/usr/bin/env python3
"""Fabrique les dictionnaires et les niveaux de Maître des Mots.

Usage : python3 generer.py [nombre_de_niveaux] [liste_francaise.json ...]

Produit :
  mots_fr.txt   dictionnaire français (toutes les formes : aimons, mangeaient...)
  mots_en.txt   dictionnaire anglais (mots absents du français)
  niveaux.json  les niveaux (lettres de la roue + mots à trouver, en français)

Sources (toutes libres) : Hunspell français (Dicollecte), Hunspell anglais (en_US),
liste /usr/share/dict/american-english, et les listes .json données en argument.
"""
import sys, os, re, json, glob, random, subprocess, unicodedata, itertools
from collections import defaultdict

MIN_LEN, MAX_LEN = 3, 7
# (lettres sur la roue, part des niveaux, mots minimum, mots maximum affichés)
TIERS = [(4, 0.06, 4, 8), (5, 0.19, 6, 10), (6, 0.35, 8, 12), (7, 0.40, 10, 14)]
SEUILS = [3.2, 2.8, 2.4, 2.0, 1.5, 0.0]  # fréquence minimale des mots à trouver (échelle Zipf)


def norm(w):
    w = w.strip().lower().replace("œ", "oe").replace("æ", "ae")
    w = unicodedata.normalize("NFD", w)
    return "".join(c for c in w if unicodedata.category(c) != "Mn").upper()


def decode(b):
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("latin-1")


def unmunch(prefixe):
    """Développe un dictionnaire Hunspell en toutes ses formes (conjugaisons, pluriels...)."""
    for base in ("/usr/share/hunspell/%s" % prefixe,):
        dic, aff = base + ".dic", base + ".aff"
        if os.path.exists(dic) and os.path.exists(aff):
            try:
                r = subprocess.run(["unmunch", dic, aff], capture_output=True, timeout=900)
                mots = [m.split("/")[0] for m in decode(r.stdout).splitlines()]
                print("  unmunch %s : %d formes" % (prefixe, len(mots)))
                return mots
            except Exception as e:
                print("  unmunch %s impossible : %s" % (prefixe, e))
    print("  (pas de dictionnaire Hunspell %s)" % prefixe)
    return []


def lire_json(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
        print("  %s : %d mots" % (chemin, len(d)))
        return [w for w in d if isinstance(w, str)]
    except Exception as e:
        print("  %s illisible : %s" % (chemin, e))
        return []


def lire_texte(chemin):
    if not os.path.exists(chemin):
        return []
    with open(chemin, "rb") as f:
        mots = [m.split("/")[0] for m in decode(f.read()).splitlines()]
    print("  %s : %d mots" % (chemin, len(mots)))
    return mots


def nettoyer(bruts, lettres_ok):
    """Retourne {MOT_SANS_ACCENT: {formes d'origine}}."""
    out = defaultdict(set)
    for w in bruts:
        w = w.strip()
        if not w or w[0].isupper() or not re.fullmatch(lettres_ok, w.lower()):
            continue
        n = norm(w)
        if not re.fullmatch(r"[A-Z]{%d,%d}" % (MIN_LEN, MAX_LEN), n):
            continue
        if not re.search(r"[AEIOUY]", n) or re.search(r"(.)\1\1", n):
            continue
        out[n].add(w.lower())
    return out


def main():
    args = sys.argv[1:]
    total = int(args[0]) if args and args[0].isdigit() else 1000
    jsons = [a for a in args if a.endswith(".json")]

    print("Dictionnaire français :")
    fr_brut = unmunch("fr_FR") + unmunch("fr")
    for j in jsons:
        fr_brut += lire_json(j)
    fr = nettoyer(fr_brut, r"[a-zàâäçéèêëîïôöùûüÿœæ]+")

    print("Dictionnaire anglais :")
    en_brut = unmunch("en_US") + lire_texte("/usr/share/dict/american-english")
    en = nettoyer(en_brut, r"[a-z]+")

    print("Mots français : %d | anglais : %d" % (len(fr), len(en)))
    if len(fr) < 5000:
        sys.exit("Dictionnaire français trop petit : abandon (vérifie l'installation de hunspell-fr).")

    try:
        from wordfreq import zipf_frequency
        def zipf(n):
            return max(zipf_frequency(o, "fr") for o in fr[n])
        zipf("AIMONS" if "AIMONS" in fr else next(iter(fr)))
        print("Fréquences des mots : wordfreq actif")
    except Exception as e:
        print("wordfreq indisponible (%s) : pas de tri par fréquence" % e)
        def zipf(n):
            return 5.0

    freq = {n: zipf(n) for n in fr}

    by_sig = defaultdict(list)
    for w in fr:
        by_sig["".join(sorted(w))].append(w)

    def formables(sig, ok):
        res = set()
        L = len(sig)
        for k in range(MIN_LEN, L + 1):
            for idx in {"".join(sig[i] for i in c) for c in itertools.combinations(range(L), k)}:
                for w in by_sig.get(idx, ()):
                    if ok(w):
                        res.add(w)
        return res

    rng = random.Random(2026)
    levels = []
    for L, part, wmin, wcap in TIERS:
        need = round(total * part)
        picked = []
        for seuil in SEUILS:
            ok = lambda w, s=seuil: freq[w] >= s
            cands = []
            for sig in [s for s in by_sig if len(s) == L]:
                if not any(ok(w) for w in by_sig[sig]):
                    continue  # la roue doit pouvoir former un mot courant de L lettres
                f = formables(sig, ok)
                if len(f) >= wmin:
                    cands.append((sig, f))
            if len(cands) >= need or seuil == SEUILS[-1]:
                rng.shuffle(cands)
                picked = cands[:need]
                print("Roue de %d lettres : %d niveaux (seuil de fréquence %.1f)" % (L, len(picked), seuil))
                break
        picked.sort(key=lambda c: len(c[1]))  # du plus court au plus long
        for sig, f in picked:
            lst = list(f)
            long_ = [w for w in lst if len(w) >= L - 1]
            court = [w for w in lst if len(w) < L - 1]
            rng.shuffle(long_)
            rng.shuffle(court)
            keep = sorted((long_ + court)[:wcap], key=lambda w: (len(w), w))
            lettres = list(sig)
            rng.shuffle(lettres)
            levels.append(["".join(lettres), keep])

    en_seul = sorted(w for w in en if w not in fr)
    with open("mots_fr.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(fr)) + "\n")
    with open("mots_en.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(en_seul) + "\n")
    with open("niveaux.json", "w", encoding="utf-8") as f:
        json.dump(levels, f, ensure_ascii=False, separators=(",", ":"))
    print("Total : %d niveaux | %d mots français | %d mots anglais en plus" % (len(levels), len(fr), len(en_seul)))


if __name__ == "__main__":
    main()
