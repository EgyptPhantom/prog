"""Interaktīva angļu filmu atsauksmju klasifikācija."""

import joblib
from sentiment import CLASSES, MODEL, clean_text, matrix, recover_model


def main():
    if MODEL.exists():
        model = joblib.load(MODEL)
    else:
        print("Modeļa fails nav atrasts. Apmācu modeli ar treniņa datiem…", flush=True)
        model = recover_model()
    while True:
        try:
            text = input("Atsauksme angliski (tukša rinda vai q beidz darbu): ").strip()
        except EOFError:
            break
        if not text or text.lower() == "q":
            break
        estimator = model["estimator"]
        prob = estimator.predict_proba(matrix(model, [clean_text(text)]))[0]
        index = prob.argmax()
        print(f"{CLASSES[estimator.classes_[index]]} · pārliecība {100*prob[index]:.2f}%")


if __name__ == "__main__":
    main()
