"""Izvērtē aģentus un izveido report/report.html ar visiem grafikiem."""
import html
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from PIL import Image, ImageDraw, ImageFont

from snake_env import ACTIONS, SnakeEnv
from train import (
    ALL_MAPS,
    BASE_MAPS,
    MAP_LABELS,
    OWN_MAP,
    QLearner,
    TOURNAMENT_SEEDS,
    evaluate,
    play_episode,
)

REPORT = HERE / "report"
DEATH_SEEDS = range(3000, 3060)
GIF_MAP = "karte_3"
GIF_SEED = 7000
SNAPSHOTS = ("10", "100", "1000", "final")
DEATH_ORDER = ("siena", "ķermenis", "riņķošana", "limits", "uzvara")
DEATH_COLORS = ("#f2a600", "#257de0", "#f47230", "#888888", "#00a879")
COLORS = ("#888888", "#257de0", "#f47230")


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def moving_average(values, window=100):
    values = np.asarray(values, dtype=float)
    if not len(values):
        return values
    result = np.empty(len(values), dtype=float)
    for index in range(len(values)):
        start = max(0, index - window + 1)
        result[index] = values[start : index + 1].mean()
    return result


def load_learner(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    learner = QLearner(data["features"])
    learner.q = {
        tuple(int(value) for value in key.split(",")): values
        for key, values in data["q"].items()
    }
    return learner, data


def evaluate_random(map_name, seeds):
    outcomes = []
    for seed in seeds:
        rng = random.Random(seed)
        env = SnakeEnv(map_name, seed=seed)
        policy = lambda _view, rng=rng: rng.choice(ACTIONS)
        outcomes.append(play_episode(env, policy, reset=False))
    return outcomes


def evaluate_deaths(policy, map_names, seeds):
    return {
        map_name: [
            play_episode(SnakeEnv(map_name, seed=seed), policy, reset=False)
            for seed in seeds
        ]
        for map_name in map_names
    }


def style(axis):
    axis.set_facecolor("#ffffff")
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axis.spines[side].set_color("#e6e6e6")
    axis.tick_params(colors="#666666", labelsize=8)
    axis.yaxis.grid(True, color="#e6e6e6", linewidth=0.8)
    axis.set_axisbelow(True)


def save_figure(figure, path):
    figure.tight_layout()
    figure.savefig(path, dpi=120, facecolor="#ffffff", bbox_inches="tight")
    plt.close(figure)


def plot_learning(experiments):
    count = len(experiments)
    columns = 2
    rows = (count + columns - 1) // columns
    figure, axes = plt.subplots(rows, columns, figsize=(12, 3.2 * rows), squeeze=False)
    max_score = max(max(item["scores"], default=0) for item in experiments)
    for axis, result in zip(axes.flat, experiments):
        style(axis)
        values = result["scores"]
        episodes = np.arange(1, len(values) + 1)
        axis.scatter(episodes, values, s=3, color="#c4c4c4", linewidths=0, rasterized=True)
        axis.plot(episodes, moving_average(values), color="#257de0", linewidth=1.8)
        axis.set_title(result["config"]["name"], loc="left", fontsize=10)
        axis.set_xlabel("Treniņa spēle")
        axis.set_ylabel("Apēstie āboli")
        axis.set_ylim(0, max(1, max_score * 1.08))
    for axis in list(axes.flat)[count:]:
        axis.axis("off")
    figure.text(
        0.01,
        0.005,
        "Pelēks punkts: vienas spēles rezultāts. Zilā līnija: slīdošais vidējais 100 spēlēs.",
        color="#555555",
        fontsize=9,
    )
    save_figure(figure, REPORT / "learning_curves.png")


def plot_comparison(agents):
    figure, axis = plt.subplots(figsize=(10, 4.5))
    style(axis)
    width = 0.78 / len(agents)
    positions = np.arange(len(ALL_MAPS))
    for index, (name, outcomes) in enumerate(agents):
        values = [mean(item["score"] for item in outcomes[map_name]) for map_name in ALL_MAPS]
        bars = axis.bar(
            positions + (index - (len(agents) - 1) / 2) * width,
            values,
            width * 0.92,
            color=COLORS[index],
            label=name,
        )
        for bar, value in zip(bars, values):
            axis.text(
                bar.get_x() + bar.get_width() / 2,
                value + 0.3,
                f"{value:.1f}".replace(".", ","),
                ha="center",
                fontsize=8,
            )
    axis.set_xticks(
        positions,
        [MAP_LABELS[map_name] + (" (netrenēta)" if map_name == OWN_MAP else "") for map_name in ALL_MAPS],
    )
    axis.set_ylabel("Vidēji apēstie āboli (20 spēles)")
    axis.legend(frameon=False, ncols=len(agents))
    save_figure(figure, REPORT / "comparison.png")


def plot_deaths(death_sets):
    figure, axes = plt.subplots(len(death_sets), 1, figsize=(11, 8), sharex=True, squeeze=False)
    y = np.arange(len(ALL_MAPS))
    for axis, (agent_name, results) in zip(axes.flat, death_sets):
        left = np.zeros(len(ALL_MAPS))
        for color, reason in zip(DEATH_COLORS, DEATH_ORDER):
            percentages = []
            for map_name in ALL_MAPS:
                outcomes = results[map_name]
                count = sum(item["death"] == reason for item in outcomes)
                percentages.append(100 * count / len(outcomes) if outcomes else 0)
            axis.barh(y, percentages, left=left, color=color, label=reason, height=0.62)
            for row, (offset, percentage) in enumerate(zip(left, percentages)):
                if percentage >= 13:
                    axis.text(offset + percentage / 2, row, f"{percentage:.0f}%", ha="center", va="center", fontsize=8)
            left += np.asarray(percentages)
        axis.set_yticks(y, [MAP_LABELS[map_name] for map_name in ALL_MAPS])
        axis.set_xlim(0, 100)
        axis.set_title(agent_name, loc="left", fontsize=10)
        axis.set_xlabel("Spēļu daļa (%)")
        axis.yaxis.grid(False)
        axis.xaxis.grid(True, color="#e6e6e6")
    handles, labels = axes.flat[0].get_legend_handles_labels()
    figure.legend(handles, labels, frameon=False, loc="upper center", ncols=len(DEATH_ORDER))
    figure.tight_layout(rect=(0, 0, 1, 0.94))
    figure.savefig(REPORT / "deaths.png", dpi=120, facecolor="#ffffff", bbox_inches="tight")
    plt.close(figure)


def plot_heatmaps(death_sets):
    figure, axes = plt.subplots(len(death_sets), len(ALL_MAPS), figsize=(12, 5.5), squeeze=False)
    for row, (agent_name, results) in enumerate(death_sets):
        for column, map_name in enumerate(ALL_MAPS):
            axis = axes[row, column]
            env = SnakeEnv(map_name)
            grid = np.zeros((env.height, env.width), dtype=float)
            for outcome in results[map_name]:
                cell = outcome["cell"]
                if cell is not None:
                    grid[cell] += 1
            wall_mask = np.zeros_like(grid)
            for cell in env.walls:
                wall_mask[cell] = 1
            heat = axis.imshow(np.ma.masked_where(wall_mask == 1, grid), cmap="Blues", vmin=0)
            axis.imshow(
                np.ma.masked_where(wall_mask == 0, wall_mask),
                cmap=ListedColormap(["#3d3d3d"]),
                vmin=0,
                vmax=1,
            )
            axis.set_xticks([])
            axis.set_yticks([])
            if row == 0:
                axis.set_title(MAP_LABELS[map_name], fontsize=9)
            if column == 0:
                axis.set_ylabel(agent_name, fontsize=9)
            figure.colorbar(heat, ax=axis, fraction=0.05, pad=0.03)
    figure.suptitle("Nāves vietu siltumkartes", y=1.02)
    save_figure(figure, REPORT / "heatmap.png")


def _font(size):
    for name in ("arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _frame(env, caption, cell_size=12):
    top = 22
    image = Image.new("RGB", (env.width * cell_size, env.height * cell_size + top), "white")
    draw = ImageDraw.Draw(image)
    draw.text((5, 4), caption, fill="#191919", font=_font(12))
    for row, column in env.walls:
        x, y = column * cell_size, top + row * cell_size
        draw.rectangle((x, y, x + cell_size - 1, y + cell_size - 1), fill="#3d3d3d")
    if env.food is not None:
        row, column = env.food
        x, y = column * cell_size, top + row * cell_size
        draw.ellipse((x + 2, y + 2, x + cell_size - 3, y + cell_size - 3), fill="#ec4647")
    for index, (row, column) in enumerate(env.snake):
        x, y = column * cell_size, top + row * cell_size
        fill = "#0b6b1b" if index == 0 else "#2fa84a"
        draw.rectangle((x + 1, y + 1, x + cell_size - 2, y + cell_size - 2), fill=fill)
    return image


def make_gif(serialized_q, features, label, path, seed):
    learner = QLearner(features)
    learner.q = {
        tuple(int(value) for value in key.split(",")): values
        for key, values in serialized_q.items()
    }
    env = SnakeEnv(GIF_MAP, seed=seed)
    frames = [_frame(env, f"{label} | apples: 0")]
    steps = 0

    def capture(current_env, _view):
        nonlocal steps
        steps += 1
        if steps % 20 == 0:
            frames.append(_frame(current_env, f"{label} | apples: {current_env.score}"))

    outcome = play_episode(env, learner.act, on_step=capture, reset=False)
    frames.append(_frame(env, f"{label} | apples: {env.score}"))
    if len(frames) > 160:
        stride = len(frames) / 160
        frames = [frames[int(index * stride)] for index in range(160)] + [frames[-1]]
    frames.extend([frames[-1]] * 8)
    frames[0].save(
        path,
        save_all=True,
        append_images=frames[1:],
        duration=75,
        loop=0,
        optimize=True,
    )
    return outcome


def _fmt(number):
    return f"{number:.1f}".replace(".", ",")


def _html_table(headers, rows, highlight_last=False):
    head = "".join(f"<th>{html.escape(str(header))}</th>" for header in headers)
    body = []
    for index, row in enumerate(rows):
        row_class = ' class="best"' if highlight_last and index == len(rows) - 1 else ""
        cells = "".join(f"<td>{value}</td>" for value in row)
        body.append(f"<tr{row_class}>{cells}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def build_html(experiments, agents, death_sets, gif_results, q_metadata):
    base = agents[1][1]
    best = agents[2][1]

    experiment_rows = []
    for result in experiments:
        config = result["config"]
        development = result["dev_scores"]
        means = [mean(development[map_name]) for map_name in ALL_MAPS]
        mean_standard = mean(means[: len(BASE_MAPS)])
        experiment_rows.append(
            [
                html.escape(config["name"]),
                html.escape(config["note"]),
                html.escape(config["features"]),
                str(config["episodes"]),
                *[_fmt(value) for value in means],
                _fmt(mean_standard),
            ]
        )
    experiment_table = _html_table(
        ["Eksperiments", "Izmaiņa", "Pazīmes", "Treniņa spēles", "karte_1", "karte_2", "karte_3", "sava", "Vid. 3 kartēs"],
        experiment_rows,
        highlight_last=True,
    )

    comparison_rows = []
    for name, outcomes in agents:
        values = [mean(item["score"] for item in outcomes[map_name]) for map_name in ALL_MAPS]
        comparison_rows.append([html.escape(name), *[_fmt(value) for value in values], _fmt(mean(values[:3]))])
    comparison_table = _html_table(
        ["Aģents", "karte_1", "karte_2", "karte_3", "sava (netrenēta)", "Vid. 3 kartēs"],
        comparison_rows,
        highlight_last=True,
    )

    own_transfer = mean(item["score"] for item in best[OWN_MAP])
    base_one = mean(item["score"] for item in base["karte_1"])
    base_two = mean(item["score"] for item in base["karte_2"])
    base_three = mean(item["score"] for item in base["karte_3"])
    wall_drop_two = 100 * (1 - base_two / max(base_one, 0.01))
    wall_drop_three = 100 * (1 - base_three / max(base_one, 0.01))

    gif_html = "".join(
        f'<div><img src="{html.escape(filename)}" alt="{html.escape(label)}">'
        f"<p>{html.escape(label)}: {outcome['score']} āboli, "
        f"{outcome['steps']} soļi, beigas — {html.escape(str(outcome['death']))}</p></div>"
        for filename, label, outcome in gif_results
    )
    sections = [
        ("fig1", "Mācīšanās līknes", "learning_curves.png",
         "Pelēkie punkti rāda katras treniņa spēles ābolu skaitu, zilā līnija — slīdošo vidējo 100 spēlēs. "
         "Salīdzinājums parāda, kā papildu pazīmes un treniņš vairākās kartēs maina mācīšanās gaitu."),
        ("fig2", "Pirms un pēc treniņa", None,
         "Skat. 2. att.: tās pašas kartes un sēklas spēles ar tabulām pēc 10, 100, 1000 spēlēm un pilnā treniņa beigās. "
         "Agrīnā tabula vēl ir nepilnīga; noslēguma aģents jau ir apguvis noderīgus gājienus."),
        ("fig3", "Nejaušā, bāzes un labākā aģenta salīdzinājums", "comparison.png",
         f"Skat. 3. att. Bāzes aģenta rezultāts sienu kartēs krītas par {wall_drop_two:.0f}% (karte_2) un "
         f"{wall_drop_three:.0f}% (karte_3), salīdzinot ar karte_1. Labākais aģents netrenētajā kartē vidēji "
         f"apēd {own_transfer:.1f} ābolus."),
        ("fig4", "Nāves iemesli", "deaths.png",
         "Skat. 4. att.; joslas rāda sienas, ķermeņa sadursmes, riņķošanu un citus spēles beigu iemeslus katrai kartei. "
         "Nāves iemeslu sadalījums paskaidro, kāpēc sniegums dažādās kartēs atšķiras."),
        ("fig5", "Nāves vietu siltumkarte", "heatmap.png",
         "Skat. 5. att.; tumšākas šūnas norāda vietas, kur čūskas galva biežāk atradās spēles beigās. "
         "Pelēkās šūnas ir sienas."),
    ]
    toc = "".join(
        f'<li><a href="#{anchor}">{number}. att. {html.escape(title)}</a></li>'
        for number, (anchor, title, _, _) in enumerate(sections, start=1)
    )
    figures = []
    for number, (anchor, title, image, conclusion) in enumerate(sections, start=1):
        if image is None:
            content = f'<div class="gifs">{gif_html}</div>'
        else:
            content = f'<img src="{image}" alt="{html.escape(title)}">'
        figures.append(
            f'<section id="{anchor}"><h2>{number}. att. {html.escape(title)}</h2>'
            f"<figure>{content}<figcaption>{conclusion}</figcaption></figure></section>"
        )

    experiment_names = ", ".join(html.escape(item["config"]["name"]) for item in experiments)
    return f"""<!doctype html>
<html lang="lv"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Čūska, kas mācās — Martins Vaivods</title>
<style>
body{{font-family:system-ui,"Segoe UI",sans-serif;max-width:1080px;margin:auto;padding:24px;color:#191919}}
table{{border-collapse:collapse;width:100%;font-size:14px;margin:12px 0}}
th,td{{border-bottom:1px solid #ddd;padding:7px;text-align:right}}th:first-child,td:first-child{{text-align:left}}
td:nth-child(2){{text-align:left}}tr.best{{background:#eef5fe;font-weight:bold}}
img{{max-width:100%;height:auto;border:1px solid #eee}}figure{{margin:12px 0}}
figcaption{{line-height:1.55;margin-top:8px}}section{{margin:36px 0}}.gifs{{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}}
.gifs p{{text-align:center;font-size:13px}}.muted{{color:#666}}
</style></head><body>
<h1>Čūska, kas mācās — Martins Vaivods</h1>
<p class="muted">Q-learning · labākais aģents: {html.escape(q_metadata['features'])} pazīmes,
{q_metadata['states']} Q stāvokļi. Novērtējums ar turnīra sēklām 42–61.</p>
<h2>Kopsavilkums</h2>
<p>Nejaušais aģents, bāzes Q tabula un uzlabotais Q-learning modelis salīdzināti vienās un tajās pašās
spēlēs. Bāzes aģents kartēs ar sienām sasniedz vidēji {_fmt(base_two)} un {_fmt(base_three)} ābolus,
labākais — {_fmt(mean(item['score'] for item in best['karte_2']))} un
{_fmt(mean(item['score'] for item in best['karte_3']))}. Netrenētajā kartē labākais vidēji apēd
{_fmt(own_transfer)} ābolus.</p>
<h2>Saturs</h2><ol>{toc}</ol>
<h2>Eksperimentu rezultāti</h2>
<p>Izstrādes novērtējums veikts ar sēklām 2000–2019, kas nav ne treniņa, ne turnīra sēklas.
Salīdzinātie varianti: {experiment_names}. Tabulas pēdējā rinda ir pilnais modelis.</p>
{experiment_table}
{''.join(figures)}
<h2>Aģentu salīdzinājums</h2>{comparison_table}
<h2>Secinājumi</h2>
<ul>
<li><b>Sienas:</b> bāzes pazīmes redz tikai tuvāko apdraudējumu un ābola virzienu; tās nepasaka, ka ceļu aizšķērso siena.
Attāluma un strupceļa pazīmes palīdz to atšķirt (skat. 3.–5. att.).</li>
<li><b>Mācīšanās:</b> ε sākumā ļauj izpētīt gājienus; to pakāpeniska samazināšana vēlāk liek biežāk izmantot
iemācīto. Q-learning atjaunina darbību vērtības pēc saņemtā atalgojuma.</li>
<li><b>Pārnese:</b> sava karte nav izmantota treniņā. Rezultāts tajā parāda, cik labi apgūtās pazīmes pārnesas
uz citu sienu izkārtojumu.</li>
</ul>
<p class="muted">Treniņa eksperimenti: {experiment_names}. Pēdējā Q tabula saglabāta <code>q_table.json</code>.</p>
</body></html>"""


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    required = (
        HERE / "training_results.json",
        HERE / "baseline_q.json",
        HERE / "snapshots.json",
        HERE / "q_table.json",
    )
    for path in required:
        if not path.exists():
            raise FileNotFoundError(f"Trūkst {path.name}; vispirms palaid train.py.")

    REPORT.mkdir(parents=True, exist_ok=True)
    training = json.loads((HERE / "training_results.json").read_text(encoding="utf-8"))
    snapshots = json.loads((HERE / "snapshots.json").read_text(encoding="utf-8"))
    baseline, _ = load_learner(HERE / "baseline_q.json")
    best, best_metadata = load_learner(HERE / "q_table.json")
    best_features = best_metadata["features"]

    print("Vērtē nejaušo, bāzes un labāko aģentu...")
    random_eval = {
        map_name: evaluate_random(map_name, TOURNAMENT_SEEDS) for map_name in ALL_MAPS
    }
    baseline_eval = {
        map_name: evaluate(baseline.act, map_name, TOURNAMENT_SEEDS)
        for map_name in ALL_MAPS
    }
    best_eval = {
        map_name: evaluate(best.act, map_name, TOURNAMENT_SEEDS)
        for map_name in ALL_MAPS
    }
    agents = [
        ("Nejaušais", random_eval),
        ("Bāze (E1)", baseline_eval),
        ("Labākais (E6)", best_eval),
    ]

    print("Skaita nāves iemeslus un vietas...")
    random_deaths = {
        map_name: evaluate_random(map_name, DEATH_SEEDS) for map_name in ALL_MAPS
    }
    baseline_deaths = evaluate_deaths(baseline.act, ALL_MAPS, DEATH_SEEDS)
    best_deaths = evaluate_deaths(best.act, ALL_MAPS, DEATH_SEEDS)
    death_sets = [
        ("Nejaušais", random_deaths),
        ("Bāze (E1)", baseline_deaths),
        ("Labākais (E6)", best_deaths),
    ]
    heatmap_sets = death_sets[1:]

    print("Veido grafikus un GIF animācijas...")
    plot_learning(training["experiments"])
    plot_comparison(agents)
    plot_deaths(death_sets)
    plot_heatmaps(heatmap_sets)

    gif_results = []
    labels = {
        "10": "Pēc 10 spēlēm",
        "100": "Pēc 100 spēlēm",
        "1000": "Pēc 1000 spēlēm",
        "final": "Pēc pilnā treniņa",
    }
    for key in SNAPSHOTS:
        filename = f"snake_{key}.gif"
        outcome = make_gif(
            snapshots[key],
            best_features,
            labels[key],
            REPORT / filename,
            GIF_SEED,
        )
        gif_results.append((filename, labels[key], outcome))

    report_html = build_html(
        training["experiments"], agents, death_sets, gif_results, best_metadata
    )
    (REPORT / "report.html").write_text(report_html, encoding="utf-8")
    summary = {
        "random": {
            map_name: mean(item["score"] for item in results)
            for map_name, results in random_eval.items()
        },
        "baseline": {
            map_name: mean(item["score"] for item in results)
            for map_name, results in baseline_eval.items()
        },
        "best": {
            map_name: mean(item["score"] for item in results)
            for map_name, results in best_eval.items()
        },
        "best_features": best_features,
        "best_states": best_metadata["states"],
    }
    (REPORT / "results.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Atskaite gatava: {REPORT / 'report.html'}")


if __name__ == "__main__":
    main()
