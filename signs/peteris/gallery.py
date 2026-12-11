"""Zīmju galerija: visas 43 klases, 16 treniņa attēli katrai + testa precizitāte pa klasēm.

    python signs/peteris/gallery.py     (pēc train.py) -> report/gallery.html
Attēli tiek ielādēti no signs/data/gtsrb/ ar relatīvu ceļu, tāpēc dati jābūt lejupielādētiem.
"""
import html
import json
import os

import numpy as np
import torch

from common import CLASS_NAMES, DATA_DIR, HERE, NUM_CLASSES, SEED, get_gtsrb_data, load_images, make_model, predict

PER_CLASS = 16


def main():
    best = json.loads((HERE / "results.json").read_text(encoding="utf-8"))["best"]
    cfg = best["cfg"]
    model = make_model(dropout=cfg.get("dropout", 0.0), batchnorm=cfg.get("batchnorm", False), size=best["size"])
    model.load_state_dict(torch.load(HERE / "best.pt"))
    train_df, test_df = get_gtsrb_data()
    y = torch.tensor(test_df["ClassId"].values)
    pred = predict(model, load_images(test_df, best["size"], cfg.get("roi", False))).argmax(1)
    rel = os.path.relpath(DATA_DIR, HERE / "report").replace("\\", "/")
    rng = np.random.RandomState(SEED)

    sections = []
    for c in range(NUM_CLASSES):
        sub = train_df[train_df["ClassId"] == c]
        pick = sub.iloc[rng.choice(len(sub), min(PER_CLASS, len(sub)), replace=False)]
        imgs = "".join(f'<img src="{rel}/{p}" loading="lazy">' for p in pick["Path"])
        mask = y == c
        acc = (pred[mask] == c).float().mean().item()
        sections.append(
            f'<section id="c{c}"><h3>{c}. {html.escape(CLASS_NAMES[c])}</h3>'
            f'<p>Treniņā {len(sub)} attēli · testā {int(mask.sum())} · testa precizitāte <b>{acc:.1%}</b></p>'
            f'<div class="g">{imgs}</div></section>')
    nav = " ".join(f'<a href="#c{c}">{c}</a>' for c in range(NUM_CLASSES))
    (HERE / "report" / "gallery.html").write_text(f"""<!DOCTYPE html><html lang="lv"><head><meta charset="utf-8">
<title>GTSRB zīmju galerija</title><style>
body{{font-family:sans-serif;max-width:1100px;margin:auto;padding:1em}}
.g{{display:flex;flex-wrap:wrap;gap:4px}}.g img{{width:64px;height:64px;object-fit:contain;background:#eee}}
nav a{{margin-right:6px}}section{{margin-bottom:1.2em}}h3,p{{margin:.3em 0}}</style></head><body>
<h1>GTSRB: visas 43 zīmes</h1><nav>{nav}</nav>{''.join(sections)}</body></html>""", encoding="utf-8")
    print("Galerija:", HERE / "report" / "gallery.html")


if __name__ == "__main__":
    main()
