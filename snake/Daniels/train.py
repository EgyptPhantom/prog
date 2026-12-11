"""Q-learning treniņš, novērtēšana un HTML/SVG atskaites izveide."""
import argparse
import html
import json
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import snake_env as environment
from snake_env import ACTIONS, DIRECTIONS, SEED, SnakeEnv, basic_features, next_cell
from agent import enhanced_features, state_key

HERE = Path(__file__).resolve().parent
TABLE_PATH = HERE / "q_table.json"
REPORT_DIR = HERE / "report"
OFFICIAL_MAPS = ("karte_1", "karte_2", "karte_3")
OWN_MAP = "Daniels"
ALPHA = 0.12
GAMMA = 0.90
EPSILON_START = 1.0
EPSILON_MIN = 0.03
EPSILON_DECAY = 0.9994
MAX_STEPS = 2000


def make_env(map_name, seed):
    if map_name != OWN_MAP:
        return SnakeEnv(map_name, seed)
    original_loader = environment.load_map

    def load_own_map(name):
        if name != OWN_MAP:
            return original_loader(name)
        rows = (HERE / "karte.txt").read_text(encoding="utf-8").split()
        if not rows or len({len(row) for row in rows}) != 1:
            raise ValueError("Daniels kartei jābūt taisnstūrveida")
        cells = {(r, c): mark for r, row in enumerate(rows) for c, mark in enumerate(row)}
        if set(cells.values()) - set("#.S"):
            raise ValueError("Daniels kartē atļauti tikai simboli # . S")
        starts = [cell for cell, mark in cells.items() if mark == "S"]
        if len(starts) != 1:
            raise ValueError("Daniels kartē jābūt tieši vienam S")
        walls = frozenset(cell for cell, mark in cells.items() if mark == "#")
        r, c = starts[0]
        body = ((r, c), (r, c - 1), (r, c - 2))
        if any(cell not in cells or cell in walls for cell in body):
            raise ValueError("Daniels kartē pa kreisi no S vajag 2 brīvas šūnas")
        return len(rows), len(rows[0]), walls, body

    environment.load_map = load_own_map
    try:
        return SnakeEnv(OWN_MAP, seed)
    finally:
        environment.load_map = original_loader


def q_values_for(table, features):
    return table.setdefault(state_key(features), [0.0, 0.0, 0.0])


def select_action(table, features, rng, epsilon):
    if rng.random() < epsilon:
        return rng.choice(ACTIONS)
    values = q_values_for(table, features)
    maximum = max(values)
    return rng.choice([action for action, value in enumerate(values) if value == maximum])


def train_episode(env, table, rng, epsilon, use_enhanced=True, on_step=None):
    feature_fn = enhanced_features if use_enhanced else basic_features
    view = env.view()
    total_steps = 0
    for _ in range(MAX_STEPS):
        state = feature_fn(view)
        action = select_action(table, state, rng, epsilon)
        next_view, reward, done = env.step(action)
        next_state = feature_fn(next_view)
        values = q_values_for(table, state)
        future = 0.0 if done else max(q_values_for(table, next_state))
        values[action] += ALPHA * (reward + GAMMA * future - values[action])
        total_steps += 1
        if on_step:
            on_step(next_view, reward, done, env.score)
        view = next_view
        if done:
            return env.score, total_steps
    return env.score, total_steps


def save_table(table, feature_mode="basic"):
    payload = {
        "schema_version": 1,
        "feature_mode": feature_mode,
        "features": ("basic_features" if feature_mode == "basic" else
                     "basic_features + 2-step danger + food-distance bucket"),
        "q_values": table,
    }
    TABLE_PATH.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                          encoding="utf-8")


def play_policy(map_name, seed, table=None, random_agent=False, use_enhanced=True,
                collect=False):
    env = make_env(map_name, seed)
    rng = random.Random(seed)
    feature_fn = enhanced_features if use_enhanced else basic_features
    path, deaths = [], Counter()
    for _ in range(MAX_STEPS):
        view = env.view()
        if random_agent:
            action = rng.choice(ACTIONS)
        else:
            features = feature_fn(view)
            values = (table or {}).get(state_key(features), (0.0, 0.0, 0.0))
            maximum = max(values)
            action = rng.choice([i for i, value in enumerate(values) if value == maximum])
        landing = next_cell(view, action)
        next_view, _, done = env.step(action)
        if collect:
            path.append(next_view.snake[0])
        if done:
            if env.food is not None and next_view.snake[0] != env.food:
                r, c = landing
                if not (0 <= r < view.height and 0 <= c < view.width):
                    reason = "mala"
                elif landing in view.walls:
                    reason = "siena"
                elif landing in view.snake[:-1]:
                    reason = "ķermenis"
                else:
                    reason = "riņķošana"
                deaths[reason] += 1
                deaths["vietas:" + str(landing[0]) + "," + str(landing[1])] += 1
            break
        if collect:
            path[-1] = next_view.snake[0]
    return env.score, path, deaths


def moving_average(values, window=100):
    out, running = [], 0.0
    for index, value in enumerate(values):
        running += value
        if index >= window:
            running -= values[index - window]
        out.append(running / min(index + 1, window))
    return out


def train_models(episodes, base_episodes):
    rng = random.Random(SEED)
    base_table = {}
    base_scores = []
    for episode in range(base_episodes):
        score, _ = train_episode(SnakeEnv("karte_1", 10000 + episode), base_table,
                                 rng, max(EPSILON_MIN, 1.0 - episode / max(1, base_episodes)),
                                 use_enhanced=False)
        base_scores.append(score)

    maps = OFFICIAL_MAPS + (OWN_MAP,)

    def train_multimap(use_enhanced, label):
        table, scores, snapshots = {}, [], {}
        rng = random.Random(SEED)
        for episode in range(episodes):
            map_name = maps[episode % len(maps)]
            env = make_env(map_name, 20000 + episode)
            epsilon = max(EPSILON_MIN, EPSILON_START * (EPSILON_DECAY ** episode))
            score, _ = train_episode(env, table, rng, epsilon,
                                     use_enhanced=use_enhanced)
            scores.append(score)
            if not use_enhanced and episode + 1 in (10, 100, 1000):
                _, path, _ = play_policy("karte_1", 30000 + episode, table,
                                         use_enhanced=False, collect=True)
                snapshots[str(episode + 1)] = path
            if (episode + 1) % 1000 == 0:
                print(f"{label}: {episode + 1}/{episodes} episodes; epsilon={epsilon:.3f}")
        return table, scores, snapshots

    multimap_table, multimap_scores, snapshots = train_multimap(False, "Multi-map Q")
    feature_table, feature_scores, _ = train_multimap(True, "Feature Q")
    return (base_table, base_scores, multimap_table, multimap_scores,
            feature_table, feature_scores, snapshots)


def evaluate(base_table, best_table, feature_table):
    rows = {}
    for map_name in OFFICIAL_MAPS + (OWN_MAP,):
        results = {}
        for label, table, use_enhanced in (
            ("Nejaušais", None, True),
            ("Q pamata", base_table, False),
            ("Q daudzkaršu", best_table, False),
            ("Q paplašinātais", feature_table, True),
        ):
            scores = [
                play_policy(map_name, SEED + game, table, label == "Nejaušais",
                            use_enhanced)[0]
                for game in range(20)
            ]
            results[label] = {"mean": statistics.mean(scores), "scores": scores}
        rows[map_name] = results

    deaths = {}
    heat = Counter()
    for map_name in OFFICIAL_MAPS + (OWN_MAP,):
        totals = Counter()
        for game in range(20):
            _, _, counts = play_policy(map_name, SEED + game, best_table)
            totals.update(counts)
        deaths[map_name] = {key: value for key, value in totals.items()
                            if not key.startswith("vietas:")}
        if map_name == "karte_3":
            heat = Counter({key[7:]: value for key, value in totals.items()
                            if key.startswith("vietas:")})
    return rows, deaths, heat


def svg_line_chart(base_scores, scores):
    width, height, left, top = 820, 330, 58, 24
    plot_w, plot_h = width - left - 20, height - top - 48
    avg_a, avg_b = moving_average(base_scores), moving_average(scores)
    peak = max(1, max(avg_a + avg_b, default=1))

    def polyline(values, color):
        if not values:
            return ""
        points = []
        stride = max(1, len(values) // 500)
        for index in range(0, len(values), stride):
            x = left + index / max(1, len(values) - 1) * plot_w
            y = top + plot_h - values[index] / peak * plot_h
            points.append(f"{x:.1f},{y:.1f}")
        return f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{" ".join(points)}"/>'

    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">
<rect width="100%" height="100%" fill="white"/><text x="{left}" y="16">Āboli (slīdošais vidējais, 100 spēles)</text>
<line x1="{left}" y1="{top + plot_h}" x2="{width - 20}" y2="{top + plot_h}" stroke="#555"/>
<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="#555"/>
{polyline(avg_a, "#df7b22")}{polyline(avg_b, "#2764b5")}
<text x="{left}" y="{height - 10}">Spēļu skaits (Q pamata: {len(base_scores)}, Q daudzkaršu: {len(scores)})</text>
<text x="{width - 225}" y="18" fill="#df7b22">Q pamata</text><text x="{width - 130}" y="18" fill="#2764b5">Q daudzkaršu</text></svg>'''


def svg_comparison(rows):
    maps = list(rows)
    labels = ("Nejaušais", "Q pamata", "Q daudzkaršu", "Q paplašinātais")
    colors = ("#999", "#df7b22", "#6a994e", "#2764b5")
    width, height = 900, 380
    chart_left, chart_top, chart_h = 64, 54, 250
    peak = max(1.0, max(data[label]["mean"] for data in rows.values() for label in labels))
    group_w = 190
    bars = []
    for mi, map_name in enumerate(maps):
        gx = chart_left + mi * group_w
        for i, label in enumerate(labels):
            value = rows[map_name][label]["mean"]
            bar_h = value / peak * chart_h
            x, y = gx + i * 32 + 3, chart_top + chart_h - bar_h
            bars.append(f'<rect x="{x}" y="{y:.1f}" width="24" height="{bar_h:.1f}" fill="{colors[i]}"/>'
                        f'<text x="{x + 12}" y="{y - 4:.1f}" text-anchor="middle" font-size="10">{value:.1f}</text>')
        bars.append(f'<text x="{gx + 53}" y="{chart_top + chart_h + 22}" font-size="12">{html.escape(map_name)}</text>')
    legend = "".join(f'<rect x="{64 + i * 205}" y="26" width="12" height="12" fill="{colors[i]}"/>'
                     f'<text x="{80 + i * 205}" y="37" font-size="11">{labels[i]}</text>'
                     for i in range(len(labels)))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
            f'<rect width="100%" height="100%" fill="white"/><text x="64" y="20">Vidēji apēstie āboli 20 spēlēs</text>'
            f'{legend}{"".join(bars)}</svg>')


def svg_deaths(deaths):
    reasons = ("siena", "mala", "ķermenis", "riņķošana")
    maps = list(deaths)
    colors = ("#bc4b51", "#e09f3e", "#6a994e", "#777")
    width, height = 820, 300
    rows_svg = []
    for row, map_name in enumerate(maps):
        y = 44 + row * 52
        rows_svg.append(f'<text x="12" y="{y + 17}" font-size="12">{html.escape(map_name)}</text>')
        x = 130
        for i, reason in enumerate(reasons):
            count = deaths[map_name].get(reason, 0)
            bar_w = count * 2.5
            rows_svg.append(f'<rect x="{x}" y="{y}" width="{bar_w}" height="22" fill="{colors[i]}"/>'
                            f'<text x="{x + bar_w + 4}" y="{y + 16}" font-size="10">{count}</text>')
            x += max(90, bar_w + 36)
    legend = "".join(f'<rect x="{12 + i * 110}" y="15" width="12" height="12" fill="{colors[i]}"/>'
                     f'<text x="{28 + i * 110}" y="26" font-size="11">{reason}</text>'
                     for i, reason in enumerate(reasons))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
            f'<rect width="100%" height="100%" fill="white"/>{legend}{"".join(rows_svg)}</svg>')


def load_map_file(path):
    rows = path.read_text(encoding="utf-8").split()
    walls = {(r, c) for r, line in enumerate(rows) for c, mark in enumerate(line) if mark == "#"}
    return rows, walls


def svg_heatmap():
    rows, walls = load_map_file(ROOT / "maps" / "karte_3.txt")
    heat = getattr(svg_heatmap, "heat", Counter())
    cell, offset = 24, 28
    width, height = len(rows[0]) * cell + offset * 2, len(rows) * cell + offset * 2
    shapes = []
    max_count = max(heat.values(), default=1)
    for r, line in enumerate(rows):
        for c, mark in enumerate(line):
            key = f"{r},{c}"
            intensity = heat.get(key, 0) / max_count
            fill = "#f4cccc" if intensity < 0.34 else "#ea9999" if intensity < 0.67 else "#cc0000"
            if mark == "#":
                fill = "#444"
            shapes.append(f'<rect x="{offset + c * cell}" y="{offset + r * cell}" width="{cell}" height="{cell}" fill="{fill}" stroke="#fff"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
            f'<rect width="100%" height="100%" fill="white"/>{"".join(shapes)}</svg>')


def svg_game(rows, path):
    cell, offset = 24, 28
    height, width = len(rows), len(rows[0])
    snake_cells = set(path)
    svg = []
    for r, line in enumerate(rows):
        for c, mark in enumerate(line):
            fill = "#444" if mark == "#" else "#67a86b" if (r, c) in snake_cells else "#f5f5f5"
            svg.append(f'<rect x="{offset + c * cell}" y="{offset + r * cell}" width="{cell}" height="{cell}" fill="{fill}" stroke="#ddd"/>')
    if path:
        fr, fc = path[-1]
        svg.append(f'<circle cx="{offset + (fc + .5) * cell}" cy="{offset + (fr + .5) * cell}" r="7" fill="#df3030"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width * cell + 2 * offset} {height * cell + 2 * offset}">'
            f'<rect width="100%" height="100%" fill="white"/>{"".join(svg)}</svg>')


def write_report(rows, deaths, heat, base_scores, scores, feature_scores, snapshots):
    REPORT_DIR.mkdir(exist_ok=True)
    svg_heatmap.heat = heat
    assets = {
        "learning.svg": svg_line_chart(base_scores, scores),
        "comparison.svg": svg_comparison(rows),
        "deaths.svg": svg_deaths(deaths),
        "heatmap.svg": svg_heatmap(),
    }
    for filename, content in assets.items():
        (REPORT_DIR / filename).write_text(content, encoding="utf-8")
    official_rows, _ = load_map_file(ROOT / "maps" / "karte_1.txt")
    images = []
    for episode in (10, 100, 1000):
        svg = svg_game(official_rows, snapshots.get(str(episode), []))
        filename = f"after_{episode}.svg"
        (REPORT_DIR / filename).write_text(svg, encoding="utf-8")
        marker = {10: "a", 100: "b", 1000: "c"}[episode]
        images.append(f'<figure><img src="{filename}" alt="Spēles laukums pēc {episode} spēlēm"><figcaption>2.{marker} attēls. Politika pēc {episode} Q-learning spēlēm.</figcaption></figure>')
    average = statistics.mean(rows[map_name]["Q daudzkaršu"]["mean"]
                              for map_name in OFFICIAL_MAPS)
    table_rows = "".join(
        f'<tr><td>{html.escape(map_name)}</td><td>{rows[map_name]["Nejaušais"]["mean"]:.2f}</td>'
        f'<td>{rows[map_name]["Q pamata"]["mean"]:.2f}</td>'
        f'<td>{rows[map_name]["Q daudzkaršu"]["mean"]:.2f}</td>'
        f'<td>{rows[map_name]["Q paplašinātais"]["mean"]:.2f}</td></tr>'
        for map_name in rows
    )
    wall_base = statistics.mean(rows[name]["Q pamata"]["mean"] for name in OFFICIAL_MAPS[1:])
    wall_multimap = statistics.mean(rows[name]["Q daudzkaršu"]["mean"] for name in OFFICIAL_MAPS[1:])
    experiment_averages = {
        label: statistics.mean(rows[name][label]["mean"] for name in OFFICIAL_MAPS)
        for label in ("Nejaušais", "Q pamata", "Q daudzkaršu", "Q paplašinātais")
    }
    death_text = "; ".join(
        f'{map_name}: ' + ", ".join(f'{reason} {count}' for reason, count in values.items())
        for map_name, values in deaths.items()
    )
    document = f'''<!doctype html><html lang="lv"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Daniels — čūskas Q-learning atskaite</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:980px;margin:2rem auto;padding:0 1rem;color:#222}}img{{max-width:100%;height:auto}}figure{{display:inline-block;vertical-align:top;margin:1rem;padding:.5rem;border:1px solid #ddd}}figure img{{max-width:380px}}table{{border-collapse:collapse}}td,th{{border:1px solid #aaa;padding:.4rem .8rem}}h2{{margin-top:2rem}}</style>
<h1>Čūska, kas mācās — Daniels</h1>
<p>Novērtēšana: katrai kartei 20 spēles ar sēklām 42–61. Abi daudzkaršu modeļi trenēti visās trīs oficiālajās kartēs un savā kartē; rezultātos sava karte uzrādīta atsevišķi.</p>
<h2>1. Mācīšanās līkne</h2><p>Apelsīnu līnija ir Q tabula, kas trenēta tikai atvērtajā kartē; zilā — pamata pazīmju tabula, kas trenēta četrās kartēs. Treniņā lietots samazināts ε un α=0.12, γ=0.90.</p><img src="learning.svg" alt="Mācīšanās līkne">
<h2>2. Pirms un pēc</h2><p>Attēli rāda aģenta izspēlēto trajektoriju pēc norādītā treniņa spēļu skaita; zaļā ir čūskas apmeklētā trase, sarkanais punkts — pēdējā galvas pozīcija.</p>{"".join(images)}
<h2>3. Salīdzinājums</h2><p>Tabulā dots vidējais apēsto ābolu skaits 20 spēlēs. Daudzkaršu Q tabula oficiālajās kartēs sasniedza vidēji {average:.2f} ābolus. Paplašinātās pazīmes (divu soļu briesmas un ābola attālums) tika izmēģinātas atsevišķi; tabulā redzams, vai tās palīdzēja.</p><table><thead><tr><th>Karte</th><th>Nejaušais</th><th>Q pamata</th><th>Q daudzkaršu</th><th>Q paplašinātais</th></tr></thead><tbody>{table_rows}</tbody></table><img src="comparison.svg" alt="Aģentu salīdzinājums">
<h2>4. Nāves iemesli</h2><p>Skaits apkopots 20 daudzkaršu aģenta spēlēs katrā kartē: {html.escape(death_text)}. Jo lielāks iemesla skaits, jo biežāk tas pārtrauca spēli.</p><img src="deaths.svg" alt="Nāves iemeslu salīdzinājums">
<h2>5. Nāves vietu siltumkarte</h2><p>Parādītas daudzkaršu aģenta nāves vietas kartē karte_3; tumšāks sarkanais nozīmē vairāk nāvju šajā šūnā, pelēkā — siena.</p><img src="heatmap.svg" alt="Nāves vietu siltumkarte">
<h2>Secinājumi</h2><p>Uz sienu kartēm Q pamata aģenta vidējais rezultāts ir {wall_base:.2f}, bet daudzkaršu apmācības — {wall_multimap:.2f} āboli. Paplašinātās pazīmes tika pārbaudītas, taču labākais modelis izvēlēts pēc mērītā turnīra rezultāta, nevis sarežģītāka stāvokļa apraksta. Q tabula izmanto lokālas pazīmes, nevis pilnu laukuma stāvokli, tādēļ vienādi novērojumi var slēpt dažādas situācijas.</p>
</html>'''
    (REPORT_DIR / "report.html").write_text(document, encoding="utf-8")
    readme = f'''# Daniels — čūska, kas mācās

Tabulas Q-learning aģents kopīgajam čūskas turnīram. Spēles vide un citu dalībnieku faili nav mainīti.

## Palaišana

No mapes `snake`:

```powershell
py -3 snake\\Daniels\\train.py
py -3 snake\\tournament.py
py -3 snake\\Daniels\\live.py
```

Treniņš ir reproducējams (`seed=42`); turnīra pārbaude izmanto sēklas 42–61. Pēc treniņa `q_table.json` satur apmācīto tabulu, bet `report\\report.html` — grafikus, rezultātus un secinājumus. Atvēršanai vajadzīga tikai pārlūkprogramma.

## Eksperimentu tabula

| Eksperiments | Pazīmes / apmācība | Vidēji āboli (3 turnīra kartes) |
|---|---|---:|
| Nejaušais atskaites punkts | nejauša darbība, 20 spēles katrā kartē | {experiment_averages["Nejaušais"]:.2f} |
| Q pamata | `basic_features`, treniņš tikai `karte_1`, α=0.12, γ=0.90 | {experiment_averages["Q pamata"]:.2f} |
| Q daudzkaršu | `basic_features`, ε samazināts no 1.00 līdz 0.03; treniņš četrās kartēs | {experiment_averages["Q daudzkaršu"]:.2f} |
| Q paplašinātais | `basic_features` + otrā soļa briesmas + ābola attālums; treniņš četrās kartēs | {experiment_averages["Q paplašinātais"]:.2f} |

### Secinājumi

1. Divu soļu briesmu un ābola attāluma pazīmes tika izmēģinātas; to ietekmi salīdzini ar Q daudzkaršu rezultātiem atskaitē.
2. Treniņš vairākās kartēs uzlaboja sienu karšu vidējo rezultātu no {wall_base:.2f} līdz {wall_multimap:.2f}; nāves iemesli ir HTML atskaitē.
3. Q-learning atrod politiku ar mēģinājumiem un atalgojumu; atšķirībā no BFS tas iepriekš neaprēķina ceļu līdz ābolam.

## Aizstāvēšanas atgādne

- α nosaka jaunā novērojuma svaru, γ — nākotnes atalgojuma svaru, r ir tūlītējais atalgojums, bet `max Q(s', a')` ir labākā nākamā darbība.
- ε=0 pārtrauc izpēti; ε=1 vienmēr izvēlas nejauši.
- Sienas palielina lokālo stāvokļu dažādību un var bloķēt īsāko ceļu.
- Pilna laukuma kodējumam ir ļoti daudz iespējamu stāvokļu, tādēļ tabula būtu reta un grūti apmācāma.
- BFS sistemātiski meklē ceļu zināmā kartē; Q-learning mācās darbību vērtības no mijiedarbības.
'''
    (HERE / "README.md").write_text(readme, encoding="utf-8")
    (HERE / "results.json").write_text(json.dumps({
        "evaluation": rows, "deaths": deaths, "training": {
            "base_episodes": len(base_scores), "multimap_episodes": len(scores),
            "feature_trial_episodes": len(feature_scores),
            "base_last_100_mean": statistics.mean(base_scores[-100:]),
            "multimap_last_100_mean": statistics.mean(scores[-100:]),
            "feature_trial_last_100_mean": statistics.mean(feature_scores[-100:]),
        }
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=12000,
                        help="katra daudzkaršu eksperimenta treniņa spēļu skaits")
    parser.add_argument("--base-episodes", type=int, default=3000,
                        help="bāzes aģenta treniņa spēļu skaits")
    args = parser.parse_args()
    if args.episodes < 1000 or args.base_episodes < 100:
        parser.error("vajag vismaz 1000 uzlabotā un 100 bāzes treniņa spēļu")
    (base_table, base_scores, best_table, scores, feature_table,
     feature_scores, snapshots) = train_models(args.episodes, args.base_episodes)
    save_table(best_table, "basic")
    rows, deaths, heat = evaluate(base_table, best_table, feature_table)
    write_report(rows, deaths, heat, base_scores, scores, feature_scores, snapshots)
    print(f"Q tabula saglabāta: {TABLE_PATH}")
    print(f"Atskaite saglabāta: {REPORT_DIR / 'report.html'}")


if __name__ == "__main__":
    main()
