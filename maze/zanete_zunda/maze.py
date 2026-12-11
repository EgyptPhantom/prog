
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
from collections import deque
import time

MAPE = Path(__file__).resolve().parent
kartes = sorted(MAPE.rglob("*.txt"))

# Kartes nolasīšana
def nolasit_karti(fails):
    rindas = fails.read_text(encoding="utf-8").splitlines()

    if not rindas or any(len(r) != len(rindas[0]) for r in rindas):
        raise ValueError("Kartei jābūt taisnstūrveida!")

    if any(c not in "# AB" for r in rindas for c in r):
        raise ValueError("Kartē ir neatļauti simboli!")

    sakumi = []
    merki = []

    for y, rinda in enumerate(rindas):
        for x, simbols in enumerate(rinda):
            if simbols == "A":
                sakumi.append((x, y))
            elif simbols == "B":
                merki.append((x, y))

    if len(sakumi) != 1 or len(merki) != 1:
        raise ValueError("Kartē jābūt tieši vienam A un B!")

    return rindas, sakumi[0], merki[0]


# BFS un DFS algoritmi
def meklet_celu(karte, sakums, merkis, algoritms):
    laiks = time.perf_counter()

    rinda = deque([sakums])
    apmekleti = {sakums: None}
    izpetiti = 0

    while rinda:
        if algoritms == "BFS":
            pozicija = rinda.popleft()
        else:
            pozicija = rinda.pop()

        izpetiti += 1

        if pozicija == merkis:
            cels = []
            while pozicija is not None:
                cels.append(pozicija)
                pozicija = apmekleti[pozicija]

            cels.reverse()
            ilgums = (time.perf_counter() - laiks) * 1000
            return cels, ilgums, izpetiti

        x, y = pozicija

        for dx, dy in [(1, 0), (0, 1), (-1, 0), (0, -1)]:
            nx, ny = x + dx, y + dy

            if (
                0 <= ny < len(karte)
                and 0 <= nx < len(karte[0])
                and karte[ny][nx] != "#"
                and (nx, ny) not in apmekleti
            ):
                apmekleti[(nx, ny)] = pozicija
                rinda.append((nx, ny))

    ilgums = (time.perf_counter() - laiks) * 1000
    return [], ilgums, izpetiti


# Grafiskā saskarne
logs = tk.Tk()
logs.title("PAC-MAZE | Žanete Zunda")
logs.geometry("950x800")
logs.configure(bg="#10152a")

tk.Label(
    logs,
    text="PAC-MAZE",
    font=("Arial", 32, "bold"),
    fg="#ffdb42",
    bg="#10152a"
).pack(pady=15)

tk.Label(
    logs,
    text="Labirinta atrisināšana ar BFS un DFS",
    font=("Arial", 14),
    fg="white",
    bg="#10152a"
).pack()

vadiba = tk.Frame(logs, bg="#10152a")
vadiba.pack(pady=15)

kartes_izvele = ttk.Combobox(
    vadiba,
    values=[str(k.relative_to(MAPE)) for k in kartes],
    state="readonly",
    width=25
)
kartes_izvele.grid(row=0, column=0, padx=8)

if kartes:
    kartes_izvele.current(0)

algoritma_izvele = ttk.Combobox(
    vadiba,
    values=["BFS", "DFS"],
    state="readonly",
    width=8
)
algoritma_izvele.current(0)
algoritma_izvele.grid(row=0, column=1, padx=8)

audekls = tk.Canvas(
    logs,
    width=850,
    height=470,
    bg="#080b17",
    highlightthickness=0
)
audekls.pack(pady=10)

rezultati = tk.Label(
    logs,
    text="Izvēlies karti un algoritmu!",
    font=("Arial", 13),
    fg="white",
    bg="#10152a",
    justify="left"
)
rezultati.pack(pady=15)

izmers = 30
animacijas_id = None


# Labirinta zīmēšana
def zimet_karti(karte):
    global izmers

    audekls.delete("all")

    izmers = min(
        850 / len(karte[0]),
        470 / len(karte)
    )

    for y, rinda in enumerate(karte):
        for x, simbols in enumerate(rinda):
            x1 = x * izmers
            y1 = y * izmers
            x2 = x1 + izmers
            y2 = y1 + izmers

            if simbols == "#":
                audekls.create_rectangle(
                    x1, y1, x2, y2,
                    fill="#254bc5",
                    outline="#10152a"
                )

            elif simbols == "A":
                audekls.create_oval(
                    x1 + 4, y1 + 4,
                    x2 - 4, y2 - 4,
                    fill="#ffdb42",
                    outline=""
                )

            elif simbols == "B":
                audekls.create_oval(
                    x1 + 4, y1 + 4,
                    x2 - 4, y2 - 4,
                    fill="#ff5577",
                    outline=""
                )

            else:
                cx = x1 + izmers / 2
                cy = y1 + izmers / 2

                audekls.create_oval(
                    cx - 2, cy - 2,
                    cx + 2, cy + 2,
                    fill="#777777",
                    outline=""
                )


# Pac-Man animācija
def animet(cels, i=0):
    global animacijas_id

    if i >= len(cels):
        animacijas_id = None
        return

    x, y = cels[i]

    audekls.delete("pacman")

    x1 = x * izmers
    y1 = y * izmers

    audekls.create_rectangle(
        x1 + 2, y1 + 2,
        x1 + izmers - 2,
        y1 + izmers - 2,
        fill="#276749",
        outline=""
    )

    audekls.create_arc(
        x1 + 3, y1 + 3,
        x1 + izmers - 3,
        y1 + izmers - 3,
        start=30,
        extent=300,
        fill="#ffdb42",
        outline="",
        tags="pacman"
    )

    animacijas_id = logs.after(
        120, lambda: animet(cels, i + 1)
    )


# Labirinta atrisināšana un salīdzināšana
def atrisinat():
    global animacijas_id

    if animacijas_id is not None:
        logs.after_cancel(animacijas_id)
        animacijas_id = None

    if kartes_izvele.current() < 0:
        messagebox.showerror("Kļūda", "Nav atrasta neviena karte!")
        return

    try:
        fails = kartes[kartes_izvele.current()]
        karte, sakums, merkis = nolasit_karti(fails)
    except (ValueError, OSError) as kluda:
        messagebox.showerror("Kļūda", str(kluda))
        return

    zimet_karti(karte)

    bfs, bfs_laiks, bfs_skaits = meklet_celu(
        karte, sakums, merkis, "BFS"
    )

    dfs, dfs_laiks, dfs_skaits = meklet_celu(
        karte, sakums, merkis, "DFS"
    )

    if not bfs:
        rezultati.config(text="Ceļš līdz mērķim nav atrasts!")
        return

    teksts = (
        "ALGORITMU SALĪDZINĀJUMS\n\n"
        f"BFS: {len(bfs)-1} soļi | "
        f"{bfs_laiks:.4f} ms | "
        f"Izpētīti: {bfs_skaits}\n"
        f"DFS: {len(dfs)-1} soļi | "
        f"{dfs_laiks:.4f} ms | "
        f"Izpētīti: {dfs_skaits}\n\n"
        f"Soļu starpība: {abs(len(bfs)-len(dfs))}"
    )

    rezultati.config(text=teksts)

    if algoritma_izvele.get() == "BFS":
        animet(bfs)
    else:
        animet(dfs)


# Pogas
ttk.Button(
    vadiba,
    text="Atrast ceļu",
    command=atrisinat
).grid(row=0, column=2, padx=8)


def atjaunot_kartes():
    global kartes

    kartes = sorted(MAPE.rglob("*.txt"))

    kartes_izvele["values"] = [
        str(k.relative_to(MAPE)) for k in kartes
    ]

    if kartes:
        kartes_izvele.current(0)
    else:
        kartes_izvele.set("")


ttk.Button(
    vadiba,
    text="Atjaunot kartes",
    command=atjaunot_kartes
).grid(row=0, column=3, padx=8)

tk.Label(
    logs,
    text="Izstrādāja Žanete Zunda | Latvijas Universitāte",
    font=("Arial", 10),
    fg="#999999",
    bg="#10152a"
).pack(side="bottom", pady=10)

logs.mainloop()
