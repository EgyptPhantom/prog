"""Turnīra aģents: izvēlas gājienu pēc iemācītās Q tabulas (q_table.json blakus).

Importējot treniņš nesākas; tabula tiek nolasīta pirmajā gājienā.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gundars_qlearn import QAgent, load_json, state_key  # noqa: E402

AGENT_NAME = "Gundars Q-learning"
TABLE = Path(__file__).resolve().with_name("q_table.json")
_agent = None


def act(view) -> int:
    global _agent
    if _agent is None:
        _agent = QAgent.from_json(load_json(TABLE))
    return _agent.greedy(state_key(_agent.features(view)))
