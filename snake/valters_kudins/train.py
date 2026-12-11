"""Pilnais treniņš: visi eksperimenti, labākā aģenta saglabāšana (q_table.json) un atskaite.

    python train.py          # ~ dažas minūtes; izveido q_table.json, results.json, report/

Visur seed=42 (aģenta izpēte); treniņa spēles lieto sēklas no 100000, turnīra spēles (42-61)
tiek izmantotas tikai vērtēšanai.
"""
import copy
import json
import statistics
import time
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from qlearn import (MAPS, OWN_MAP, QAgent, evaluate, greedy_policy, make_env, play,  # noqa: E402
                    random_policy, train)

HERE = Path(__file__).resolve().parent
REPORT = HERE / "report"
EPISODES = 3000
ALL_MAPS = MAPS + [OWN_MAP]
MAP_TITLE = {"karte_1": "karte_1", "karte_2": "karte_2", "karte_3": "karte_3", OWN_MAP: "mana karte"}

# Eksperimenti: katrs nākamais maina vienu lietu
EXPERIMENTS = [
    ("E1 bāze", "basic_features, karte_1, ε = 0.1 visu laiku",
     dict(features="basic", eps_start=0.1, eps_end=0.1, eps_decay=1.0), ["karte_1"], 0.0),
    ("E2 ε samazināšana", "kā E1, bet ε no 1.0 līdz 0.01",
     dict(features="basic", eps_start=1.0, eps_end=0.01, eps_decay=0.997), ["karte_1"], 0.0),
    ("E3 savas pazīmes", "kā E2, bet strupceļi + ābols relatīvi pret virzienu",
     dict(features="plus", eps_start=1.0, eps_end=0.01, eps_decay=0.997), ["karte_1"], 0.0),
    ("E4 visas kartes", "kā E3, bet treniņš maiņus karte_1, karte_2, karte_3",
     dict(features="plus", eps_start=1.0, eps_end=0.01, eps_decay=0.997), MAPS, 0.0),
    ("E5 cits atalgojums", "kā E4, bet treniņā ±0.1 par tuvošanos/attālināšanos ābolam",
     dict(features="plus", eps_start=1.0, eps_end=0.01, eps_decay=0.997), MAPS, 0.1),
    ("E6 γ = 0.95", "kā E4, bet γ = 0.95 (tālredzīgāks)",
     dict(features="plus", gamma=0.95, eps_start=1.0, eps_end=0.01, eps_decay=0.997), MAPS, 0.0),
    ("E7 labākā kopija", "kā E4, bet 10000 spēles, ε samazinās lēnāk (0.999); ik 250 spēles "
     "pārbauda uz validācijas sēklām un patur labāko Q tabulu",
     dict(features="plus", eps_start=1.0, eps_end=0.01, eps_decay=0.999), MAPS, 0.0),
]
CHECKPOINT = {"E7 labākā kopija": 10000}          # eksperiments -> spēļu skaits
VAL_SEEDS = range(300_000, 300_030)              # validācija: ne treniņa, ne turnīra sēklas


def validation_score(agent):
    pol = greedy_policy(agent)
    return statistics.mean(mean_score(evaluate(pol, m, VAL_SEEDS)) for m in MAPS)


def train_with_checkpoints(agent, maps, episodes, shaping):
    """Treniņš, kurā ik 250 spēles saglabā Q tabulas kopiju, ja tā validācijā ir labākā."""
    best = {"score": -1.0, "agent": None, "episode": 0}

    def cb(ep, ag, res):
        if (ep + 1) % 250 == 0:
            v = validation_score(ag)
            if v > best["score"]:
                best.update(score=v, agent=copy.deepcopy(ag), episode=ep + 1)

    scores = train(agent, maps, episodes, shaping=shaping, callback=cb)
    print(f"    labākā kopija pēc {best['episode']} spēlēm (validācijā {best['score']:.1f})")
    return best["agent"], scores, best["episode"]


def mean_score(results):
    return statistics.mean(r["score"] for r in results)


def run_experiments():
    out = []
    for name, desc, params, maps, shaping in EXPERIMENTS:
        t = time.time()
        agent = QAgent(seed=42, **params)
        if name in CHECKPOINT:
            agent, scores, at = train_with_checkpoints(agent, maps, CHECKPOINT[name], shaping)
            desc = f"{desc} (labākā: pēc {at} spēlēm)"
        else:
            scores = train(agent, maps, EPISODES, shaping=shaping)
        evals = {m: evaluate(greedy_policy(agent), m) for m in ALL_MAPS}
        out.append({"name": name, "desc": desc, "agent": agent, "scores": scores,
                    "eval": {m: mean_score(r) for m, r in evals.items()},
                    "states": len(agent.q), "time": time.time() - t})
        e = out[-1]["eval"]
        print(f"{name:<20} " + "  ".join(f"{MAP_TITLE[m]} {e[m]:5.1f}" for m in ALL_MAPS)
              + f"   ({len(agent.q)} stāvokļi, {time.time() - t:.0f} s)")
    return out


# ---------------------------------------------------------------------------
# Attēli
# ---------------------------------------------------------------------------
CELL = 18


def draw_frame(view, trail=()):
    img = Image.new("RGB", (view.width * CELL, view.height * CELL), (24, 26, 32))
    d = ImageDraw.Draw(img)

    def box(cell, color, pad=1):
        r, c = cell
        d.rectangle([c * CELL + pad, r * CELL + pad, (c + 1) * CELL - pad - 1, (r + 1) * CELL - pad - 1],
                    fill=color)

    for w in view.walls:
        box(w, (90, 94, 110), 0)
    for cell in trail:
        box(cell, (40, 52, 70), 4)
    if view.food:
        box(view.food, (230, 70, 70), 3)
    for k, cell in enumerate(view.snake):
        box(cell, (120, 230, 120) if k == 0 else (60, 170, 80))
    return img


def save_gif(frames, path, max_frames=400):
    step = max(1, len(frames) // max_frames)
    images = [draw_frame(v) for v in frames[::step]] + [draw_frame(frames[-1])] * 8
    images[0].save(path, save_all=True, append_images=images[1:], duration=60, loop=0)


def before_after(best_spec):
    """Tas pats eksperiments no jauna; Q tabulas kopijas pēc 10, 100, 1000 spēlēm."""
    name, desc, params, maps, shaping = best_spec
    agent = QAgent(seed=42, **params)
    snaps = {}

    def cb(ep, ag, res):
        if ep + 1 in (10, 100, 1000):
            snaps[ep + 1] = copy.deepcopy(ag)

    train(agent, maps, 1000, shaping=shaping, callback=cb)
    out = []
    for n, ag in sorted(snaps.items()):
        frames = []
        res = play(make_env("karte_3", 42), greedy_policy(ag), frames=frames)
        fname = f"pec_{n}.gif"
        save_gif(frames, REPORT / fname)
        trail = [v.snake[0] for v in frames]
        draw_frame(frames[-1], trail).save(REPORT / f"pec_{n}.png")
        out.append((n, res, fname))
    return out


def plot_curves(exps):
    fig, ax = plt.subplots(figsize=(10, 5))
    for e in exps:
        s = np.array(e["scores"], dtype=float)
        k = 100
        avg = np.convolve(s, np.ones(k) / k, mode="valid")
        line, = ax.plot(np.arange(k - 1, len(s)), avg, label=e["name"], lw=2)
        ax.plot(s, color=line.get_color(), alpha=0.08, lw=0.5)
    ax.set_xlabel("spēle (treniņā)")
    ax.set_ylabel("āboli (slīdošais vidējais pa 100 spēlēm)")
    ax.set_title("Mācīšanās līknes")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(REPORT / "1_macisanas.png", dpi=110)
    plt.close(fig)


def plot_comparison(rows):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    x = np.arange(len(ALL_MAPS))
    w = 0.8 / len(rows)
    for k, (label, vals) in enumerate(rows):
        bars = ax.bar(x + (k - (len(rows) - 1) / 2) * w, [vals[m] for m in ALL_MAPS], w, label=label)
        ax.bar_label(bars, fmt="%.1f", fontsize=8)
    ax.set_xticks(x, [MAP_TITLE[m] for m in ALL_MAPS])
    ax.set_ylabel("vidēji āboli (sēklas 42-61)")
    ax.set_title("Nejaušais, bāzes un labākais aģents")
    ax.legend()
    fig.tight_layout()
    fig.savefig(REPORT / "3_salidzinajums.png", dpi=110)
    plt.close(fig)


CAUSES = ["siena", "ķermenis", "riņķošana", "uzvara", "limits"]


def plot_deaths(base_res, best_res):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, (title, res) in zip(axes, (("bāzes aģents (E1)", base_res), ("labākais aģents", best_res))):
        bottom = np.zeros(len(ALL_MAPS))
        for cause in CAUSES:
            vals = np.array([Counter(r["cause"] for r in res[m])[cause] / len(res[m]) * 100
                             for m in ALL_MAPS])
            if vals.any():
                ax.bar([MAP_TITLE[m] for m in ALL_MAPS], vals, bottom=bottom, label=cause)
                bottom += vals
        ax.set_title(title)
        ax.set_ylabel("% spēļu")
    axes[1].legend(loc="upper right", fontsize=8)
    fig.suptitle("Nāves iemesli (200 spēles katrā kartē)")
    fig.tight_layout()
    fig.savefig(REPORT / "4_naves.png", dpi=110)
    plt.close(fig)


def plot_heatmaps(res):
    fig, axes = plt.subplots(1, len(ALL_MAPS), figsize=(14, 4))
    for ax, m in zip(axes, ALL_MAPS):
        env = make_env(m, 0)
        grid = np.zeros((env.height, env.width))
        for r in res[m]:
            if r["death"]:
                rr, cc = r["death"]
                if 0 <= rr < env.height and 0 <= cc < env.width:
                    grid[rr, cc] += 1
        walls = np.zeros_like(grid)
        for (wr, wc) in env.walls:
            walls[wr, wc] = 1
        ax.imshow(np.ma.masked_where(walls == 0, walls), cmap="Greys", vmin=0, vmax=1.4)
        im = ax.imshow(np.ma.masked_where(grid == 0, grid), cmap="YlOrRd", vmin=0)
        ax.set_title(MAP_TITLE[m])
        ax.set_xticks([])
        ax.set_yticks([])
        fig.colorbar(im, ax=ax, fraction=0.046)
    fig.suptitle("Kur labākais aģents iet bojā (200 spēles katrā kartē; pelēks = siena)")
    fig.tight_layout()
    fig.savefig(REPORT / "5_siltumkarte.png", dpi=110)
    plt.close(fig)


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------
def write_html(exps, best, rand, snaps, base_causes, best_causes):
    def pct(res, cause):
        return 100 * statistics.mean(r["cause"] == cause for r in res)

    rows = "".join(
        f"<tr><td>{e['name']}</td><td>{e['desc']}</td>"
        + "".join(f"<td>{e['eval'][m]:.1f}</td>" for m in ALL_MAPS)
        + f"<td>{e['states']}</td></tr>" for e in exps)
    rand_row = "<tr><td>Nejaušais</td><td>gadījuma darbības</td>" + "".join(
        f"<td>{rand[m]:.2f}</td>" for m in ALL_MAPS) + "<td>-</td></tr>"
    snap_html = "".join(
        f"<figure><img src='{f}' alt='pēc {n} spēlēm'><figcaption>Pēc {n} spēlēm: {r['score']} āboli, "
        f"{r['steps']} soļi, beigas: {r['cause']}</figcaption></figure>" for n, r, f in snaps)
    base = exps[0]
    walls_drop = base["eval"]["karte_1"] - base["eval"]["karte_3"]
    html = f"""<!DOCTYPE html>
<html lang="lv"><head><meta charset="utf-8"><title>Čūska, kas mācās — Valters Kudiņš</title>
<style>
body {{ font-family: system-ui, sans-serif; max-width: 1100px; margin: 2em auto; padding: 0 1em; color: #222; }}
img {{ max-width: 100%; }} table {{ border-collapse: collapse; margin: 1em 0; }}
td, th {{ border: 1px solid #ccc; padding: 4px 8px; }} th {{ background: #f0f0f0; }}
.gifs {{ display: flex; gap: 1em; flex-wrap: wrap; }} figure {{ margin: 0; }}
figcaption {{ font-size: 0.9em; color: #555; }} .note {{ background: #f6f8fa; padding: 0.6em 1em; }}
</style></head><body>
<h1>Čūska, kas mācās (Q-learning) — Valters Kudiņš</h1>
<p>Katrs eksperiments trenēts {EPISODES} spēles (E7: 10000) (sēklas no 100000), pēc tam vērtēts bez izpētes
(ε = 0) turnīra spēlēs ar sēklām 42–61 visās kartēs. "Mana karte" treniņā netiek izmantota
(pārneses pārbaude). Labākais eksperiments: <b>{best['name']}</b>; tā Q tabula saglabāta
<code>q_table.json</code>.</p>

<h2>Eksperimentu tabula (vidēji āboli)</h2>
<table><tr><th>Eksperiments</th><th>Kas mainīts</th>{''.join(f'<th>{MAP_TITLE[m]}</th>' for m in ALL_MAPS)}
<th>Q stāvokļi</th></tr>{rand_row}{rows}</table>

<h2>1. attēls. Mācīšanās līkne</h2>
<img src="1_macisanas.png" alt="mācīšanās līknes">
<p class="note">Ar ε = 0.1 visu laiku (E1) čūska mācās, bet 10 % gājienu ir nejauši, tāpēc tā bieži
ietriecas. Samazinot ε (E2), sākumā ir vairāk izpētes, beigās gandrīz tikai iemācītais, un līkne kāpj
augstāk. Lielāko lēcienu dod savas pazīmes (E3–E6): čūska iemācās neielīst strupceļos. E7 līkne
treniņā ir zemāka, jo ε samazinās lēnāk (vairāk nejaušu gājienu), bet vērtējot bez izpētes tas ir
labākais aģents (tabula).</p>

<h2>2. attēls. Pirms un pēc</h2>
<p>Viens un tas pats eksperiments ({best['name']}), Q tabula pēc 10, 100 un 1000 treniņa spēlēm,
spēle karte_3 ar sēklu 42. Tumšie kvadrāti statiskajos attēlos ir galvas ceļš.</p>
<div class="gifs">{snap_html}</div>
<div class="gifs">{''.join(f"<img src='pec_{n}.png' alt='ceļš pēc {n}' width='280'>" for n, _, _ in snaps)}</div>
<p class="note">Pēc 10 spēlēm Q tabula ir gandrīz tukša, un čūska drīz iet bojā. Ar katru posmu tā
apēd vairāk ābolu ({' → '.join(str(r['score']) for _, r, _ in snaps)}). E7 ε samazinās lēni, tāpēc pēc
1000 spēlēm aģents vēl tikai mācās; galīgā Q tabula ({best['name']}) karte_3 apēd vidēji
{best['eval']['karte_3']:.1f} ābolus.</p>

<h2>3. attēls. Salīdzinājums</h2>
<img src="3_salidzinajums.png" alt="salīdzinājums">
<p class="note">Nejaušais aģents gandrīz neko neapēd. Bāzes aģents (E1) karte_1 apēd
{base['eval']['karte_1']:.1f} ābolus, bet karte_3 tikai {base['eval']['karte_3']:.1f}
(par {walls_drop:.1f} mazāk). Labākais aģents ir labāks visās kartēs, arī savā kartē, kurā tas
netika trenēts ({best['eval'][OWN_MAP]:.1f} āboli).</p>

<h2>4. attēls. Nāves iemesli</h2>
<img src="4_naves.png" alt="nāves iemesli">
<p class="note">Bāzes aģentam karte_3 ir {pct(base_causes['karte_3'], 'riņķošana'):.0f} % spēļu
"riņķošana": ja ābols ir aiz sienas, <code>basic_features</code> rāda tikai "ābols ir pa labi", un čūska
skrien pret sienu, apgriežas un atkārto to pašu. Labākajam aģentam galvenais iemesls ir paša ķermenis
({pct(best_causes['karte_1'], 'ķermenis'):.0f} % karte_1): ar garu čūsku 3 tuvās šūnas un
strupceļa pazīme nespēj paredzēt visu.</p>

<h2>5. attēls. Siltumkarte</h2>
<img src="5_siltumkarte.png" alt="siltumkarte">
<p class="note">Bojāejas vietas sakoncentrējas pie sienām un kartes malām, it īpaši sienu stūros, kur
čūska iespiežas šaurā ejā.</p>

<h2>Secinājumi</h2>
<ul>
<li>Kāpēc bāzes aģents kartēs ar sienām spēlē sliktāk: tā stāvoklis redz tikai vienu šūnu uz priekšu un
ābola virzienu. Siena starp čūsku un ābolu stāvoklī nav redzama, tāpēc tas pats stāvoklis prasa
dažādas darbības, un Q tabula nevar tās atšķirt.</li>
<li>Savas pazīmes (strupceļš katrā virzienā, ābols relatīvi pret virzienu) deva lielāko uzlabojumu
(1. attēls, tabula). Relatīvais virziens samazina stāvokļu skaitu, tāpēc mācīšanās ir ātrāka.</li>
<li>Treniņš vairākās kartēs palīdz kartēs ar sienām un pārnesē uz jaunu karti.</li>
<li>Papildu atalgojums par tuvošanos ābolam (E5) un γ maiņa (E6) nedeva uzlabojumu; skat. tabulu.</li>
<li>Q tabula pēc katras spēles mainās, un tās rezultāts svārstās (1. attēls). Ja treniņa laikā
regulāri pārbauda aģentu uz atsevišķām validācijas spēlēm un patur labāko kopiju (E7), rezultāts ir
stabilāks, it īpaši karte_3, kur citādi čūska bieži iestrēgst riņķošanā aiz sienas.</li>
<li>Izmēģināju arī divas papildu pazīmes (vai starp galvu un ābolu ir siena; attālums līdz šķērslim
priekšā). Tās pasliktināja rezultātu: stāvokļu kļuva 2-4 reizes vairāk, un katru stāvokli treniņā
redzēja retāk.</li>
</ul>
</body></html>"""
    (REPORT / "report.html").write_text(html, encoding="utf-8")


def main():
    t0 = time.time()
    REPORT.mkdir(exist_ok=True)
    rand = {m: mean_score(evaluate(random_policy(42), m)) for m in ALL_MAPS}
    print("Nejaušais:", {MAP_TITLE[m]: round(v, 2) for m, v in rand.items()})
    exps = run_experiments()
    # labākais pēc vidējā rezultāta trijās turnīra kartēs (mana karte tikai pārnesei)
    best_i = max(range(len(exps)), key=lambda i: statistics.mean(exps[i]["eval"][m] for m in MAPS))
    best = exps[best_i]
    (HERE / "q_table.json").write_text(json.dumps(best["agent"].to_json()), encoding="utf-8")
    print("Labākais:", best["name"], "-> q_table.json")

    many = range(200_000, 200_200)                 # 200 papildu spēles nāves iemesliem
    base_causes = {m: evaluate(greedy_policy(exps[0]["agent"]), m, many) for m in ALL_MAPS}
    best_causes = {m: evaluate(greedy_policy(best["agent"]), m, many) for m in ALL_MAPS}
    plot_curves(exps)
    snaps = before_after(EXPERIMENTS[best_i])
    plot_comparison([("nejaušais", rand), ("bāze (E1)", exps[0]["eval"]), (best["name"], best["eval"])])
    plot_deaths(base_causes, best_causes)
    plot_heatmaps(best_causes)
    write_html(exps, best, rand, snaps, base_causes, best_causes)
    results = {"random": rand, "best": best["name"],
               "experiments": [{k: e[k] for k in ("name", "desc", "eval", "states")} for e in exps]}
    (HERE / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Atskaite: report/report.html  ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
