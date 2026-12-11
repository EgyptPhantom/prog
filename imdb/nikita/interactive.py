"""Interaktīvā pārbaude: ieraksti savu atsauksmi angļu valodā un redzi modeļa prognozi un pārliecību.

    python imdb/nikita/interactive.py                 # labākais modelis (NB-SVM), treniņš ~1 min
    python imdb/nikita/interactive.py "I loved it"    # viena atsauksme no komandrindas

Modeli katru reizi uztrenē no jauna, nevis ielādē no pickle faila: pickle var izpildīt svešu kodu,
tāpēc gatavus modeļu failus no repozitorija neielādējam.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sentiment import EXPERIMENTS, MAX_INPUT_CHARS, SentimentModel, get_imdb_data  # noqa: E402

BEST_ID = "E7"     # labākais pēc validācijas (sk. README.md); maini, ja grib cits


def describe(model, text):
    prob = float(model.predict_proba([text])[0])
    label = "POZITĪVA" if prob >= 0.5 else "NEGATĪVA"
    conf = prob if prob >= 0.5 else 1 - prob
    words = sorted(model.word_contributions(text), key=lambda x: -abs(x[1]))[:5]
    top = ", ".join(f"{w} ({v:+.2f})" for w, v in words if v)
    return f"{label}  pārliecība {conf:.1%}  (P(pozitīva) = {prob:.3f})" + (f"\n  ietekmīgākie vārdi: {top}" if top else "")


def main(argv):
    exp = next(e for e in EXPERIMENTS if e[0] == BEST_ID)
    print(f"Trenē modeli {exp[0]} — {exp[1]} ...")
    train_x, train_y, _, _ = get_imdb_data()
    model = SentimentModel(exp).fit(train_x, train_y)
    if argv:
        print(describe(model, " ".join(argv)))
        return
    print(f"Gatavs. Ieraksti atsauksmi (līdz {MAX_INPUT_CHARS} simboliem), tukša rinda — beigas.")
    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            break
        print(describe(model, text))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    main(sys.argv[1:])
