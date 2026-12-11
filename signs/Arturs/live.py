"""Grafiskā vide: ātrs treniņš tiešraidē (~1–2 min).

    python live.py

Logā redzama treniņa loss līkne (atjaunojas pa partijām), validācijas loss un precizitāte
(pēc katras epohas), epohas numurs un 16 validācijas zīmes ar modeļa minējumu un pārliecību
(zaļš rāmītis — pareizi, sarkans — kļūda).

Ātrs paraugs: katrs 8. treniņa attēls (train_df.iloc[::8]) un katrs 4. validācijas attēls, 10 epohas.
Testa kopu te nelieto, un šie skaitļi eksperimentu tabulā netiek likti.
"""
import queue
import threading
import time
import tkinter as tk

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
from PIL import Image, ImageTk  # noqa: E402

from common import (CACHE_DIR, CLASS_NAMES, MODELS, Normalizer, fit, get_splits,  # noqa: E402
                    load_images, predict_proba, set_seed)

EPOCHS = 10
SIZE = 32
GRID = 4                      # 4×4 = 16 validācijas zīmes
TILE = 84


def subset_images(df_full, step, name):
    """Katrs `step`-tais attēls. Ja train.py jau izveidoja kešu, ņem no tā (ātri), citādi nolasa tikai vajadzīgos."""
    cache = CACHE_DIR / f"{name}_{SIZE}_roi.npz"
    if cache.exists():
        x = np.load(cache)["x"]
        if len(x) == len(df_full):
            return x[::step]
    return load_images(df_full.iloc[::step], SIZE, roi=True)


class Trainer(threading.Thread):
    """Trenē fonā un sūta notikumus uz logu caur rindu."""

    def __init__(self, events):
        super().__init__(daemon=True)
        self.events = events
        self.stopped = False

    def run(self):
        try:
            self.events.put(("status", "Nolasa attēlus…"))
            train_df, val_df, _ = get_splits()
            tr = train_df.iloc[::8]
            va = val_df.iloc[::4]
            x_tr = subset_images(train_df, 8, "train")
            x_va = subset_images(val_df, 4, "val")
            norm = Normalizer(x_tr)
            y_tr, y_va = torch.tensor(tr["ClassId"].values), torch.tensor(va["ClassId"].values)
            # 16 zīmes no dažādām klasēm (seed 42)
            rng = np.random.default_rng(42)
            classes = rng.choice(np.unique(y_va.numpy()), GRID * GRID, replace=False)
            show = [int(rng.choice(np.flatnonzero(y_va.numpy() == c))) for c in classes]
            self.events.put(("samples", [x_va[i] for i in show], [int(y_va[i]) for i in show]))
            self.events.put(("status", f"Trenē: {len(tr)} treniņa un {len(va)} validācijas attēli"))

            set_seed()
            model = MODELS["better"](SIZE)
            xt, xv = norm(x_tr), norm(x_va)
            xs = xv[show]

            def on_batch(epoch, i, n, loss):
                self.events.put(("batch", epoch - 1 + i / n, loss))

            def on_epoch(hist):
                probs = predict_proba(model, xs)
                model.train()
                self.events.put(("epoch", hist[-1], probs.numpy()))

            fit(model, xt, y_tr, xv, y_va, epochs=EPOCHS, lr=2e-3, batch=64, aug=True,
                on_batch=on_batch, on_epoch=on_epoch, stop=lambda: self.stopped)
            self.events.put(("done", None))
        except Exception as exc:                     # parāda kļūdu logā, nevis klusi apstājas
            self.events.put(("status", f"Kļūda: {type(exc).__name__}: {exc}"))


class App:
    def __init__(self, root):
        self.root = root
        root.title("Ceļa zīmju atpazīšana — treniņš tiešraidē")
        root.configure(bg="#eef1f5")
        self.events = queue.Queue()
        self.batch_x, self.batch_loss = [], []
        self.hist = []
        self.started = time.perf_counter()
        self.finished = None
        self.status = tk.StringVar(value="Startē…")
        self.info = tk.StringVar(value="")

        tk.Label(root, textvariable=self.status, bg="#eef1f5", font=("Segoe UI", 11, "bold")).pack(
            anchor="w", padx=10, pady=(8, 0))
        tk.Label(root, textvariable=self.info, bg="#eef1f5", font=("Consolas", 10)).pack(anchor="w", padx=10)
        body = tk.Frame(root, bg="#eef1f5")
        body.pack(padx=10, pady=8)

        self.fig = Figure(figsize=(6.4, 6.2), dpi=90)
        self.ax_loss = self.fig.add_subplot(211)
        self.ax_acc = self.fig.add_subplot(212)
        self.canvas = FigureCanvasTkAgg(self.fig, master=body)
        self.canvas.get_tk_widget().pack(side="left")

        grid = tk.Frame(body, bg="#eef1f5")
        grid.pack(side="left", padx=(12, 0))
        tk.Label(grid, text="Validācijas zīmes: minējums un pārliecība", bg="#eef1f5",
                 font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=GRID, pady=(0, 4))
        self.tiles = []
        for k in range(GRID * GRID):
            frame = tk.Frame(grid, bg="#cbd5e1", padx=3, pady=3)
            frame.grid(row=1 + k // GRID, column=k % GRID, padx=3, pady=3)
            img = tk.Label(frame, bg="white")
            img.pack()
            text = tk.Label(frame, text="", width=16, height=3, font=("Segoe UI", 8), bg="white", wraplength=112)
            text.pack(fill="x")
            self.tiles.append((frame, img, text))
        self.photos = []
        self.draw_curves()

        root.protocol("WM_DELETE_WINDOW", self.close)
        self.trainer = Trainer(self.events)
        self.trainer.start()
        self.poll()

    def close(self):
        self.trainer.stopped = True
        self.root.destroy()

    # ------------------------------------------------------------ notikumi
    def poll(self):
        changed = False
        try:
            while True:
                kind, *data = self.events.get_nowait()
                changed = True
                if kind == "status":
                    self.status.set(data[0])
                elif kind == "samples":
                    self.set_samples(*data)
                elif kind == "batch":
                    self.batch_x.append(data[0])
                    self.batch_loss.append(data[1])
                elif kind == "epoch":
                    self.hist.append(data[0])
                    self.show_predictions(data[1])
                elif kind == "done":
                    self.finished = time.perf_counter() - self.started
                    best = max(self.hist, key=lambda h: h["val_acc"])
                    self.status.set(f"Gatavs {self.finished:.0f} s. Labākā validācijas precizitāte "
                                    f"{best['val_acc']:.1%} ({best['epoch']}. epohā)")
        except queue.Empty:
            pass
        if changed:
            self.draw_curves()
        elapsed = self.finished or (time.perf_counter() - self.started)
        epoch = self.hist[-1]["epoch"] if self.hist else 0
        part = f"{self.batch_x[-1]:.1f}" if self.batch_x else "0"
        self.info.set(f"Epoha {epoch}/{EPOCHS} (progress {part})   laiks {elapsed:.0f} s")
        self.root.after(150, self.poll)

    # ------------------------------------------------------------ zīmēšana
    def draw_curves(self):
        a1, a2 = self.ax_loss, self.ax_acc
        a1.clear()
        a2.clear()
        if self.batch_loss:
            w = 10
            smooth = np.convolve(self.batch_loss, np.ones(w) / w, mode="valid") if len(self.batch_loss) >= w \
                else np.array(self.batch_loss)
            a1.plot(self.batch_x, self.batch_loss, color="#cbd5e1", lw=0.8, label="treniņš (partija)")
            a1.plot(self.batch_x[len(self.batch_x) - len(smooth):], smooth, color="#2563eb", lw=1.5,
                    label="treniņš (vidēji 10)")
        if self.hist:
            ep = [h["epoch"] for h in self.hist]
            a1.plot(ep, [h["val_loss"] for h in self.hist], "o-", color="#dc2626", label="validācija")
            a2.plot(ep, [h["val_acc"] * 100 for h in self.hist], "o-", color="#dc2626", label="validācija")
            a2.plot(ep, [h["train_acc"] * 100 for h in self.hist], "o--", color="#2563eb", label="treniņš")
            for x, h in zip(ep, self.hist):
                a2.annotate(f"{h['val_acc']:.1%}", (x, h["val_acc"] * 100), xytext=(0, 6),
                            textcoords="offset points", ha="center", fontsize=7)
        a1.set(title="Loss", xlabel="epoha", xlim=(0, EPOCHS))
        a1.set_yscale("log")
        a2.set(title="Precizitāte, %", xlabel="epoha", xlim=(0, EPOCHS + 0.5), ylim=(0, 108))
        for a in (a1, a2):
            a.grid(alpha=0.3)
            if a.lines:
                a.legend(fontsize=7, loc="best")
        self.fig.tight_layout()
        self.canvas.draw_idle()

    def set_samples(self, images, labels):
        self.labels = labels
        self.photos = []
        for (frame, img, text), arr in zip(self.tiles, images):
            photo = ImageTk.PhotoImage(Image.fromarray(arr).resize((TILE, TILE), Image.BILINEAR))
            self.photos.append(photo)
            img.config(image=photo)
            text.config(text="…")

    def show_predictions(self, probs):
        for (frame, img, text), p, label in zip(self.tiles, probs, self.labels):
            top = np.argsort(p)[::-1][:2]
            ok = top[0] == label
            frame.config(bg="#16a34a" if ok else "#dc2626")
            line = f"{CLASS_NAMES[top[0]]}: {p[top[0]]:.0%}"
            if not ok:
                line += f"\n(īstā: {CLASS_NAMES[label]})"
            text.config(text=line, fg="#14532d" if ok else "#991b1b")


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
