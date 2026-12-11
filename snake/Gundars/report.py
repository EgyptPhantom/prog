"""Vizuālā atskaite report/report.html no train.py rezultātiem.

    python snake/Gundars/report.py
"""
import html
from collections import Counter
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from gundars_qlearn import (HERE, SEED, QAgent, all_maps, greedy_policy, load_json, make_env,  # noqa: E402
                            play)

REPORT = HERE / "report"
CAUSES = ["siena", "ķermenis", "riņķošana", "soļu limits", "uzvara"]
CAUSE_COLORS = {"siena": "#555555", "ķermenis": "#d62728", "riņķošana": "#ff7f0e", "soļu limits": "#9467bd",
                "uzvara": "#2ca02c"}


def rolling(values, window=100):
    values = np.asarray(values, dtype=float)
    cs = np.cumsum(np.insert(values, 0, 0))
    out = np.empty(len(values))
    for i in range(len(values)):
        lo = max(0, i + 1 - window)
        out[i] = (cs[i + 1] - cs[lo]) / (i + 1 - lo)
    return out


def short(name):
    return name.replace("karte_", "k").replace("Gundars (sava)", "sava")


# ---------------------------------------------------------------- grafiki

def fig_learning(experiments, path):
    trained = [e for e in experiments if e["scores"]]
    fig, axes = plt.subplots(1, len(trained), figsize=(4.2 * len(trained), 4), sharey=True)
    for ax, e in zip(axes, trained):
        ax.plot(e["scores"], ".", markersize=1.5, alpha=0.25, color="tab:blue")
        ax.plot(rolling(e["scores"]), color="tab:red", linewidth=2, label="slīdošais vidējais (100)")
        ax.set_title(e["title"], fontsize=9)
        ax.set_xlabel("Treniņa spēle")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("Āboli spēlē")
    axes[0].legend(fontsize=8, loc="upper left")
    fig.suptitle("Mācīšanās līknes (katrs punkts — viena treniņa spēle, ar izpēti ε)", fontsize=12)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def fig_comparison(experiments, maps, path):
    fig, ax = plt.subplots(figsize=(13, 5))
    width = 0.8 / len(experiments)
    x = np.arange(len(maps) + 1)
    for i, e in enumerate(experiments):
        values = [e["tournament_means"][m] for m in maps]
        values.append(mean(values))
        bars = ax.bar(x + (i - (len(experiments) - 1) / 2) * width, values, width, label=e["title"])
        if e["name"] in ("random", "base") or e.get("best"):
            ax.bar_label(bars, [f"{v:.1f}" for v in values], fontsize=7, padding=1)
    ax.set_xticks(x, [short(m) for m in maps] + ["VIDĒJI"])
    ax.set_ylabel("Vidēji āboli (20 turnīra spēles)")
    ax.set_title("Visi aģenti visās kartēs (turnīra spēles, seed 42–61)")
    ax.legend(fontsize=8, ncol=2)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def fig_deaths(experiments, maps, path):
    shown = [e for e in experiments if e["name"] in ("base",) or e.get("best")]
    fig, axes = plt.subplots(1, len(shown), figsize=(7 * len(shown), 4.5), sharey=True)
    axes = np.atleast_1d(axes)
    for ax, e in zip(axes, shown):
        bottom = np.zeros(len(maps))
        for cause in CAUSES:
            counts = np.array([Counter(g["cause"] for g in e["tournament"][m])[cause] for m in maps])
            if counts.any():
                ax.bar([short(m) for m in maps], counts, bottom=bottom, label=cause, color=CAUSE_COLORS[cause])
                bottom += counts
        ax.set_title(e["title"], fontsize=10)
        ax.set_ylabel("Spēles (no 20)")
        ax.legend(fontsize=8)
    fig.suptitle("Kāpēc spēle beidzās (turnīra spēles)", fontsize=12)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


HEATMAP_SEEDS = range(2000, 2100)   # 100 analīzes spēles katrā kartē (nav turnīra spēles)


def fig_heatmap(agent, title, maps, path):
    """Galvas vieta nāves brīdī 100 spēlēs katrā kartē. Atgriež {karte: Counter(iemesli)}."""
    fig, axes = plt.subplots(2, 3, figsize=(13, 9))
    policy = greedy_policy(agent)
    causes = {}
    for ax, m in zip(axes.flat, maps):
        env = make_env(m, SEED)
        walls = np.zeros((env.height, env.width))
        for r, c in env.walls:
            walls[r, c] = 1
        deaths = np.zeros_like(walls)
        games = [play(policy, m, seed) for seed in HEATMAP_SEEDS]
        causes[m] = Counter(g["cause"] for g in games)
        for g in games:
            if g["cause"] not in ("uzvara", "soļu limits"):
                deaths[g["where"][0], g["where"][1]] += 1
        ax.imshow(walls, cmap="Greys", vmin=0, vmax=1.4)
        shown = np.ma.masked_where(deaths == 0, deaths)
        im = ax.imshow(shown, cmap="YlOrRd", vmin=0, vmax=max(3, deaths.max()))
        for r, c in zip(*np.nonzero(deaths)):
            ax.text(c, r, int(deaths[r, c]), ha="center", va="center", fontsize=6.5, color="black")
        top = ", ".join(f"{k} {v}" for k, v in causes[m].most_common())
        ax.set_title(f"{m}\n{top}", fontsize=9)
        ax.set_xticks([]), ax.set_yticks([])
    fig.colorbar(im, ax=axes, shrink=0.6, label="Nāves šajā šūnā (galvas vieta)")
    fig.suptitle(f"Kur čūska iet bojā (100 spēles katrā kartē) — {title}", fontsize=12)
    fig.savefig(path, dpi=100, bbox_inches="tight")
    plt.close(fig)
    return causes


def render(view, cell=14):
    img = Image.new("RGB", (view.width * cell, view.height * cell), "#101418")
    draw = ImageDraw.Draw(img)
    for r, c in view.walls:
        draw.rectangle([c * cell, r * cell, (c + 1) * cell - 1, (r + 1) * cell - 1], fill="#56606b")
    if view.food:
        r, c = view.food
        draw.ellipse([c * cell + 2, r * cell + 2, (c + 1) * cell - 3, (r + 1) * cell - 3], fill="#e63946")
    for i, (r, c) in enumerate(view.snake):
        color = "#ffd166" if i == 0 else "#2a9d8f"
        draw.rectangle([c * cell + 1, r * cell + 1, (c + 1) * cell - 2, (r + 1) * cell - 2], fill=color)
    return img


def before_after(snapshots, map_name, seed):
    """GIF ar čūsku pēc 10, 100, 1000 un visām treniņa spēlēm. Atgriež [(spēles, āboli, iemesls, soļi, fails)]."""
    rows = []
    for games, data in sorted(snapshots.items(), key=lambda kv: int(kv[0])):
        agent = QAgent.from_json(data)
        game = play(greedy_policy(agent), map_name, seed, record=True)
        frames = [render(v) for v in game["frames"][:600]]
        name = f"after_{games}.gif"
        frames[0].save(REPORT / name, save_all=True, append_images=frames[1:], duration=60, loop=0)
        rows.append((int(games), game["apples"], game["cause"], game["steps"], name))
    return rows


# ---------------------------------------------------------------- HTML

def table(headers, rows):
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def main():
    data = load_json(REPORT / "results.json")
    experiments = data["experiments"]
    maps = all_maps()
    best = next(e for e in experiments if e["name"] == data["best"])
    best["best"] = True
    base = next(e for e in experiments if e["name"] == "base")
    rand = next(e for e in experiments if e["name"] == "random")
    snapshots = load_json(HERE / "artifacts" / "snapshots.json")
    final = load_json(HERE / "q_table.json")
    snapshots[str(data["games"])] = final                       # galīgā tabula salīdzinājumam
    exp = {e["name"]: e for e in experiments}

    def avg(e, names=maps):
        return mean(e["tournament_means"][m] for m in names)

    def tm(name, m):
        return exp[name]["tournament_means"][m]

    def tail(e, n=1000):
        return mean(e["scores"][-n:])

    wall_maps = ["karte_2", "karte_3", "karte_4", "karte_5"]
    fig_learning(experiments, REPORT / "learning.png")
    fig_comparison(experiments, maps, REPORT / "comparison.png")
    fig_deaths(experiments, maps, REPORT / "deaths.png")
    heat = fig_heatmap(QAgent.from_json(final), best["title"], maps, REPORT / "heatmap.png")
    demo_map = "karte_2"
    # Tipiska spēle: turnīra spēle, kurā labākais aģents apēda mediānas ābolu skaitu
    demo_games = best["tournament"][demo_map]
    order = sorted(range(len(demo_games)), key=lambda i: demo_games[i]["apples"])
    demo_seed = SEED + order[len(order) // 2]
    gifs = before_after(snapshots, demo_map, demo_seed)

    base_causes = Counter(g["cause"] for m in wall_maps for g in base["tournament"][m])
    best_causes = Counter(g["cause"] for m in maps for g in best["tournament"][m])
    heat_all = sum(heat.values(), Counter())
    worst_cell_map = max(maps, key=lambda m: heat[m]["riņķošana"])

    exp_rows = []
    for e in experiments:
        val = f"{e['validation_mean']:.2f}" if e["validation_mean"] is not None else "—"
        cells = [f"{e['tournament_means'][m]:.1f}" for m in maps]
        title = f"<b>{html.escape(e['title'])}</b>" if e.get("best") else html.escape(e["title"])
        states = e.get("states", "—")
        exp_rows.append([title, states, val] + cells + [f"<b>{avg(e):.2f}</b>"])

    gif_html = "<div class='gifs'>" + "".join(
        f"<figure><img src='{name}'><figcaption>Pēc {games} spēlēm: {apples} āboli,<br>beigas — {cause} "
        f"({steps} soļi)</figcaption></figure>" for games, apples, cause, steps, name in gifs) + "</div>"
    g10, g100, g1000, gend = gifs

    steps = [f"{html.escape(b['title'])}: {avg(a):.2f} → {avg(b):.2f}"
             for a, b in zip(experiments[1:], experiments[2:])]

    sections = [
        ("Mācīšanās līknes", "learning.png",
         f"Bāzes aģents ar nemainīgu ε=0,1 jau pēc dažiem simtiem spēļu sasniedz griestus ~{tail(exp['base']):.0f} "
         f"ābolu, jo 10 % nejaušu gājienu garai čūskai ātri kļūst nāvējoši. Ar ε samazināšanu no 1 līdz 0,01 "
         f"(70 % spēļu) sākumā ir gandrīz tikai izpēte, līkne strauji kāpj ap 12–14 tūkst. spēli, kad ε kļūst mazs, "
         f"un beigās sasniedz ~{tail(exp['decay']):.0f}. Savas pazīmes karte_1 dod ~{tail(exp['features']):.0f}. "
         f"Treniņā visās kartēs līkne ir zemāka (~{tail(exp['multimap']):.0f}), jo daļa spēļu ir grūtajās "
         "kartēs ar sienām, un vēl kāpj — vairāk spēļu to vēl uzlabotu.", ""),
        ("Pirms un pēc", None,
         f"Labākā aģenta tabula pēc 10, 100, 1000 un {data['games']} treniņa spēlēm, viena un tā pati spēle kartē "
         f"{demo_map} (seed {demo_seed} — spēle ar mediānas rezultātu). Pēc 10 un 100 spēlēm ε vēl ir gandrīz 1, tabula gandrīz tukša, un čūska "
         f"apēd {g10[1]} un {g100[1]} ābolus. Pēc 1000 — {g1000[1]}. Pēc visa treniņa — {gend[1]} āboli: čūska "
         "iet uz ābolu, apiet sienu un savu ķermeni.", gif_html),
        ("Salīdzinājums visās kartēs", "comparison.png",
         f"Nejaušais aģents vidēji apēd {avg(rand):.2f} ābolus, bāzes Q tabula {avg(base):.2f}, labākais "
         f"{avg(best):.2f}. <b>Sienas:</b> bāzes aģents trenēts tikai karte_1, tur {tm('base', 'karte_1'):.1f}, bet "
         f"karte_2 {tm('base', 'karte_2'):.1f} un karte_3 {tm('base', 'karte_3'):.1f}. Tā 11 pazīmes rāda tikai "
         "blakus šūnas un ābola virzienu: ja ābols ir aiz sienas, labākais gājiens pēc tabulas ir iet uz to, "
         "atduras un griežas atpakaļ — čūska riņķo (4. att.). Turklāt sienu kartēs ir stāvokļi, kurus tā karte_1 "
         "nekad neredzēja. Uzlabojumi pēc kārtas: " + "; ".join(steps) + ". ε samazināšana un atalgojums par "
         "tuvošanos šajā salīdzinājumā rezultātu pasliktināja: pirmais iemācījās karte_1 specifiskus "
         "paradumus, otrais vēl stiprāk velk čūsku taisni uz ābolu, arī tad, ja ceļu aizšķērso siena.",
         table(["Aģents", "Stāvokļi", "Valid."] + [short(m) for m in maps] + ["Vidēji"], exp_rows)),
        ("Nāves iemesli", "deaths.png",
         f"Bāzes aģents kartēs ar sienām: riņķošana {base_causes['riņķošana']}, ķermenis "
         f"{base_causes['ķermenis']}, siena {base_causes['siena']} no {sum(base_causes.values())} spēlēm — "
         "galvenā problēma ir riņķošana aiz sienas, nevis ietriekšanās tajā (briesmas blakus šūnā tas redz). "
         f"Labākajam aģentam: ķermenis {best_causes['ķermenis']}, riņķošana {best_causes['riņķošana']}, siena "
         f"{best_causes['siena']} no {sum(best_causes.values())}. Atvērtās kartēs čūska izaug gara un "
         "iet bojā, ietriecoties sevī; koridoru kartēs (karte_4, karte_5) joprojām riņķo.", ""),
        ("Siltumkarte", "heatmap.png",
         f"Galvas vieta nāves brīdī 100 spēlēs katrā kartē (seed 2000–2099, ne turnīra spēles). Kopā: "
         + ", ".join(f"{k} {v}" for k, v in heat_all.most_common()) + ". Nāves koncentrējas pie iekšējām sienām "
         f"un šauros koridoros; visvairāk riņķošanas ir {worst_cell_map} ({heat[worst_cell_map]['riņķošana']} "
         "no 100), kur ābols bieži ir citā koridorā un ceļš uz to ved prom no ābola.", ""),
    ]

    toc = "".join(f"<li><a href='#fig{i}'>{i}. att. {html.escape(t)}</a></li>" for i, (t, *_ ) in
                  enumerate(sections, 1))
    body = ""
    for i, (title, image, text, extra) in enumerate(sections, 1):
        img = f"<img src='{image}' alt='{html.escape(title)}'>" if image else ""
        body += (f"<section id='fig{i}'><h2>{i}. attēls. {html.escape(title)}</h2>{img}{extra}"
                 f"<p class='concl'><b>Secinājums.</b> {text}</p></section>")

    summary = (
        f"<p><b>Labākais aģents</b> (izvēlēts pēc validācijas spēlēm, seed 900–919): "
        f"{html.escape(best['title'])}. Turnīra spēlēs (seed 42–61) vidēji <b>{avg(best):.2f}</b> āboli visās "
        f"{len(maps)} kartēs, nejaušais — {avg(rand):.2f}, bāzes — {avg(base):.2f} (skat. 3. att.).</p>"
        f"<p>Pārnese: savā kartē <i>karte.txt</i>, kurā aģents netika trenēts, tas apēd vidēji "
        f"{best['tournament_means'][maps[-1]]:.1f} ābolus. Treniņš: {data['games']} spēles katram eksperimentam, "
        f"α={data['alpha']}, γ={data['gamma']}.</p>")
    (REPORT / "report.html").write_text(f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8"><title>Čūska, kas mācās — Gundars</title>
<style>
 body {{ font-family: system-ui, sans-serif; max-width: 1150px; margin: 2em auto; padding: 0 1em; line-height: 1.5; }}
 img {{ max-width: 100%; border: 1px solid #ddd; }}
 table {{ border-collapse: collapse; margin: 1em 0; font-size: 14px; }}
 td, th {{ border: 1px solid #ccc; padding: 3px 8px; text-align: right; }}
 td:first-child, th:first-child {{ text-align: left; }}
 .summary {{ background: #f3f7f3; padding: 1em 1.5em; border-left: 4px solid #4a4; }}
 .concl {{ background: #f7f7f7; padding: .6em 1em; }}
 .gifs {{ display: flex; gap: 1em; flex-wrap: wrap; }}
 .gifs figure {{ margin: 0; }}
</style></head><body>
<h1>Čūska, kas mācās (Q-learning) — Gundars</h1>
<div class="summary">{summary}</div>
<h2>Saturs</h2><ol style="list-style:none;padding-left:0">{toc}</ol>
{body}
<hr><p><small>Atskaiti izveidoja <code>report.py</code> no <code>train.py</code> rezultātiem.</small></p>
</body></html>""", encoding="utf-8")
    print(f"Atskaite: {REPORT / 'report.html'}")


if __name__ == "__main__":
    main()
