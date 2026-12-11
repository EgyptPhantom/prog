"""Visi eksperimenti un vizuālā atskaite: report/report.html ar attēliem blakus.

    python report.py        # ~1-2 min (eksperimenti iet paralēli)

Eksperimenti ir soli pa solim, kā RULES.md 5. nodaļā: nejaušais -> bāze -> sienas -> uzlabojumi -> pārnese.
Turnīra sēklas (42-61) lieto tikai vērtēšanai. Nāves iemesliem un siltumkartei: 100 citas sēklas katrā kartē.
"""
import html
import json
import random
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from train import (BASE_MAPS, BEST, MAP_LABELS, OWN_MAP, Config, QLearner, SnakeEnv,  # noqa: E402
                   evaluate, mean, play_episode, train)

REPORT = HERE / "report"
ALL_MAPS = BASE_MAPS + (OWN_MAP,)
DEATH_SEEDS = range(3000, 3100)
DEV_SEEDS = range(2000, 2020)   # eksperimentu salīdzināšanai: ne treniņa, ne turnīra sēklas
GIF_SEED = 7000
GIF_MAP = "karte_3"
SNAPSHOTS = (10, 100, 1000)

# Paletes lomas (dataviz atsauces palete, gaišais režīms)
INK, INK2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]   # kategoriju secība, nekad nepārkārtota
WALL = "#3d3d3d"
HEAD, BODY, FOOD = "#0b6b1b", "#2fa84a", "#ec4647"
DEATH_ORDER = ["siena", "ķermenis", "riņķošana", "limits"]

EXPERIMENTS = [
    Config("E1 Bāze", "basic", ("karte_1",), 2000, eps_start=0.1, eps_decay=0,
           note="basic_features, tikai karte_1, ε = 0,1 visu laiku"),
    Config("E2 ε samazināšana", "basic", ("karte_1",), 2000,
           note="kā E1, bet ε no 1 līdz 0,01 (vairāk izpētes sākumā)"),
    Config("E3 Relatīvās pazīmes", "relative", ("karte_1",), 2000,
           note="briesmas + ābola puse pret čūskas skatu (64 stāvokļi)"),
    Config("E4 Attālums + strupceļi", "full", ("karte_1",), 2000,
           note="attālums līdz šķērslim 3 virzienos + strupceļa biti"),
    Config("E5 Treniņš 3 kartēs", "full", BASE_MAPS, 3000,
           note="E4 pazīmes, kartes pa kārtai"),
    Config("E6 + aizšķērsots ābols", "blocked", BASE_MAPS, 3000,
           note="+ 2 biti: vai ceļš ābola virzienā aizšķērsots"),
    Config("E7 + cits atalgojums", "blocked", BASE_MAPS, 3000, shaping=True,
           note="E6 + treniņā ±0,1 par tuvošanos/attālināšanos no ābola"),
    Config("E8 Ilgāks treniņš bez E6", "full", BASE_MAPS, 6000, alpha_end=0.01, checkpoint=250,
           note="E5 pazīmes ar E11 treniņu: vai uzlabojums nāk tikai no treniņa?"),
    Config("E9 γ = 0,95", "blocked", BASE_MAPS, 6000, gamma=0.95, alpha_end=0.01, checkpoint=250,
           note="kā E11, bet tālredzīgāka čūska"),
    Config("E10 Bez strupceļiem", "no_dead_end", BASE_MAPS, 6000, alpha_end=0.01, checkpoint=250,
           note="E11 bez 3 strupceļa bitiem: cik tie dod?"),
    replace(BEST, name="E11 Labākais",
            note="E6 + α 0,1→0,01, 6000 spēles, labākā kontrolpunkta tabula"),
]
BASE_NAME, BEST_NAME = EXPERIMENTS[0].name, EXPERIMENTS[-1].name


# ---------------------------------------------------------------- eksperimenti
def deaths_of(policy, maps=ALL_MAPS, seeds=DEATH_SEEDS):
    return {m: [(r["death"], r["cell"], r["score"]) for r in evaluate(policy, m, seeds)] for m in maps}


def run_experiment(cfg, snapshots=(), with_deaths=False):
    snaps = {}

    def on_episode(learner, result):
        if result["episode"] + 1 in snapshots:
            snaps[result["episode"] + 1] = {s: list(v) for s, v in learner.q.items()}

    started = time.time()
    learner, history = train(cfg, on_episode)
    seconds = time.time() - started
    if snapshots:
        snaps["final"] = learner.q
    return {
        "cfg": cfg,
        "scores": [h["score"] for h in history],
        "train_deaths": Counter(h["death"] for h in history[-500:]),
        "checkpoints": learner.checkpoints,
        "states": len(learner.q),
        "seconds": seconds,
        "dev": {m: [r["score"] for r in evaluate(learner.act, m, DEV_SEEDS)] for m in ALL_MAPS},
        "eval": {m: [r["score"] for r in evaluate(learner.act, m)] for m in ALL_MAPS},
        "deaths": deaths_of(learner.act) if with_deaths else None,
        "snaps": snaps,
    }


def random_results():
    """Nejaušais aģents tieši kā test_random/agent.py (viens rng visām spēlēm pēc kārtas)."""
    rng = random.Random(42)

    def policy(view):
        return rng.choice((0, 1, 2))
    ev = {m: [r["score"] for r in evaluate(policy, m)] for m in ALL_MAPS}
    rng = random.Random(42)
    return ev, deaths_of(policy)


# ---------------------------------------------------------------- grafiki
def style(ax):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def moving_average(xs, window=100):
    xs = np.asarray(xs, dtype=float)
    if len(xs) < window:
        window = max(1, len(xs))
    c = np.cumsum(np.insert(xs, 0, 0.0))
    out = np.empty(len(xs))
    for i in range(len(xs)):
        lo = max(0, i - window + 1)
        out[i] = (c[i + 1] - c[lo]) / (i + 1 - lo)
    return out


def fig_learning_curves(results, path):
    n = len(results)
    cols = 3
    rows = (n + cols - 1) // cols
    fig, axes = plt.subplots(rows, cols, figsize=(12, 3.1 * rows), sharey=True)
    ymax = max(max(r["scores"]) for r in results)
    for ax, res in zip(axes.flat, results):
        style(ax)
        x = np.arange(1, len(res["scores"]) + 1)
        ax.scatter(x, res["scores"], s=2, color="#c4c4c4", linewidths=0, rasterized=True)
        ax.plot(x, moving_average(res["scores"]), color=SERIES[0], linewidth=2)
        ax.set_title(res["cfg"].name, loc="left", fontsize=10, color=INK)
        ax.set_xlim(0, len(x))
        ax.set_ylim(0, ymax * 1.05)
    for ax in list(axes.flat)[n:]:
        ax.axis("off")
    for ax in axes[:, 0]:
        ax.set_ylabel("āboli spēlē", color=INK2, fontsize=9)
    for ax in axes[-1, :]:
        ax.set_xlabel("treniņa spēle", color=INK2, fontsize=9)
    fig.text(0.01, 0.005, "Pelēks punkts: viena treniņa spēle (ar izpēti ε). Zila līnija: slīdošais vidējais "
             "100 spēlēs.", color=INK2, fontsize=9)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(path, dpi=110, facecolor=SURFACE)
    plt.close(fig)


def fig_comparison(agents, path):
    """agents: [(nosaukums, {karte: [rezultāti]})], grupas = kartes."""
    fig, ax = plt.subplots(figsize=(10, 4.2))
    style(ax)
    width = 0.8 / len(agents)
    xs = np.arange(len(ALL_MAPS))
    for i, (name, ev) in enumerate(agents):
        vals = [mean(ev[m]) for m in ALL_MAPS]
        bars = ax.bar(xs + (i - (len(agents) - 1) / 2) * width, vals, width * 0.92, color=SERIES[i],
                      label=name, edgecolor=SURFACE, linewidth=2)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 0.6, f"{v:.1f}", ha="center", va="bottom",
                    fontsize=8, color=INK)
    ax.set_xticks(xs, [MAP_LABELS[m] + (" (netrenēta)" if m == OWN_MAP else "") for m in ALL_MAPS])
    ax.set_ylabel("vidēji āboli (turnīra sēklas 42–61)", color=INK2, fontsize=9)
    ax.legend(frameon=False, fontsize=9, loc="upper right", ncols=len(agents))
    ax.set_ylim(0, max(mean(ev[m]) for _, ev in agents for m in ALL_MAPS) * 1.2 + 1)
    fig.tight_layout()
    fig.savefig(path, dpi=110, facecolor=SURFACE)
    plt.close(fig)


def fig_deaths(agents, path):
    """Simtprocentu joslas: nāves iemesli katrai kartei, viena rinda katram aģentam."""
    fig, axes = plt.subplots(1, len(agents), figsize=(12, 3.4), sharey=True)
    for ax, (name, deaths) in zip(axes, agents):
        style(ax)
        ax.yaxis.grid(False)
        ax.xaxis.grid(True, color=GRID, linewidth=0.8)
        ys = np.arange(len(ALL_MAPS))[::-1]
        left = np.zeros(len(ALL_MAPS))
        for k, reason in enumerate(DEATH_ORDER):
            share = np.array([100 * sum(d[0] == reason for d in deaths[m]) / len(deaths[m]) for m in ALL_MAPS])
            ax.barh(ys, share, left=left, color=SERIES[k], edgecolor=SURFACE, linewidth=2, height=0.62,
                    label=reason)
            for y, l, s in zip(ys, left, share):
                if s >= 12:
                    ax.text(l + s / 2, y, f"{s:.0f}%", ha="center", va="center", fontsize=8, color=INK)
            left += share
        ax.set_title(name, loc="left", fontsize=10, color=INK)
        ax.set_xlim(0, 100)
        ax.set_yticks(ys, [MAP_LABELS[m] for m in ALL_MAPS])
        ax.tick_params(axis="y", length=0)
        ax.set_xlabel("% spēļu", color=INK2, fontsize=9)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, ncols=4, loc="upper center", fontsize=9)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(path, dpi=110, facecolor=SURFACE)
    plt.close(fig)


def fig_heatmaps(agents, path):
    """Kur čūskas galva bija nāves brīdī. Rindas: aģenti, kolonnas: kartes."""
    from matplotlib.colors import LinearSegmentedColormap, ListedColormap
    cmap = LinearSegmentedColormap.from_list("seq", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced",
                                                     "#1b64be", "#0e3d7e"])
    fig, axes = plt.subplots(len(agents), len(ALL_MAPS), figsize=(13, 3.3 * len(agents)))
    for row, (name, deaths) in enumerate(agents):
        for col, m in enumerate(ALL_MAPS):
            ax = axes[row, col]
            env = SnakeEnv(m)
            grid = np.zeros((env.height, env.width))
            for reason, cell, _ in deaths[m]:
                if cell is not None:
                    grid[cell] += 1
            wall_mask = np.zeros_like(grid)
            for cell in env.walls:
                wall_mask[cell] = 1
            im = ax.imshow(np.ma.masked_where(wall_mask == 1, grid), cmap=cmap, vmin=0,
                           vmax=max(1, grid.max()))
            ax.imshow(np.ma.masked_where(wall_mask == 0, wall_mask), cmap=ListedColormap([WALL]))
            ax.set_xticks([])
            ax.set_yticks([])
            for s in ax.spines.values():
                s.set_visible(False)
            if row == 0:
                ax.set_title(MAP_LABELS[m], fontsize=10, color=INK)
            if col == 0:
                ax.set_ylabel(name, fontsize=10, color=INK)
            cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
            cb.ax.tick_params(labelsize=7, colors=INK2)
            cb.outline.set_visible(False)
    fig.text(0.01, 0.005, "Krāsa: cik spēlēs (no 100) čūskas galva nāves brīdī bija šajā šūnā. Tumši pelēks: siena.",
             color=INK2, fontsize=9)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(path, dpi=100, facecolor=SURFACE)
    plt.close(fig)


# ---------------------------------------------------------------- GIF
def _font(size):
    for name in ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render_frame(env, caption, cell=18):
    top = 26
    img = Image.new("RGB", (env.width * cell, env.height * cell + top), SURFACE)
    d = ImageDraw.Draw(img)
    d.text((6, 5), caption, fill=INK, font=_font(14))
    for (r, c) in env.walls:
        d.rectangle([c * cell, top + r * cell, (c + 1) * cell - 1, top + (r + 1) * cell - 1], fill=WALL)
    if env.food:
        r, c = env.food
        d.ellipse([c * cell + 3, top + r * cell + 3, (c + 1) * cell - 4, top + (r + 1) * cell - 4], fill=FOOD)
    for i, (r, c) in enumerate(env.snake):
        d.rounded_rectangle([c * cell + 1, top + r * cell + 1, (c + 1) * cell - 2, top + (r + 1) * cell - 2],
                            radius=4, fill=HEAD if i == 0 else BODY)
    return img


def make_gif(q, label, path, max_frames=260):
    learner = QLearner(BEST.features)
    learner.q = q
    env = SnakeEnv(GIF_MAP, GIF_SEED)
    frames = []

    def snap(env, view):
        frames.append(render_frame(env, f"{label} · āboli: {env.score}"))
    frames.append(render_frame(env, f"{label} · āboli: 0"))
    result = play_episode(env, learner.act, on_step=snap, reset=False)
    if len(frames) > max_frames:   # garām spēlēm rāda katru k-to kadru, bet vienmēr arī beigas
        k = len(frames) / max_frames
        frames = [frames[int(i * k)] for i in range(max_frames)] + [frames[-1]]
    frames += [frames[-1]] * 15     # beigās pauze
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=70, loop=0, optimize=True)
    return result


# ---------------------------------------------------------------- HTML
CSS = """
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:#191919;background:#fafafa;margin:0}
main{max-width:1040px;margin:0 auto;padding:32px 24px 64px;background:#fff}
h1{font-size:28px;margin:0 0 4px}h2{font-size:20px;margin:40px 0 8px;border-top:1px solid #e6e6e6;padding-top:24px}
p,li{line-height:1.55;font-size:15px}.muted{color:#666}
figure{margin:16px 0 8px}figure img{max-width:100%;border:1px solid #eee}
figcaption{font-size:14px;color:#333;margin-top:6px}figcaption b{color:#191919}
table{border-collapse:collapse;font-size:13.5px;margin:12px 0;width:100%}
th,td{border-bottom:1px solid #e6e6e6;padding:6px 8px;text-align:right}th{background:#f4f4f4}
td:first-child,th:first-child,td.l{text-align:left}tr.best td{background:#eef5fe;font-weight:600}
.gifs{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.gifs img{width:100%}
.gifs div{font-size:13px;color:#444;text-align:center}
code{background:#f4f4f4;padding:1px 4px;border-radius:3px}
"""


def table_html(header, rows, best_row=None):
    out = ["<table><tr>" + "".join(f"<th>{html.escape(h)}</th>" for h in header) + "</tr>"]
    for i, row in enumerate(rows):
        cls = ' class="best"' if i == best_row else ""
        out.append(f"<tr{cls}>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>")
    return "".join(out) + "</table>"


def build_html(results, rnd_eval, rnd_deaths, untrained_eval, gif_info):
    by = {r["cfg"].name: r for r in results}
    base, best = by[BASE_NAME], by[BEST_NAME]
    m3 = lambda ev: mean(mean(ev[m]) for m in BASE_MAPS)  # noqa: E731
    f = lambda x: f"{x:.1f}".replace(".", ",")  # noqa: E731

    exp_rows = []
    for r in results:
        c = r["cfg"]
        exp_rows.append([html.escape(c.name), f'<span class="l">{html.escape(c.note)}</span>', c.features,
                         len(c.maps), c.episodes, r["states"]]
                        + [f(mean(r["dev"][m])) for m in ALL_MAPS] + [f(m3(r["dev"]))])
    exp_table = table_html(["Eksperiments", "Kas mainīts", "Pazīmes", "Kartes", "Spēles", "Stāvokļi",
                            "karte_1", "karte_2", "karte_3", "sava", "Vid. 3 kartēs"],
                           exp_rows, best_row=len(results) - 1)

    cmp_rows = [["Nejaušais"] + [f(mean(rnd_eval[m])) for m in ALL_MAPS] + [f(m3(rnd_eval))],
                ["Neapmācīta Q tabula (E11 pazīmes, 0 spēļu)"] + [f(mean(untrained_eval[m])) for m in ALL_MAPS]
                + [f(m3(untrained_eval))],
                ["Bāze (E1)"] + [f(mean(base["eval"][m])) for m in ALL_MAPS] + [f(m3(base["eval"]))],
                ["Labākais (E11)"] + [f(mean(best["eval"][m])) for m in ALL_MAPS] + [f(m3(best["eval"]))]]
    cmp_table = table_html(["Aģents", "karte_1", "karte_2", "karte_3", "sava (netrenēta)", "Vid. 3 kartēs"],
                           cmp_rows, best_row=3)

    def share(deaths, m, reason):
        return 100 * sum(d[0] == reason for d in deaths[m]) / len(deaths[m])

    base_loop = mean(share(base["deaths"], m, "riņķošana") for m in ("karte_2", "karte_3"))
    best_body = mean(share(best["deaths"], m, "ķermenis") for m in BASE_MAPS)
    drop2 = 100 * (1 - mean(base["eval"]["karte_2"]) / max(0.01, mean(base["eval"]["karte_1"])))
    drop3 = 100 * (1 - mean(base["eval"]["karte_3"]) / max(0.01, mean(base["eval"]["karte_1"])))
    by_e = {r["cfg"].name.split()[0]: r for r in results}
    e = lambda key: f(m3(by_e[key]["dev"]))  # noqa: E731
    own_loop = share(best["deaths"], OWN_MAP, "riņķošana")
    best_ck = max(best["checkpoints"], key=lambda x: x[1])[0] if best["checkpoints"] else BEST.episodes
    g = [res for _, _, res in gif_info]

    gifs = "".join(f'<div><img src="{html.escape(fn)}" alt="{html.escape(lbl)}"><br>{html.escape(lbl)}: '
                   f'{res["score"]} āboli, {res["steps"]} soļi, beigas: {html.escape(res["death"] or "-")}</div>'
                   for fn, lbl, res in gif_info)
    ck = ", ".join(f"{e}: {f(s)}" for e, s in best["checkpoints"])

    return f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Čūska, kas mācās: atskaite</title><style>{CSS}</style></head><body><main>
<h1>Čūska, kas mācās: Q-learning atskaite</h1>
<p class="muted">Pēteris Puniņš · ģenerēts ar <code>report.py</code> · {time.strftime("%Y-%m-%d %H:%M")}</p>

<h2>Kopsavilkums</h2>
<p>Čūskai nav ierakstīta stratēģija: tā sāk ar tukšu Q tabulu un spēlē nejauši, un visu iemācās tikai no
atalgojuma (+10 ābols, −10 nāve, −0,01 solis). Neapmācīta tabula apēd {f(m3(untrained_eval))} ābolu, nejaušais
aģents {f(m3(rnd_eval))}, bāzes Q tabula {f(m3(base["eval"]))}, labākais aģents
<b>{f(m3(best["eval"]))}</b> ābolu vidēji trijās turnīra kartēs (<a href="#f3">3. attēls</a>). Kartē, kurā tas
nekad netrenējās, labākais apēd {f(mean(best["eval"][OWN_MAP]))} ābolu. Kā čūska no nejaušas kļūst mērķtiecīga,
redzams <a href="#f2">2. attēlā</a>.</p>

<h2>Kā čūska mācās</h2>
<ol>
<li><b>Stāvoklis</b> ir īsa skaitļu virkne no laukuma (pazīmes, <code>agent.py</code>). Labākajā aģentā:
attālums līdz šķērslim taisni/pa labi/pa kreisi (1, 2, 3+), 3 strupceļa biti (vai pēc gājiena čūska nonāk kabatā,
kurā ir mazāk šūnu nekā tās garums), ābola puse pret čūskas skatu un 2 biti, vai ceļš ābola virzienā ir
aizšķērsots. Pazīmes tikai apraksta situāciju: tās nesaka, kur iet.</li>
<li><b>Izvēle:</b> ar varbūtību ε nejauši, citādi gājiens ar lielāko Q(s, a).</li>
<li><b>Atjaunošana</b> pēc katra soļa: Q(s,a) ← Q(s,a) + α·(r + γ·max Q(s′,a′) − Q(s,a)).</li>
<li>Turnīrā (<code>agent.py</code>) ε = 0 un tabula vairs nemainās. Treniņa spēlēm lieto sēklas no 1000,
kontrolpunktu pārbaudei 500–509, eksperimentu salīdzināšanai 2000–2019, turnīra sēklas 42–61 tikai galīgajai
vērtēšanai (3. attēls).</li>
</ol>

<h2>Eksperimenti</h2>
<p>Katrs eksperiments maina vienu lietu pret iepriekšējo. Rezultāts ir vidēji apēstie āboli 20 izstrādes spēlēs
katrā kartē (sēklas 2000–2019, ε = 0): tās nav ne treniņa, ne turnīra spēles, tāpēc labākā iestatījuma izvēle
neizmanto turnīru. Kolonna “sava” ir pārnese uz karti, kurā netrenēja neviens aģents. Kā katrs eksperiments mācījās,
redzams <a href="#f1">1. attēlā</a>.</p>
{exp_table}

<h2>1. Mācīšanās līknes</h2>
<figure id="f1"><img src="learning_curves.png" alt="Mācīšanās līknes katram eksperimentam">
<figcaption><b>1. attēls. Āboli katrā treniņa spēlē un slīdošais vidējais.</b> Sākumā čūska spēlē nejauši
(ε ≈ 1), un līkne sāk celties tikai, kad ε samazinās. E1 ar nemainīgu ε = 0,1 mācās ātri, bet apstājas zemu;
pazīmes ar vairāk informācijas (E4–E11) mācās lēnāk, jo stāvokļu ir vairāk, bet sasniedz vairāk.</figcaption></figure>
<p>E11 kontrolpunkti (spēle: vidēji āboli uz validācijas sēklām 500–509, ε = 0): {ck}. Čūska turpina uzlaboties
vēl ilgi pēc tam, kad ε jau ir minimāls. Saglabā labākā kontrolpunkta tabulu (šoreiz pēc {best_ck} spēlēm), nevis
pēdējo, jo starp kontrolpunktiem rezultāts var arī kristies.</p>

<h2>2. Pirms un pēc</h2>
<div class="gifs" id="f2">{gifs}</div>
<p><b>2. attēls. Viena un tā pati spēle kartē {GIF_MAP} (sēkla {GIF_SEED}) ar E11 tabulu pēc 10, 100, 1000 spēlēm
un treniņa beigās (ε = 0).</b> Pēc 10 un 100 spēlēm tabula vēl ir gandrīz tukša un čūska ietriecas sienā, pēc
1000 spēlēm tā apēd {g[2]["score"]} ābolus, bet treniņa beigās {g[3]["score"]} un apiet sienas.</p>

<h2>3. Salīdzinājums</h2>
<figure id="f3"><img src="comparison.png" alt="Nejaušais, bāzes un labākais aģents visās kartēs">
<figcaption><b>3. attēls. Nejaušais, bāzes un labākais aģents visās kartēs (turnīra sēklas).</b> Bāzes aģents
kartē karte_1 ir labs, bet kartēs ar sienām krītas par {drop2:.0f}% (karte_2) un {drop3:.0f}% (karte_3).
Labākais aģents sienu kartēs zaudē daudz mazāk un spēj arī netrenētajā kartē.</figcaption></figure>
{cmp_table}

<h2>4. Nāves iemesli</h2>
<figure id="f4"><img src="deaths.png" alt="Nāves iemesli katrai kartei">
<figcaption><b>4. attēls. Kāpēc spēle beidzās (100 spēles katrā kartē, sēklas 3000–3099).</b> Bāzes aģents
kartēs ar sienām vidēji {base_loop:.0f}% spēļu nomirst no riņķošanas (bada): ābols ir aiz sienas, un tas
iestrēgst cilpā. Labākais aģents trijās kartēs {best_body:.0f}% gadījumu ietriecas pats sevī, tātad tas nomirst,
kad jau ir garš.</figcaption></figure>

<h2>5. Siltumkarte</h2>
<figure id="f5"><img src="heatmap.png" alt="Siltumkarte: kur čūska iet bojā">
<figcaption><b>5. attēls. Kur čūskas galva bija nāves brīdī.</b> Bāzes aģentam nāves sakrājas pie iekšējām sienām un
stūros, kur tas riņķo vai ietriecas. Labākajam nāves vietas ir izkliedētas pa visu laukumu, jo tas parasti nomirst
no sava ķermeņa.</figcaption></figure>

<h2>Secinājumi</h2>
<ul>
<li><b>Kāpēc bāze krītas sienu kartēs</b> (<a href="#f3">3.</a>, <a href="#f4">4.</a> un <a href="#f5">5.</a>
attēls): <code>basic_features</code> redz tikai
1 šūnu uz priekšu un ābola pusi. Stāvoklis “ābols pa labi” izskatās vienādi, vai starp čūsku un ābolu ir siena vai ne,
tāpēc tabula abos gadījumos iesaka vienu un to pašu: iet uz ābolu. Aiz sienas tas noved cilpā un bada nāvē.
Turklāt pazīmēs ir absolūtais virziens, tāpēc kartē karte_1 iemācītais bieži neder citā vietā.</li>
<li><b>Kas palīdzēja</b> (vidēji 3 kartēs, izstrādes sēklas): relatīvās pazīmes (E3 {e("E3")} pret
E2 {e("E2")}) pārnes zināšanas starp virzieniem un uz sienu kartēm; attālums un strupceļi
(E4 {e("E4")}) samazina pašiesprostošanos; treniņš visās kartēs (E5 {e("E5")}) dod pieredzi ar sienām.
“Aizšķērsots ābols” ar 3000 spēlēm (E6 {e("E6")}) vēl nepalīdz, jo stāvokļu ir ~2× vairāk un tie nav iemācīti.
Ar ilgāku treniņu un α samazināšanu tā dod lielāko lēcienu: tas pats treniņš bez šīs pazīmes (E8 {e("E8")}) pret
ar to (E11 {e("E11")}). Strupceļa biti ir tikpat svarīgi: tas pats treniņš bez tiem (E10 {e("E10")})
dod apmēram uz pusi mazāk.</li>
<li><b>Kas nepalīdzēja</b>: ε samazināšana ar bāzes pazīmēm (E1 {e("E1")} → E2 {e("E2")}): stāvokļu
ir tikai ~250, un ar ε = 0,1 izpētes jau pietiek. Papildu atalgojums par tuvošanos ābolam (E7 {e("E7")}) nedeva uzlabojumu; tas
mudina iet uz ābolu arī tad, kad tas ir aiz sienas un jāiet apkārt. γ = 0,95 (E9 {e("E9")}) bija sliktāk nekā
γ = 0,9.</li>
<li><b>Pārnese</b>: netrenētajā kartē (cits izmērs 20×14 un garas horizontālas sienas) labākais aģents apēd
{f(mean(best["eval"][OWN_MAP]))} ābolu (bāze {f(mean(base["eval"][OWN_MAP]))}), jo pazīmes ir relatīvas pret čūsku
un nav atkarīgas no kartes izmēra. Tomēr tas ir mazāk nekā trenētajās kartēs, un {own_loop:.0f}% spēļu beidzas ar
riņķošanu (4. attēls): ap garajām sienām un šauro eju pazīmes atkārtojas, un čūska iestrēgst cilpā, ko treniņa
kartēs reti satika.</li>
<li><b>Atšķirība no BFS</b>: BFS katru reizi izrēķina ceļu līdz ābolam, tam nav jāmācās un tas nekļūdās, ja ceļš
eksistē. Q-learning čūska ceļu nerēķina: tā atceras, kurš gājiens kādā situācijā agrāk deva vairāk atalgojuma, un
tāpēc var kļūdīties neredzētās situācijās.</li>
</ul>
</main></body></html>"""


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    REPORT.mkdir(exist_ok=True)
    started = time.time()
    print(f"Eksperimenti: {len(EXPERIMENTS)} (paralēli)...")
    with ProcessPoolExecutor() as pool:
        futures = [pool.submit(run_experiment, cfg,
                               SNAPSHOTS if cfg.name == BEST_NAME else (),
                               cfg.name in (BASE_NAME, BEST_NAME))
                   for cfg in EXPERIMENTS]
        rnd_eval, rnd_deaths = random_results()
        untrained = QLearner(BEST.features)
        untrained_eval = {m: [r["score"] for r in evaluate(untrained.act, m)] for m in ALL_MAPS}
        results = [fu.result() for fu in futures]
    for r in results:
        print(f"  {r['cfg'].name:<26} {r['seconds']:5.0f} s  izstrādes sēklas: "
              + "  ".join(f"{MAP_LABELS[m]}={mean(r['dev'][m]):5.1f}" for m in ALL_MAPS))

    by = {r["cfg"].name: r for r in results}
    base, best = by[BASE_NAME], by[BEST_NAME]
    print("Attēli...")
    fig_learning_curves(results, REPORT / "learning_curves.png")
    fig_comparison([("Nejaušais", rnd_eval), ("Bāze (E1)", base["eval"]), ("Labākais (E11)", best["eval"])],
                   REPORT / "comparison.png")
    death_agents = [("Nejaušais", rnd_deaths), ("Bāze (E1)", base["deaths"]), ("Labākais (E11)", best["deaths"])]
    fig_deaths(death_agents, REPORT / "deaths.png")
    fig_heatmaps(death_agents[1:], REPORT / "heatmap.png")
    gif_info = []
    for key in SNAPSHOTS + ("final",):
        label = f"pēc {key} spēlēm" if key != "final" else f"pēc {BEST.episodes} spēlēm"
        fn = f"snake_{key}.gif"
        gif_info.append((fn, label, make_gif(best["snaps"][key], label, REPORT / fn)))

    (REPORT / "report.html").write_text(build_html(results, rnd_eval, rnd_deaths, untrained_eval, gif_info),
                                        encoding="utf-8")
    summary = {
        "random": {m: mean(v) for m, v in rnd_eval.items()},
        "untrained": {m: mean(v) for m, v in untrained_eval.items()},
        "experiments": [{**{k: v for k, v in asdict(r["cfg"]).items()}, "states": r["states"],
                         "seconds": round(r["seconds"], 1),
                         "eval_tournament": {m: mean(v) for m, v in r["eval"].items()},
                         "eval_dev": {m: mean(v) for m, v in r["dev"].items()},
                         "deaths": ({m: dict(Counter(d[0] for d in r["deaths"][m])) for m in ALL_MAPS}
                                    if r["deaths"] else None)}
                        for r in results],
    }
    (REPORT / "results.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Gatavs: {REPORT / 'report.html'} ({time.time() - started:.0f} s)")


if __name__ == "__main__":
    main()
