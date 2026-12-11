"""Čūsku turnīrs: katrs aģents spēlē vienas un tās pašas spēles visās kartēs."""
import importlib.util
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from snake_env import ACTIONS, SEED, SnakeEnv, map_names

GAMES_PER_MAP = 20
MAX_STEPS = 5000
MOVE_LIMIT = 0.05  # sekundes vienam gājienam
EXTRA_MAPS = ("karte_4", "karte_5")  # pieejamas spēlei un treniņam, bet turnīrā netiek izmantotas


def tournament_maps():
    """Turnīra kartes: visas `maps/` kartes, izņemot EXTRA_MAPS."""
    return [name for name in map_names() if name not in EXTRA_MAPS]


def agent_paths():
    """Visi aģenti: snake/<mape>/agent.py un snake/<mape>/<mape>/agent.py."""
    return sorted(list(ROOT.glob("*/agent.py")) + list(ROOT.glob("*/*/agent.py")))


def load_agent(path, suffix=""):
    """Ielādē vienu aģentu. Atgriež (nosaukums, act). Katra ielāde ir atsevišķa moduļa kopija."""
    spec = importlib.util.spec_from_file_location(f"snake_{path.parent.name}{suffix}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return str(getattr(module, "AGENT_NAME", path.parent.name)), module.act


def load_agents():
    agents = []
    for path in agent_paths():
        try:
            agents.append(load_agent(path))
        except Exception as exc:
            print(f"[IZLAISTS] {path.parent.name}: {type(exc).__name__}: {exc}")
    return agents


def play(act, map_name, seed):
    """Izspēlē vienu spēli. Atgriež (āboli, kļūda vai None)."""
    env = SnakeEnv(map_name, seed)
    for _ in range(MAX_STEPS):
        started = time.perf_counter()
        try:
            action = act(env.view())
        except Exception as exc:
            return env.score, f"{type(exc).__name__}: {exc}"
        if time.perf_counter() - started > MOVE_LIMIT:
            return env.score, "pārsniegts laiks"
        if action not in ACTIONS:
            return env.score, f"nederīga darbība {action!r}"
        if env.step(action)[2]:
            break
    return env.score, None


def print_row(name, means, total, width):
    print(f"{name[:23]:<24}" + "".join(f"{m:>{width}.1f}" for m in means) + f"{total:>{width}.1f}", flush=True)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")  # vecāka konsole var nemācēt ā, ē, ķ
    maps, table = tournament_maps(), []
    width = max(10, max(len(m) for m in maps) + 2)
    header = f"{'Aģents':<24}" + "".join(f"{m:>{width}}" for m in maps) + f"{'Vidēji':>{width}}"
    agents = load_agents()
    print(f"{len(agents)} aģenti, {len(maps)} kartes, {GAMES_PER_MAP} spēles katrā kartē\n", flush=True)
    print(header, flush=True)
    for name, act in agents:
        means, errors = [], []
        for map_name in maps:
            results = [play(act, map_name, SEED + game) for game in range(GAMES_PER_MAP)]
            means.append(sum(score for score, _ in results) / GAMES_PER_MAP)
            errors += [error for _, error in results if error]
        total = sum(means) / len(means)
        table.append((total, name, means, errors))
        print_row(name, means, total, width)  # uzreiz, lai redz, ka turnīrs iet uz priekšu
    print(f"\nKopvērtējums\n{header}")
    for total, name, means, errors in sorted(table, key=lambda row: row[0], reverse=True):
        print_row(name, means, total, width)
        if errors:
            print(f"    kļūdas: {len(errors)}, pirmā: {errors[0]}")


if __name__ == "__main__":
    main()
