"""Reproducible Q-learning experiments, tournament evaluation and SVG report."""

import argparse
import copy
import html
import json
import random
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
HERE = Path(__file__).resolve().parent
REPORT_DIR = HERE / "report"

import snake_env
from snake_env import ACTIONS, DIRECTIONS, SEED, SnakeEnv, basic_features, is_deadly, next_cell
from agent import (
    FEATURES,
    QAgent,
    save_map_checkpoint,
    save_map_checkpoint_if_improved,
)

COMMON_MAPS = ("karte_1", "karte_2", "karte_3")
OWN_MAP = "Ervins"
ALL_MAPS = COMMON_MAPS + (OWN_MAP,)
TRAIN_SEED_START = 100_000
VALIDATION_SEEDS = range(200, 220)
MAP_CHECKPOINT_SEEDS = range(300, 320)
TOURNAMENT_SEEDS = range(42, 62)
MAX_STEPS = 5000

EXPERIMENTS = (
    {
        "name": "E1 bāze",
        "description": "11 basic_features, karte_1, epsilon nemainās.",
        "feature_set": "basic",
        "maps": ("karte_1",),
        "episodes": 1200,
        "epsilon": 0.1,
        "epsilon_min": 0.1,
        "epsilon_decay": 1.0,
        "shaping": 0.0,
    },
    {
        "name": "E2 epsilon samazināšana",
        "description": "Kā E1, bet epsilon pakāpeniski samazinās.",
        "feature_set": "basic",
        "maps": ("karte_1",),
        "episodes": 1200,
        "epsilon": 1.0,
        "epsilon_min": 0.02,
        "epsilon_decay": 0.997,
        "shaping": 0.0,
    },
    {
        "name": "E3 papildu pazīmes",
        "description": "E2 plus divu soļu briesmas un sasniedzamās lokālās telpas slazda pazīmes.",
        "feature_set": "extended",
        "maps": ("karte_1",),
        "episodes": 3000,
        "epsilon": 1.0,
        "epsilon_min": 0.02,
        "epsilon_decay": 0.997,
        "shaping": 0.0,
    },
    {
        "name": "E4 treniņš trīs kartēs",
        "description": "E3, maiņus trenējot visās kopīgajās kartēs.",
        "feature_set": "extended",
        "maps": COMMON_MAPS,
        "episodes": 10000,
        "epsilon": 1.0,
        "epsilon_min": 0.02,
        "epsilon_decay": 0.998,
        "shaping": 0.0,
    },
    {
        "name": "E5 atalgojuma palīgs",
        "description": "E4 plus neliels treniņa atalgojums par tuvošanos ābolam.",
        "feature_set": "extended",
        "maps": COMMON_MAPS,
        "episodes": 10000,
        "epsilon": 1.0,
        "epsilon_min": 0.02,
        "epsilon_decay": 0.998,
        "shaping": 0.1,
    },
)


def make_env(map_name, seed):
    if map_name != OWN_MAP:
        return SnakeEnv(map_name, seed)
    original_maps_dir = snake_env.MAPS_DIR
    snake_env.MAPS_DIR = HERE
    try:
        return SnakeEnv("karte", seed)
    finally:
        snake_env.MAPS_DIR = original_maps_dir


def food_distance(view):
    if view.food is None:
        return 0
    return abs(view.snake[0][0] - view.food[0]) + abs(view.snake[0][1] - view.food[1])


def cause_of_end(env, previous_view, action, reward):
    if reward > 0 and env.done:
        return "uzvara", None
    if not env.done:
        return "limits", None
    if env.hunger > len(env.free):
        return "riņķošana", previous_view.snake[0]
    cell = next_cell(previous_view, action)
    r, c = cell
    if not (0 <= r < previous_view.height and 0 <= c < previous_view.width) or cell in previous_view.walls:
        return "siena", cell
    return "ķermenis", cell


def train_episode(env, agent, shaping=0.0, max_steps=MAX_STEPS, callback=None):
    view = env.view()
    state = agent.state(view)
    cause = "limits"
    death_cell = None
    for step_number in range(1, max_steps + 1):
        previous_view = view
        action = agent.choose(state)
        next_view, reward, done = env.step(action)
        training_reward = reward
        if shaping and not done and reward < 10:
            training_reward += shaping if food_distance(next_view) < food_distance(view) else -shaping
        next_state = agent.state(next_view)
        agent.update(state, action, training_reward, next_state, done)
        if callback is not None:
            callback(view, action, reward, next_view, done)
        view, state = next_view, next_state
        if done:
            cause, death_cell = cause_of_end(env, previous_view, action, reward)
            break
    agent.end_episode()
    return {
        "score": env.score,
        "steps": step_number,
        "cause": cause,
        "death": death_cell,
    }


def train(agent, map_names, episodes, shaping=0.0, seed_start=TRAIN_SEED_START, on_episode=None):
    envs = {name: make_env(name, seed_start) for name in map_names}
    scores = []
    for episode in range(episodes):
        map_name = map_names[episode % len(map_names)]
        env = envs[map_name]
        env.rng.seed(seed_start + episode)
        env.reset()
        result = train_episode(env, agent, shaping=shaping)
        scores.append(result["score"])
        if on_episode is not None:
            on_episode(episode + 1, agent, result)
    return scores


def evaluate(agent, map_name, seeds=TOURNAMENT_SEEDS):
    results = []
    for seed in seeds:
        env = make_env(map_name, seed)
        view = env.view()
        state = agent.state(view)
        cause, death_cell = "limits", None
        for step_number in range(1, MAX_STEPS + 1):
            action = agent.choose(state, explore=False)
            next_view, reward, done = env.step(action)
            next_state = agent.state(next_view)
            if done:
                cause, death_cell = cause_of_end(env, view, action, reward)
                view = next_view
                break
            view, state = next_view, next_state
        results.append({
            "score": env.score,
            "steps": step_number,
            "cause": cause,
            "death": death_cell,
        })
    return results


def evaluate_random(map_name, seeds=TOURNAMENT_SEEDS):
    results = []
    for seed in seeds:
        rng = random.Random(seed)
        env = make_env(map_name, seed)
        cause, death_cell = "limits", None
        for step_number in range(1, MAX_STEPS + 1):
            view = env.view()
            action = rng.choice(ACTIONS)
            _, reward, done = env.step(action)
            if done:
                cause, death_cell = cause_of_end(env, view, action, reward)
                break
        results.append({
            "score": env.score,
            "steps": step_number,
            "cause": cause,
            "death": death_cell,
        })
    return results


def new_agent(experiment):
    return QAgent(
        feature_set=experiment["feature_set"],
        epsilon=experiment["epsilon"],
        epsilon_min=experiment["epsilon_min"],
        epsilon_decay=experiment["epsilon_decay"],
        seed=SEED,
    )


def mean_score(results):
    return statistics.mean(item["score"] for item in results) if results else 0.0


def save_map_models(agent):
    for map_name in ALL_MAPS:
        previous_agent, best_score = QAgent.from_map_checkpoint(
            map_name, epsilon=0.0, epsilon_min=0.0
        )
        if best_score is None:
            best_score = mean_score(evaluate(previous_agent, map_name, MAP_CHECKPOINT_SEEDS))
            save_map_checkpoint(previous_agent, map_name, best_score)

        candidate_score = mean_score(evaluate(agent, map_name, MAP_CHECKPOINT_SEEDS))
        best_score, saved = save_map_checkpoint_if_improved(
            agent, map_name, candidate_score, best_score
        )
        outcome = "saglabāts" if saved else "netika saglabāts"
        print(
            f"{map_name}: validācija {candidate_score:.2f}, "
            f"labākais {best_score:.2f}; {outcome}"
        )


def svg_document(width, height, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">{body}</svg>'
    )


def save_learning_curve(experiments):
    width, height = 1000, 500
    left, top, right, bottom = 70, 45, 25, 65
    graph_w, graph_h = width - left - right, height - top - bottom
    maximum = max((max(exp["scores"], default=0) for exp in experiments), default=1)
    maximum = max(1, maximum)
    colors = ("#2563eb", "#16a34a", "#f97316", "#9333ea", "#dc2626")
    body = [
        '<rect width="100%" height="100%" fill="white"/>',
        f'<text x="{width/2}" y="25" text-anchor="middle" font-size="18">Mācīšanās līkne (slīdošais vidējais pa 50 spēlēm)</text>',
    ]
    for tick in range(5):
        value = maximum * tick / 4
        y = top + graph_h * (1 - tick / 4)
        body.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left+graph_w}" y2="{y:.1f}" stroke="#ddd"/>')
        body.append(f'<text x="{left-10}" y="{y+4:.1f}" text-anchor="end" font-size="11">{value:.0f}</text>')
    for index, experiment in enumerate(experiments):
        scores = experiment["scores"]
        if not scores:
            continue
        window = min(50, len(scores))
        points = []
        total = 0
        for i, score in enumerate(scores):
            total += score - (scores[i - window] if i >= window else 0)
            average = total / min(i + 1, window)
            x = left + graph_w * i / max(1, len(scores) - 1)
            y = top + graph_h * (1 - average / maximum)
            points.append(f"{x:.1f},{y:.1f}")
        color = colors[index % len(colors)]
        body.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2"/>')
        body.append(f'<text x="{left + 12}" y="{top + 18 + index * 18}" fill="{color}" font-size="12">{html.escape(experiment["name"])}</text>')
    body.extend((
        f'<text x="{left+graph_w/2}" y="{height-18}" text-anchor="middle" font-size="12">Treniņa spēle</text>',
        f'<text x="18" y="{top+graph_h/2}" transform="rotate(-90 18 {top+graph_h/2})" text-anchor="middle" font-size="12">Āboli</text>',
    ))
    (REPORT_DIR / "1_macisanas.svg").write_text(svg_document(width, height, "".join(body)), encoding="utf-8")


def save_board_svg(view, path, title, trail=()):
    cell_size = 24
    width = view.width * cell_size
    height = view.height * cell_size + 34
    body = [
        '<rect width="100%" height="100%" fill="#111827"/>',
        f'<text x="8" y="23" fill="white" font-size="16">{html.escape(title)}</text>',
    ]
    trail = set(trail)
    snake = set(view.snake)
    for r in range(view.height):
        for c in range(view.width):
            cell = (r, c)
            color = "#f3f4f6"
            if cell in view.walls:
                color = "#4b5563"
            elif cell in trail:
                color = "#dbeafe"
            if cell == view.food:
                color = "#ef4444"
            if cell in snake:
                color = "#16a34a" if cell == view.snake[0] else "#4ade80"
            body.append(
                f'<rect x="{c*cell_size}" y="{34+r*cell_size}" width="{cell_size}" '
                f'height="{cell_size}" fill="{color}" stroke="#9ca3af" stroke-width="0.5"/>'
            )
    (REPORT_DIR / path).write_text(svg_document(width, height, "".join(body)), encoding="utf-8")


def save_before_after(chosen):
    agent = new_agent(chosen)
    snapshots = {}

    def capture(episode, current_agent, _result):
        if episode in (10, 100, 1000):
            snapshots[episode] = copy.deepcopy(current_agent)

    train(agent, chosen["maps"], 1000, shaping=chosen["shaping"], on_episode=capture)
    for episode, snapshot in snapshots.items():
        env = make_env("karte_1", SEED)
        view = env.view()
        trail = []
        state = snapshot.state(view)
        for _ in range(MAX_STEPS):
            trail.append(view.snake[0])
            action = snapshot.choose(state, explore=False)
            view, _, done = env.step(action)
            state = snapshot.state(view)
            if done:
                break
        save_board_svg(view, f"2_pec_{episode}.svg", f"Pēc {episode} treniņa spēlēm · āboli: {env.score}", trail)


def save_comparison(results):
    map_names = list(ALL_MAPS)
    agents = ("Nejaušais", "Bāzes Q", "Izvēlētais Q")
    metrics = {}
    for map_name in map_names:
        metrics[(agents[0], map_name)] = mean_score(results["random"][map_name])
        metrics[(agents[1], map_name)] = mean_score(results["baseline"][map_name])
        metrics[(agents[2], map_name)] = mean_score(results["best"][map_name])
    width, height = 1000, 470
    left, top, graph_h = 80, 55, 320
    maximum = max(metrics.values(), default=1)
    maximum = max(1, maximum)
    body = ['<rect width="100%" height="100%" fill="white"/>',
            f'<text x="{width/2}" y="28" text-anchor="middle" font-size="18">Vidējie apēstie āboli (20 spēles, seed 42–61)</text>']
    colors = ("#9ca3af", "#3b82f6", "#16a34a")
    group_w = 190
    bar_w = 32
    for map_i, map_name in enumerate(map_names):
        base_x = left + map_i * group_w + 14
        for agent_i, agent_name in enumerate(agents):
            value = metrics[(agent_name, map_name)]
            bar_h = graph_h * value / maximum
            x = base_x + agent_i * (bar_w + 8)
            y = top + graph_h - bar_h
            body.append(f'<rect x="{x}" y="{y:.1f}" width="{bar_w}" height="{bar_h:.1f}" fill="{colors[agent_i]}"/>')
            body.append(f'<text x="{x+bar_w/2}" y="{y-4:.1f}" text-anchor="middle" font-size="10">{value:.1f}</text>')
        body.append(f'<text x="{base_x+55}" y="{top+graph_h+22}" text-anchor="middle" font-size="11">{html.escape(map_name)}</text>')
    for index, label in enumerate(agents):
        x = left + index * 190
        body.append(f'<rect x="{x}" y="425" width="12" height="12" fill="{colors[index]}"/><text x="{x+18}" y="436" font-size="11">{label}</text>')
    (REPORT_DIR / "3_salidzinajums.svg").write_text(svg_document(width, height, "".join(body)), encoding="utf-8")


def save_deaths(results):
    causes = ("siena", "ķermenis", "riņķošana", "uzvara", "limits")
    colors = ("#ef4444", "#f97316", "#8b5cf6", "#22c55e", "#6b7280")
    maps = list(ALL_MAPS)
    width, height = 1000, 440
    body = ['<rect width="100%" height="100%" fill="white"/>',
            f'<text x="{width/2}" y="26" text-anchor="middle" font-size="18">Spēļu beigu iemesli: bāzes un izvēlētais aģents</text>']
    group_index = 0
    for agent_key, agent_name in (("baseline", "Bāze"), ("best", "Izvēlētais")):
        for map_name in maps:
            x = 70 + group_index * 112
            base_y, total_h = 350, 260
            counts = Counter(item["cause"] for item in results[agent_key][map_name])
            y = base_y
            for cause, color in zip(causes, colors):
                amount = counts[cause] / max(1, len(results[agent_key][map_name])) * total_h
                y -= amount
                if amount:
                    body.append(f'<rect x="{x}" y="{y:.1f}" width="46" height="{amount:.1f}" fill="{color}"/>')
            body.append(f'<text x="{x+23}" y="{base_y+17}" text-anchor="middle" font-size="9">{html.escape(map_name)}</text>')
            body.append(f'<text x="{x+23}" y="{base_y+31}" text-anchor="middle" font-size="9">{agent_name}</text>')
            group_index += 1
    for i, (cause, color) in enumerate(zip(causes, colors)):
        x = 85 + i * 165
        body.append(f'<rect x="{x}" y="405" width="12" height="12" fill="{color}"/><text x="{x+18}" y="416" font-size="11">{html.escape(cause)}</text>')
    (REPORT_DIR / "4_beigu_iemesli.svg").write_text(svg_document(width, height, "".join(body)), encoding="utf-8")


def save_heatmap(results):
    maps = {}
    for map_name in ALL_MAPS:
        env = make_env(map_name, SEED)
        counts = Counter(
            result["death"] for result in results["best"][map_name]
            if result["death"] is not None
        )
        maps[map_name] = (env, counts)
    cell = 12
    panel_w, panel_h = 360, 250
    width, height = panel_w * 2, panel_h * 2
    body = ['<rect width="100%" height="100%" fill="white"/>']
    for index, (map_name, (env, counts)) in enumerate(maps.items()):
        x0 = (index % 2) * panel_w
        y0 = (index // 2) * panel_h
        body.append(f'<text x="{x0+8}" y="{y0+18}" font-size="14">{html.escape(map_name)} · nāves vietas</text>')
        maximum = max(counts.values(), default=1)
        scale = min(1.0, (panel_w - 16) / (env.width * cell), (panel_h - 35) / (env.height * cell))
        size = max(2, int(cell * scale))
        for r in range(env.height):
            for c in range(env.width):
                position = (r, c)
                if position in env.walls:
                    color = "#374151"
                else:
                    count = counts[position]
                    ratio = count / maximum if maximum else 0
                    color = f"#{255:02x}{round(245-180*ratio):02x}{round(245-180*ratio):02x}"
                body.append(
                    f'<rect x="{x0+8+c*size}" y="{y0+27+r*size}" width="{size}" height="{size}" fill="{color}"/>'
                )
    (REPORT_DIR / "5_naves_siltumkarte.svg").write_text(svg_document(width, height, "".join(body)), encoding="utf-8")


def write_report(experiments, results, chosen, validation):
    rows = []
    for map_name in ALL_MAPS:
        rows.append(
            "<tr><th>{}</th><td>{:.1f}</td><td>{:.1f}</td><td>{:.1f}</td></tr>".format(
                html.escape(map_name),
                mean_score(results["random"][map_name]),
                mean_score(results["baseline"][map_name]),
                mean_score(results["best"][map_name]),
            )
        )
    experiment_rows = "".join(
        f"<tr><td>{html.escape(exp['name'])}</td><td>{html.escape(exp['description'])}</td>"
        f"<td>{exp['validation_score']:.2f}</td><td>{exp['states']}</td><td>{exp['seconds']:.1f}</td></tr>"
        for exp in experiments
    )
    sections = (
        ("1. Mācīšanās līkne", "1_macisanas.svg", "Līkne rāda, kā atalgojums mainījās treniņa laikā. Visas treniņa sēklas ir atdalītas no turnīra sēklām."),
        ("3. Salīdzinājums", "3_salidzinajums.svg", "Nejaušais, bāzes Q un izvēlētais Q aģents tika vērtēti tajās pašās sēklās 42–61."),
        ("4. Nāves iemesli", "4_beigu_iemesli.svg", "Stabiņi rāda katra spēles beigu iemesla proporciju; sienas un ķermenis ir atsevišķi no riņķošanas."),
        ("5. Siltumkarte", "5_naves_siltumkarte.svg", "Sarkanāks tonis iezīmē biežākās nāves šūnas. Karte Ervins netika izmantota treniņā."),
    )
    section_html = [
        f'<section><h2>{title}</h2><p>{description}</p><img src="{image}" alt="{title}"></section>'
        for title, image, description in sections
    ]
    before_after_html = (
        '<section><h2>2. Pirms un pēc</h2>'
        '<p>Attēli rāda izvēlēto politiku pēc atsevišķas apmācības 10, 100 un 1000 spēles.</p>'
        '<img src="2_pec_10.svg" alt="Pēc 10 spēlēm">'
        '<img src="2_pec_100.svg" alt="Pēc 100 spēlēm">'
        '<img src="2_pec_1000.svg" alt="Pēc 1000 spēlēm"></section>'
    )
    report_sections = section_html[0] + before_after_html + "".join(section_html[1:])
    experiment_html = f"""
    <h2>Eksperimenti</h2>
    <p>Izvēle veikta pēc vidējā rezultāta validācijas sēklās 200–219, nevis turnīra sēklās 42–61.
    Izvēlētais: <strong>{html.escape(chosen['name'])}</strong>, validācijas vidējais {validation:.2f}.</p>
    <table><thead><tr><th>Eksperiments</th><th>Mainīts</th><th>Validācija</th><th>Q stāvokļi</th><th>Sekundes</th></tr></thead>
    <tbody>{experiment_rows}</tbody></table>
    """
    table_html = f"""
    <h2>Turnīra vērtēšana</h2>
    <p>Katram aģentam 20 spēles katrā kartē, seed 42–61.</p>
    <table><thead><tr><th>Karte</th><th>Nejaušais</th><th>Bāzes Q</th><th>Labākais Q</th></tr></thead>
    <tbody>{''.join(rows)}</tbody></table>
    """
    page = f"""<!doctype html>
<html lang="lv"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Ervins — Snake Q-learning atskaite</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#172033}}
section,table{{margin:2rem 0}}img{{max-width:100%;height:auto;border:1px solid #ddd}}table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ddd;padding:.5rem;text-align:left}}th{{background:#f2f5f9}}</style>
<h1>Čūska, kas mācās — Q-learning</h1>
<p>Stratēģiju neieraksta ar roku: darbību izvēlas apmācītā Q tabula. Mācīšanās notiek ar epsilon-greedy
izpēti un Q atjaunošanu pēc katra soļa. Treniņa vides sēklas sākas no 100000; turnīra sēklas netiek izmantotas atlasei.</p>
{experiment_html}{table_html}{report_sections}
</html>"""
    (REPORT_DIR / "report.html").write_text(page, encoding="utf-8")


def run(episode_scale=1.0):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    experiments = []
    agents = {}
    for spec in EXPERIMENTS:
        experiment = dict(spec)
        experiment["episodes"] = max(1, round(spec["episodes"] * episode_scale))
        started = time.perf_counter()
        agent = new_agent(experiment)
        scores = train(agent, experiment["maps"], experiment["episodes"], shaping=experiment["shaping"])
        experiment["scores"] = scores
        experiment["states"] = len(agent.q)
        experiment["seconds"] = time.perf_counter() - started
        experiment["validation_score"] = statistics.mean(
            mean_score(evaluate(agent, map_name, VALIDATION_SEEDS))
            for map_name in COMMON_MAPS
        )
        experiments.append(experiment)
        agents[experiment["name"]] = agent
        print(
            f"{experiment['name']}: validācija {experiment['validation_score']:.2f}, "
            f"{experiment['states']} stāvokļi, {experiment['seconds']:.1f}s"
        )

    candidates = experiments[1:]
    chosen = max(candidates, key=lambda exp: exp["validation_score"])
    best_agent = agents[chosen["name"]]
    baseline_agent = agents[experiments[0]["name"]]
    save_map_models(best_agent)

    results = {"random": {}, "baseline": {}, "best": {}}
    for map_name in ALL_MAPS:
        map_agent, _best_validation_score = QAgent.from_map_checkpoint(
            map_name, epsilon=0.0, epsilon_min=0.0
        )
        results["random"][map_name] = evaluate_random(map_name)
        results["baseline"][map_name] = evaluate(baseline_agent, map_name)
        results["best"][map_name] = evaluate(map_agent, map_name)
        print(
            f"{map_name}: random {mean_score(results['random'][map_name]):.1f}, "
            f"base {mean_score(results['baseline'][map_name]):.1f}, "
            f"best {mean_score(results['best'][map_name]):.1f}"
        )

    save_learning_curve(experiments)
    save_before_after(chosen)
    save_comparison(results)
    save_deaths(results)
    save_heatmap(results)
    write_report(experiments, results, chosen, chosen["validation_score"])
    (HERE / "results.json").write_text(
        json.dumps(
            {
                "selected_experiment": chosen["name"],
                "validation_score": chosen["validation_score"],
                "experiments": [
                    {key: value for key, value in exp.items() if key not in ("scores",)}
                    for exp in experiments
                ],
                "evaluation": {
                    key: {
                        map_name: {
                            "mean_score": mean_score(game_results),
                            "causes": dict(Counter(item["cause"] for item in game_results)),
                        }
                        for map_name, game_results in maps.items()
                    }
                    for key, maps in results.items()
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode-scale", type=float, default=1.0,
                        help="Scale experiment episode counts (for quick smoke runs).")
    args = parser.parse_args()
    if args.episode_scale <= 0:
        parser.error("--episode-scale must be positive")
    run(args.episode_scale)
