"""Izveido report.html: grafiki + atsauksmes, kur vārdi iekrāsoti pēc svara.

Palaišana (pēc imdb_model.py, kas uzzīmē grafikus):  python html_report.py
"""
import base64
import html
import os
import re

from imdb_model import EXPERIMENTS, HERE, clean, get_imdb_data

MY_EXAMPLES = ["This movie was wonderful, I loved it.",
               "This movie was not good.",
               "Boring plot and terrible acting.",
               "I expected it to be awful, but it was actually great."]


def word_scores(model, review):
    """Katra vārda ieguldījums lēmumā; vārdu pāra svaru sadala abiem vārdiem."""
    vec, clf = model[0], model[-1]
    row = vec.transform([review])
    names = vec.get_feature_names_out()
    contrib = {names[i]: v * clf.coef_[0][i] for i, v in zip(row.indices, row.data)}
    text = clean(review)
    words = list(re.finditer(r"\b\w\w+\b", text))  # tā pati vārdu dalīšana kā TfidfVectorizer
    tokens = [m.group() for m in words]
    scores = [contrib.get(t, 0) / max(tokens.count(t), 1) for t in tokens]
    pairs = [f"{a} {b}" for a, b in zip(tokens, tokens[1:])]
    for i, pair in enumerate(pairs):
        half = contrib.get(pair, 0) / pairs.count(pair) / 2
        scores[i] += half
        scores[i + 1] += half
    return text, words, scores


def card(model, title, review):
    text, words, scores = word_scores(model, review)
    top = max(map(abs, scores), default=0) or 1
    out, end = [], 0
    for m, s in zip(words, scores):
        color = "22,163,74" if s > 0 else "220,38,38"
        alpha = min(abs(s) / top, 1) * 0.75
        out.append(html.escape(text[end:m.start()]))
        out.append(f'<span style="background:rgba({color},{alpha:.2f})">{html.escape(m.group())}</span>')
        end = m.end()
    out.append(html.escape(text[end:]))
    p = model.predict_proba([review])[0][1]
    guess = "GOOD" if p >= 0.5 else "BAD"
    return (f'<article><h3>{html.escape(title)}</h3>'
            f'<p class="guess {guess}">Program says: {guess} ({max(p, 1 - p):.0%} sure)</p>'
            f'<p>{"".join(out)}</p></article>')


def image(name, title, explanation):
    with open(os.path.join(HERE, name), "rb") as f:
        data = base64.b64encode(f.read()).decode()
    return f'<h2>{title}</h2><p>{explanation}</p><img alt="{title}" src="data:image/png;base64,{data}">'


def main():
    train_x, train_y, test_x, test_y = get_imdb_data()
    print("Trenē modeli...")
    model = EXPERIMENTS[-1][1]().fit(train_x, train_y)
    pred = model.predict(test_x)
    accuracy = (pred == test_y).mean()

    short = [i for i in range(len(test_x)) if 30 <= len(test_x[i].split()) <= 70]
    label = {0: "BAD", 1: "GOOD"}

    def pick(true, guessed, count):
        return [i for i in short if test_y[i] == true and pred[i] == guessed][:count]

    chosen = pick(1, 1, 2) + pick(0, 0, 2) + pick(0, 1, 1) + pick(1, 0, 1)
    real = "".join(
        card(model, f"Real review #{i}: truly {label[test_y[i]]}"
             + ("" if pred[i] == test_y[i] else " (the program got this wrong)"), test_x[i])
        for i in chosen)
    mine = "".join(card(model, "Made-up example", r) for r in MY_EXAMPLES)

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IMDB movie review results</title>
<style>
body{{font:17px/1.7 system-ui,sans-serif;max-width:820px;margin:0 auto;padding:24px;color:#1f2933;background:#fff}}
img{{max-width:100%}}
article{{border:1px solid #d9dee3;border-radius:10px;padding:4px 18px;margin:16px 0}}
h3{{margin-bottom:0}}
span{{border-radius:3px;padding:1px 2px}}
.guess{{font-weight:700;margin-top:0}} .GOOD{{color:#15803d}} .BAD{{color:#b91c1c}}
</style></head><body>
<h1>Is this movie review good or bad?</h1>
<p>The program guesses right <b>{accuracy:.1%}</b> of the time on {len(test_x):,} reviews it did not learn from.</p>
<h2>Examples with colored words</h2>
<p><span style="background:rgba(22,163,74,.55)">Green</span> words push toward GOOD.
<span style="background:rgba(220,38,38,.55)">Red</span> words push toward BAD.
Darker color means a stronger push. Colors compare words inside one review only.</p>
{mine}
{real}
{image("experiments.png", "Which version was best?", "Taller bars are better. The axis starts at 80%.")}
{image("confusion_matrix.png", "Right and wrong guesses", "The two dark squares are correct guesses.")}
{image("top_words.png", "Strongest words", "A longer bar means a stronger word.")}
</body></html>"""
    path = os.path.join(HERE, "report.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    print("Gatavs:", path)


if __name__ == "__main__":
    main()
