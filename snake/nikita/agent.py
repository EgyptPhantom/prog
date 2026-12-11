"""Turnīra aģents: izvēlas darbību ar lielāko Q vērtību no iemācītās tabulas q_table.json.

Importējot treniņš nesākas. Aģentā nav ceļa meklēšanas: pazīmes (qlearn.full/hungry_features) tikai apraksta
apkārtni, un lēmumu pieņem Q tabula, kas iemācīta ar Q-learning (train.py).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
from nikita_qlearn import HungerTracker, QTable  # noqa: E402

AGENT_NAME = "Nikita Q-learning"
_table = None
_tracker = HungerTracker()


def _load():
    global _table
    if _table is None:
        _table = QTable.load(HERE / "q_table.json")
    return _table


def act(view):
    table = _load()
    return table.best_action(table.features(view, _tracker.update(view)))
