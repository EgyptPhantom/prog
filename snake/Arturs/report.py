"""Visi eksperimenti un vizuālā atskaite report/report.html.

    python report.py         # ~3 min (eksperimenti paralēli)

Vajag numpy, matplotlib un Pillow. Treniņš ir deterministisks (fiksētas sēklas), tāpēc E7 te
iegūst to pašu tabulu, ko train.py saglabā q_table.json.
"""
import html
import json
import random
import sys
import time
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import train  # noqa: E402
from train import (BEST, EVAL_SEEDS, EXPERIMENTS, MAP_LABELS, MAPS, OWN_MAP, QAgent,  # noqa: E402
                   config, evaluate, make_env, play_game)

HERE = Path(__file__).resolve().parent
OUT = HERE / "report"
ALL_MAPS = MAPS + [OWN_MAP]
DEATH_SEEDS = range(2000, 2200)          # nāves iemesliem un siltumkartei: 200 spēles katrā kartē
SNAPSHOTS = (10, 100, 1000)
GIF_MAP = "karte_2"
SNAPSHOT_EXP = "E5"     # tie paši iestatījumi kā E7, bet 3000 spēles: pēc 1000 spēlēm ε jau ir 0,45
CAUSES = ["siena", "ķermenis", "riņķošana", "limits", "uzvara"]
CAUSE_COLORS = {"siena": "#6b7280", "ķermenis": "#d97706", "riņķošana": "#7c3aed",
                "limits": "#94a3b8", "uzvara": "#16a34a"}
COLORS = {"Nejaušais": "#9ca3af", "E1": "#2563eb", "E7": "#dc2626"}


class RandomAgent(QAgent):
    """Nejaušais aģents (atskaites punkts): vienmēr nejaušs gājiens."""

    def __init__(self):
        super().__init__("basic")
        self.rng = random.Random(42)

    def state(self, view):
        return ""

    def choose(self, s, eps):
        return self.rng.choice((0, 1, 2))


def deaths(agent):
    """Nāves iemesli un šūnas 200 spēlēs katrā kartē."""
    out = {}
    for m in ALL_MAPS:
        causes, cells = Counter(), Counter()
        for sd in DEATH_SEEDS:
            _, _, cause, cell = play_game(agent, make_env(m, sd))
            causes[cause] += 1
            if cell is not None and cause in ("siena", "ķermenis", "riņķošana"):
                cells[cell] += 1
        out[m] = {"causes": dict(causes), "cells": [[r, c, n] for (r, c), n in cells.items()]}
    return out


def run_experiment(name):
    cfg = config(name)
    t0 = time.perf_counter()
    agent, scores, saved = train.train(cfg, snapshots=SNAPSHOTS if name == SNAPSHOT_EXP else ())
    seconds = time.perf_counter() - t0
    res = {"name": name, "title": cfg.title, "scores": scores, "seconds": seconds,
           "states": len(agent.q), "eval": evaluate(agent, ALL_MAPS, EVAL_SEEDS)}
    if name in ("E1", BEST):
        res["deaths"] = deaths(agent)
    if name == SNAPSHOT_EXP:
        res["snapshots"] = saved
    if name == BEST:
        res["final"] = agent.q
    return res


def run_random():
    agent = RandomAgent()
    return {"name": "Nejaušais", "eval": evaluate(agent, ALL_MAPS, EVAL_SEEDS), "deaths": deaths(agent)}


# ================================================================ attēli
def moving_avg(x, w):
    x = np.asarray(x, dtype=float)
    if len(x) < w:
        return x
    c = np.cumsum(np.insert(x, 0, 0.0))
    return np.concatenate([np.full(w - 1, np.nan), (c[w:] - c[:-w]) / w])


def fig_learning(results, path):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1.2, 1]})
    cmap = plt.get_cmap("tab10")
    for k, r in enumerate(results[:-1]):
        a1.plot(moving_avg(r["scores"], 100), label=f"{r['name']}: {r['title']}", color=cmap(k), lw=1.6)
    a1.set(title="E1–E6: āboli spēlē (slīdošais vidējais, 100 spēles)", xlabel="treniņa spēle",
           ylabel="āboli")
    a1.legend(fontsize=8, loc="upper left")
    best = results[-1]
    a2.plot(best["scores"], color="#fca5a5", lw=0.3, label="katra spēle")
    a2.plot(moving_avg(best["scores"], 500), color="#dc2626", lw=2, label="slīdošais vidējais (500)")
    a2.set(title=f"{best['name']}: {best['title']}", xlabel="treniņa spēle", ylabel="āboli")
    a2.legend(fontsize=8, loc="upper left")
    for a in (a1, a2):
        a.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def fig_comparison(rand, e1, best, path):
    labels = [MAP_LABELS[m] for m in ALL_MAPS]
    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(9, 4.3))
    for k, (name, r) in enumerate((("Nejaušais", rand), ("E1 bāze", e1), (f"{best['name']} labākais", best))):
        vals = [r["eval"][m] for m in ALL_MAPS]
        bars = ax.bar(x + (k - 1) * 0.27, vals, 0.27, label=name,
                      color=list(COLORS.values())[k])
        ax.bar_label(bars, fmt="%.1f", fontsize=8, padding=2)
    ax.set_xticks(x, labels)
    ax.set(ylabel="vidēji āboli (sēklas 42–61)", title="Nejaušais, bāzes un labākais aģents visās kartēs")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def fig_deaths(e1, best, path):
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8), sharey=True)
    for ax, r, title in ((axes[0], e1, "E1 bāze"), (axes[1], best, f"{best['name']} labākais")):
        left = np.zeros(len(ALL_MAPS))
        for cause in CAUSES:
            vals = np.array([r["deaths"][m]["causes"].get(cause, 0) for m in ALL_MAPS]) / len(DEATH_SEEDS) * 100
            if vals.any():
                ax.barh([MAP_LABELS[m] for m in ALL_MAPS], vals, left=left, label=cause,
                        color=CAUSE_COLORS[cause])
            left += vals
        ax.set(title=f"{title}: kā beidzas spēle", xlabel="% no 200 spēlēm", xlim=(0, 100))
        ax.invert_yaxis()
    axes[1].legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def fig_heatmap(e1, best, path):
    fig, axes = plt.subplots(2, len(ALL_MAPS), figsize=(15, 7))
    for row, (r, title) in enumerate(((e1, "E1 bāze"), (best, f"{best['name']} labākais"))):
        for col, m in enumerate(ALL_MAPS):
            env = make_env(m, 0)
            grid = np.zeros((env.height, env.width))
            for rr, cc, n in r["deaths"][m]["cells"]:
                if 0 <= rr < env.height and 0 <= cc < env.width:
                    grid[rr, cc] += n
            ax = axes[row][col]
            shown = np.ma.masked_where(grid == 0, grid)
            wall = np.zeros((env.height, env.width, 4))
            for (wr, wc) in env.walls:
                wall[wr, wc] = (0.25, 0.25, 0.3, 1)
            ax.imshow(np.ones((env.height, env.width)), cmap="gray", vmin=0, vmax=1)
            im = ax.imshow(shown, cmap="hot_r", vmin=0)
            ax.imshow(wall)
            ax.set_title(f"{title} — {MAP_LABELS[m]}", fontsize=9)
            ax.set_xticks([])
            ax.set_yticks([])
            fig.colorbar(im, ax=ax, fraction=0.04)
    fig.suptitle("Kur čūska iet bojā (200 spēles katrā kartē; tumšs = siena)")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def make_gif(table, features, map_name, path, max_steps=900, every=1):
    agent = QAgent(features)
    agent.q = table
    env = make_env(map_name, EVAL_SEEDS[0])
    frames, cell = [], 14
    w, h = env.width * cell, env.height * cell + 18

    def draw(view):
        img = Image.new("RGB", (w, h), "#f8fafc")
        d = ImageDraw.Draw(img)
        for (r, c) in view.walls:
            d.rectangle([c * cell, r * cell, c * cell + cell - 1, r * cell + cell - 1], fill="#334155")
        if view.food:
            r, c = view.food
            d.ellipse([c * cell + 2, r * cell + 2, c * cell + cell - 3, r * cell + cell - 3], fill="#dc2626")
        for k, (r, c) in enumerate(view.snake):
            d.rectangle([c * cell + 1, r * cell + 1, c * cell + cell - 2, r * cell + cell - 2],
                        fill="#14532d" if k == 0 else "#22c55e")
        d.text((4, env.height * cell + 3), f"aboli: {len(view.snake) - 3}", fill="#0f172a")
        frames.append(img)

    steps = [0]

    def on_step(view):
        steps[0] += 1
        if steps[0] % every == 0:
            draw(view)

    draw(env.reset())
    score, *_ = play_game(agent, env, max_steps=max_steps, on_step=on_step)
    frames += [frames[-1]] * 25                               # beigās mazliet pauze
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=60, loop=0, optimize=True)
    return score


# ================================================================ HTML
def apples(n):
    return f"{n} ābols" if n % 10 == 1 and n % 100 != 11 else f"{n} āboli"


def fmt(x):
    return f"{x:.1f}".replace(".", ",")


def write_html(results, rand, gif_scores, snap_avg, path):
    e1, best = results[0], results[-1]
    by = {r["name"]: r for r in results}
    avg3 = {r["name"]: sum(r["eval"][m] for m in MAPS) / 3 for r in results}
    avg3_rand = sum(rand["eval"][m] for m in MAPS) / 3

    rows = [f"<tr><td>—</td><td>Nejaušais</td>" + "".join(f"<td>{fmt(rand['eval'][m])}</td>" for m in ALL_MAPS)
            + f"<td>{fmt(avg3_rand)}</td><td>—</td><td>—</td></tr>"]
    for r in results:
        b = " class='best'" if r["name"] == BEST else ""
        rows.append(f"<tr{b}><td>{r['name']}</td><td>{html.escape(r['title'])}</td>"
                    + "".join(f"<td>{fmt(r['eval'][m])}</td>" for m in ALL_MAPS)
                    + f"<td><b>{fmt(avg3[r['name']])}</b></td><td>{r['states']}</td><td>{r['seconds']:.0f} s</td></tr>")

    def share(r, m, cause):
        return r["deaths"][m]["causes"].get(cause, 0) / len(DEATH_SEEDS) * 100

    e1_loop = sum(share(e1, m, "riņķošana") for m in MAPS[1:]) / 2
    e1_body1 = share(e1, "karte_1", "ķermenis")
    best_body = sum(share(best, m, "ķermenis") for m in MAPS) / len(MAPS)
    best_loop = sum(share(best, m, "riņķošana") for m in MAPS) / len(MAPS)
    best_loop_own = share(best, OWN_MAP, "riņķošana")

    figures = [
        ("learning_curves.png", "Mācīšanās līknes",
         f"Visi aģenti sāk ar ~0 āboliem un strauji uzlabojas, kad ε nokrīt zem ~0,4. E1 trenējas tikai vieglākajā "
         f"kartē_1, tāpēc sākumā tā līkne ir augstāk; no eksperimentiem 3 kartēs strupceļa biti un α samazināšana (E4, E5) "
         f"ceļ līkni krietni augstāk nekā bāze (E2), bet atalgojums par tuvošanos ābolam (E6) to nolaiž. "
         f"{best['name']} treniņā sasniedz ~{fmt(np.nanmax(moving_avg(best['scores'], 500)))} ābolus spēlē (ar ε = 0,01)."),
        (None, f"Pirms un pēc: čūska pēc 10, 100 un 1000 spēlēm un gala tabula ({GIF_MAP}, sēkla 42)",
         f"Pēc 10 un 100 spēlēm tabula vēl gandrīz tukša, un čūska drīz nomirst (vidēji {fmt(snap_avg[10])} un "
         f"{fmt(snap_avg[100])} āboli). Pēc 1000 spēlēm tā jau iet uz ābolu (vidēji {fmt(snap_avg[1000])}), "
         f"bet vēl ātri iet bojā; gala tabula ({BEST}) apēd vidēji {fmt(snap_avg['final'])}."),
        ("comparison.png", "Salīdzinājums visās kartēs",
         f"Nejaušais aģents gandrīz neko neapēd ({fmt(avg3_rand)}), bāze E1 ({fmt(avg3['E1'])}) labi spēlē tikai kartē, "
         f"kurā trenēta, bet {best['name']} ({fmt(avg3[best['name']])}) spēlē labi arī kartēs ar sienām. Savā kartē, "
         f"kurā tas nav trenēts, tas apēd {fmt(best['eval'][OWN_MAP])} — mazāk, bet daudz vairāk nekā bāze "
         f"({fmt(e1['eval'][OWN_MAP])})."),
        ("deaths.png", "Nāves iemesli",
         f"Bāze kartēs ar sienām lielākoties iet bojā no riņķošanas ({fmt(e1_loop)} % spēļu kartē_2 un kartē_3): "
         f"kad ābols ir aiz sienas, tās 11 pazīmes katrā solī ir vienādas, un čūska griežas vienā vietā, līdz nomirst "
         f"badā. Kartē_1 bāze mirst, ietriecoties sevī ({fmt(e1_body1)} %). {best['name']} trenētajās kartēs riņķo reti "
         f"({fmt(best_loop)} %), tā galvenais nāves iemesls ir paša ķermenis ({fmt(best_body)} %); savā kartē tas "
         f"vēl riņķo {fmt(best_loop_own)} % spēļu."),
        ("heatmap.png", "Siltumkarte: kur čūska iet bojā",
         "Bāzei kartēs ar sienām ir viens tumšs punkts tieši pie sienas: tur, kur ābols ir aiz sienas, čūska riņķo, "
         "līdz nomirst badā. Labākais aģents mirst izkliedēti visā laukumā, kur garā čūska ieslēdz pati sevi; savā kartē — "
         "biežāk ap iekšējām sienām."),
    ]
    sections, n = [], 0
    for img, title, text in figures:
        n += 1
        if img:
            media = f"<img src='{img}' alt='{html.escape(title)}'>"
        else:
            media = "<div class='gifs'>" + "".join(
                f"<figure><img src='snake_{k}.gif' alt='pēc {k}'><figcaption>"
                f"{f'{SNAPSHOT_EXP} pēc {k} spēlēm' if k != 'final' else f'{BEST} gala tabula'}: {apples(gif_scores[k])} (20 spēlēs vidēji {fmt(snap_avg[k])})"
                f"</figcaption></figure>" for k in (*SNAPSHOTS, "final")) + "</div>"
        sections.append(f"<section id='fig{n}'><h2>{n}. attēls. {html.escape(title)}</h2>{media}"
                        f"<p class='concl'>{html.escape(text)}</p></section>")

    doc = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8"><title>Čūska, kas mācās — atskaite</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#0f172a;line-height:1.5}}
table{{border-collapse:collapse;font-size:14px;margin:10px 0}} td,th{{border:1px solid #cbd5e1;padding:4px 8px;text-align:right}}
td:nth-child(2),th:nth-child(2){{text-align:left}} tr.best{{background:#fef2f2}} th{{background:#f1f5f9}}
img{{max-width:100%}} section{{margin:28px 0}} .concl{{background:#f8fafc;border-left:4px solid #2563eb;padding:6px 12px}}
.gifs{{display:flex;gap:12px;flex-wrap:wrap}} figure{{margin:0;text-align:center;font-size:13px}}
</style></head><body>
<h1>Čūska, kas mācās (Q-learning) — Artūrs</h1>
<p>Čūska sāk ar tukšu Q tabulu un visu iemācās no atalgojuma. Vērtēšana: 20 spēles katrā kartē ar turnīra sēklām 42–61,
ε = 0, līdz 5000 soļiem. Kolonna „sava” ir mana karte <code>karte.txt</code>, kurā neviens aģents nav trenēts (pārnese).
Mācīšanās gaita ir <a href="#fig1">1. attēlā</a>, „pirms un pēc” — <a href="#fig2">2. attēlā</a>, aģentu salīdzinājums —
<a href="#fig3">3. attēlā</a>, nāves iemesli — <a href="#fig4">4. attēlā</a>, un nāves vietas — <a href="#fig5">5. attēlā</a>.</p>
<h2>Eksperimenti</h2>
<table><tr><th>Nr.</th><th>Eksperiments</th>{''.join(f'<th>{MAP_LABELS[m]}</th>' for m in ALL_MAPS)}
<th>Vidēji 3 kartēs</th><th>Stāvokļi</th><th>Treniņš</th></tr>
{''.join(rows)}</table>
<p>Katrs eksperiments pievieno vienu izmaiņu iepriekšējam (izņemot E6, kas ir E5 ar citu atalgojumu). Labākais ir
<b>{best['name']}</b>: {fmt(avg3[best['name']])} āboli vidēji, t. i., {avg3[best['name']] / max(avg3['E1'], 0.1):.1f}× vairāk nekā bāze.</p>
{''.join(sections)}
</body></html>"""
    path.write_text(doc, encoding="utf-8")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # vecāka konsole var nemācēt ε, ā, ē
    OUT.mkdir(exist_ok=True)
    t0 = time.perf_counter()
    names = [c.name for c in EXPERIMENTS]
    order = sorted(names, key=lambda n: -config(n).games)          # garākais vispirms
    with Pool() as pool:
        rand_job = pool.apply_async(run_random)
        results = dict(zip(order, pool.map(run_experiment, order)))
        rand = rand_job.get()
    results = [results[n] for n in names]
    print(f"Eksperimenti gatavi: {time.perf_counter() - t0:.0f} s")

    e1, best = results[0], results[-1]
    fig_learning(results, OUT / "learning_curves.png")
    fig_comparison(rand, e1, best, OUT / "comparison.png")
    fig_deaths(e1, best, OUT / "deaths.png")
    fig_heatmap(e1, best, OUT / "heatmap.png")
    feats = config(BEST).features
    gif_scores, snap_avg = {}, {}
    snaps = next(r for r in results if r["name"] == SNAPSHOT_EXP)["snapshots"]
    for k in (*SNAPSHOTS, "final"):
        table = best["final"] if k == "final" else snaps[k]
        gif_scores[k] = make_gif(table, feats, GIF_MAP, OUT / f"snake_{k}.gif",
                                 every=1 if k != "final" else 2)
        agent = QAgent(feats)
        agent.q = table
        snap_avg[k] = evaluate(agent, [GIF_MAP], EVAL_SEEDS)[GIF_MAP]
    write_html(results, rand, gif_scores, snap_avg, OUT / "report.html")

    summary = {"random": rand["eval"],
               "experiments": [{k: r[k] for k in ("name", "title", "eval", "states", "seconds")} for r in results],
               "deaths": {"E1": e1["deaths"], best["name"]: best["deaths"], "random": rand["deaths"]}}
    with open(OUT / "results.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print(f"Gatavs {time.perf_counter() - t0:.0f} s: {OUT / 'report.html'}")
    for r in [{"name": "Nejaušais", "eval": rand["eval"]}] + results:
        print(f"  {r['name']:<10}" + "".join(f"{MAP_LABELS[m]:>9} {r['eval'][m]:5.1f}" for m in ALL_MAPS))


if __name__ == "__main__":
    main()
