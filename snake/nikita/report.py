"""report/report.html no report/results.json (to izveido train.py).

    python snake/nikita/report.py
Vajag numpy, matplotlib un Pillow.
"""
import html
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from nikita_qlearn import OWN_MAP, QTable, greedy_policy, make_env, play_game  # noqa: E402

OUT = HERE / "report"
CELL = 18
COLORS = {"wall": (60, 64, 72), "floor": (236, 239, 241), "snake": (46, 157, 87), "head": (20, 100, 50),
          "food": (214, 69, 69)}


def _save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, dpi=100)
    plt.close(fig)
    return name


def moving(xs, k=100):
    xs = np.asarray(xs, float)
    if len(xs) < k:
        k = max(1, len(xs) // 5)
    return np.convolve(xs, np.ones(k) / k, mode="valid")


def fig_learning(exps):
    fig, axes = plt.subplots(len(exps), 1, figsize=(11, 2.3 * len(exps)), sharex=False)
    for ax, (eid, e) in zip(np.atleast_1d(axes), exps.items()):
        h = e["history"]
        ax.plot(h, ".", ms=1, alpha=0.25, color="#9aa0a6")
        sm = moving(h)
        ax.plot(np.arange(len(sm)) + len(h) - len(sm), sm, color="#3c6fd1", lw=2, label="slīdošais vidējais (100)")
        ax.set_title(f"{eid}: {e['name']}", fontsize=10)
        ax.set_ylabel("āboli")
        ax.legend(fontsize=8, loc="upper left")
    np.atleast_1d(axes)[-1].set_xlabel("spēle")
    return _save(fig, "learning_curves.png")


def render(view):
    img = Image.new("RGB", (view.width * CELL, view.height * CELL), COLORS["floor"])
    d = ImageDraw.Draw(img)
    box = lambda cell: (cell[1] * CELL, cell[0] * CELL, cell[1] * CELL + CELL - 1, cell[0] * CELL + CELL - 1)
    for w in view.walls:
        d.rectangle(box(w), fill=COLORS["wall"])
    if view.food:
        d.ellipse(box(view.food), fill=COLORS["food"])
    for i, part in enumerate(view.snake):
        d.rectangle(box(part), fill=COLORS["head"] if i == 0 else COLORS["snake"])
    return img


def before_after(snapshots, map_name="karte_2", seed=42):
    names, results = [], []
    for games in sorted(snapshots, key=int):
        table = QTable.from_json(snapshots[games])
        g = play_game(greedy_policy(table), map_name, seed, record=True, max_steps=600)
        frames = [render(v) for v in g["frames"][::2]] or [render(make_env(map_name, seed).view())]
        name = f"after_{games}.gif"
        frames[0].save(OUT / name, save_all=True, append_images=frames[1:], duration=60, loop=0)
        names.append((games, name, g["apples"], g["reason"]))
        results.append(g)
    fig, axes = plt.subplots(1, len(names), figsize=(4 * len(names), 4.4))
    for ax, (games, name, apples, reason), g in zip(axes, names, results):
        ax.imshow(render(g["frames"][-2 if len(g["frames"]) > 1 else -1]))
        ax.set_title(f"pēc {games} spēlēm: {apples} āboli ({reason})", fontsize=10)
        ax.axis("off")
    fig.suptitle(f"Pirms un pēc: pēdējais kadrs, {map_name}, seed {seed} (animācijas — GIF zemāk)")
    return _save(fig, "before_after.png"), names


def fig_compare(final):
    maps = list(next(iter(final.values())))
    fig, ax = plt.subplots(figsize=(11, 4.5))
    x = np.arange(len(maps))
    for i, (agent, res) in enumerate(final.items()):
        vals = [res[m]["mean"] for m in maps]
        ax.bar(x + (i - 1) * 0.27, vals, 0.27, label=agent)
        for xi, v in zip(x, vals):
            ax.text(xi + (i - 1) * 0.27, v + 0.5, f"{v:.1f}", ha="center", fontsize=7)
    ax.set_xticks(x, maps)
    ax.set_ylabel("vidēji āboli (seed 42–61)")
    ax.set_title("Nejaušais, bāzes un labākais aģents visās kartēs")
    ax.legend()
    return _save(fig, "compare.png")


def fig_reasons(final):
    agents = list(final)
    maps = list(final[agents[0]])
    kinds = ["siena", "ķermenis", "bads", "limits", "uzvara"]
    colors = ["#6b7280", "#2e9d57", "#f5b942", "#3c6fd1", "#8e7cf0"]
    fig, axes = plt.subplots(1, len(agents), figsize=(5 * len(agents), 4.2), sharey=True)
    for ax, agent in zip(axes, agents):
        bottom = np.zeros(len(maps))
        for kind, col in zip(kinds, colors):
            vals = np.array([final[agent][m]["reasons"].get(kind, 0) for m in maps])
            if vals.any():
                ax.bar(maps, vals, bottom=bottom, color=col, label=kind)
            bottom += vals
        ax.set_title(agent)
        ax.tick_params(axis="x", rotation=45, labelsize=8)
    axes[0].set_ylabel("spēles (no 20)")
    axes[-1].legend(fontsize=8)
    fig.suptitle("Nāves iemesli katrā kartē")
    return _save(fig, "death_reasons.png")


def fig_heatmap(final, agent):
    maps = ["karte_1", "karte_2", "karte_3", "mana karte"]
    fig, axes = plt.subplots(1, 4, figsize=(16, 4.4))
    for ax, m in zip(axes, maps):
        env = make_env(OWN_MAP if m == "mana karte" else m, 0)
        grid = np.zeros((env.height, env.width))
        for r, c in final[agent][m]["cells"]:
            if 0 <= r < env.height and 0 <= c < env.width:
                grid[r, c] += 1
        walls = np.zeros_like(grid)
        for r, c in env.walls:
            walls[r, c] = 1
        ax.imshow(walls, cmap="Greys", vmin=0, vmax=1.5)
        shown = np.ma.masked_where(grid == 0, grid)
        im = ax.imshow(shown, cmap="hot_r", vmin=0, vmax=max(1, grid.max()))
        ax.set_title(f"{m}: {int(grid.sum())} nāves", fontsize=10)
        ax.axis("off")
        fig.colorbar(im, ax=ax, shrink=0.7)
    fig.suptitle(f"Kur {agent} iet bojā (šūna, kurā ietriecās galva; badā — kur nomira)")
    return _save(fig, "heatmap.png")


def main():
    data = json.loads((OUT / "results.json").read_text(encoding="utf-8"))
    exps, final, best = data["experiments"], data["final"], data["best"]
    best_label = f"Labākais {best}"
    rand, base, top = final["Nejaušais"], final["Bāze E1"], final[best_label]
    m3 = ["karte_1", "karte_2", "karte_3"]
    avg = lambda res: sum(res[m]["mean"] for m in m3) / 3

    figs = [("Mācīšanās līknes", fig_learning(exps),
             f"Bāzes aģents E1 ar nemainīgu ε=0,1 mācās ātri, bet apstājas ap {np.mean(exps['E1']['history'][-500:]):.0f} "
             f"āboliem treniņā; ar savām pazīmēm un ilgāku treniņu (E5) slīdošais vidējais aug līdz "
             f"{np.mean(exps[best]['history'][-1000:]):.0f}. Treniņā ir arī nejauši gājieni (ε), tāpēc tur skaitļi "
             f"ir mazāki nekā spēlē bez nejaušības.")]
    name, gifs = before_after(exps[best]["snapshots"])
    figs.append(("Pirms un pēc", name, "Pēc 10 spēlēm čūska vēl gandrīz neko nezina, pēc 100 — iet uz ābolu, "
                 "pēc 1000 — jau apiet sienas un savu ķermeni. " + " ".join(
                     f"<a href='{n}'>GIF pēc {g} spēlēm</a>." for g, n, _, _ in gifs)))
    figs.append(("Salīdzinājums", fig_compare(final),
                 f"Vidēji 3 turnīra kartēs: nejaušais {avg(rand):.1f}, bāze {avg(base):.1f}, labākais {avg(top):.1f} "
                 f"āboli. Manā kartē, kurā aģents nav trenēts, labākais apēd {top['mana karte']['mean']:.1f} "
                 f"(bāze {base['mana karte']['mean']:.1f}) — pazīmes ir relatīvas, tāpēc zināšanas pārnesas."))
    figs.append(("Nāves iemesli", fig_reasons(final),
                 "Bāzes aģents bieži ietriecas sienā, jo basic_features redz tikai 1 šūnu uz priekšu. Labākais "
                 "aģents lielākoties nomirst savā ķermenī, kad čūska jau ir gara — to ar 11–12 pazīmēm "
                 "pilnībā novērst nevar."))
    figs.append(("Siltumkarte", fig_heatmap(final, best_label),
                 "Nāves vietas ir izkliedētas pa visu laukumu (ķermenis), kartēs ar sienām tās koncentrējas pie "
                 "iekšējām sienām un šauriem koridoriem."))

    rows = "".join(
        f"<tr{' class=best' if k == best else ''}><td>{k}</td><td>{html.escape(e['name'])}</td>"
        f"<td>{e['states']}</td>" + "".join(f"<td>{e['dev'][m]:.1f}</td>" for m in m3 + ["mana karte"]) +
        f"<td><b>{e['dev_mean3']:.1f}</b></td></tr>" for k, e in exps.items())
    toc = "".join(f"<li><a href='#fig{i}'>{i}. att. {html.escape(t)}</a></li>" for i, (t, _, _) in enumerate(figs, 1))
    body = "".join(f"<section id='fig{i}'><h2>{i}. att. {html.escape(t)}</h2><img src='{n}' alt='{html.escape(t)}'>"
                   f"<p>{c}</p></section>" for i, (t, n, c) in enumerate(figs, 1))
    page = f"""<!DOCTYPE html><html lang="lv"><head><meta charset="utf-8"><title>Čūska, kas mācās — Nikita</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1050px;margin:2em auto;padding:0 1em;line-height:1.5}}
img{{max-width:100%;border:1px solid #eee}}table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:3px 8px}}
tr.best{{background:#e6f4ea}}</style></head><body>
<h1>Čūska, kas mācās (Q-learning) — Nikita</h1>
<p>Labākais aģents <b>{best}</b>: turnīra sēklās 42–61 vidēji <b>{avg(top):.1f}</b> āboli 3 kartēs
(nejaušais {avg(rand):.1f}, bāze {avg(base):.1f}), sk. 3. att.</p>
<h2>Saturs</h2><ol>{toc}</ol>
<h2>Eksperimenti (izstrādes sēklas 2000–2019, vidēji āboli)</h2>
<table><tr><th>ID</th><th>Izmaiņa</th><th>Stāvokļi</th><th>karte_1</th><th>karte_2</th><th>karte_3</th>
<th>mana karte</th><th>Vidēji 3</th></tr>{rows}</table>
<p>Mācīšanās līknes visiem eksperimentiem — 1. att.</p>{body}</body></html>"""
    (OUT / "report.html").write_text(page, encoding="utf-8")
    print(f"Atskaite: {OUT / 'report.html'}")


if __name__ == "__main__":
    main()
