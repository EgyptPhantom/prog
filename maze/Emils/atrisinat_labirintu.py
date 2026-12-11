"""Atrod īsāko ceļu no A līdz B teksta labirintā.

# - siena, atstarpe - ejams lauciņš, A - sākums, B - mērķis.
"""

from collections import deque
from pathlib import Path
import argparse


MAPE = Path(__file__).resolve().parent


def nolasit_labirintu(cels):
    """Nolasa labirintu, saglabājot atstarpes katras rindas beigās."""
    rindas = Path(cels).read_text(encoding="utf-8").splitlines()
    if not rindas or len({len(rinda) for rinda in rindas}) != 1:
        raise ValueError("Labirintam jābūt taisnstūrveida un netukšam.")
    if "".join(rindas).count("A") != 1 or "".join(rindas).count("B") != 1:
        raise ValueError("Labirintā jābūt tieši vienam A un vienam B.")
    return rindas


def atrast_simbolu(labirints, simbols):
    for y, rinda in enumerate(labirints):
        x = rinda.find(simbols)
        if x != -1:
            return (y, x)
    raise ValueError(f"Nav atrasts simbols {simbols}.")


def isakais_cels(labirints):
    """BFS atrod īsāko ceļu. Atgriež pozīciju sarakstu no A līdz B."""
    sakums = atrast_simbolu(labirints, "A")
    merkis = atrast_simbolu(labirints, "B")

    rinda = deque([sakums])
    ieprieksejais = {sakums: None}
    virzieni = [(0, 1), (1, 0), (0, -1), (-1, 0)]

    while rinda:
        y, x = rinda.popleft()
        if (y, x) == merkis:
            break

        for dy, dx in virzieni:
            ny, nx = y + dy, x + dx
            if not (0 <= ny < len(labirints) and 0 <= nx < len(labirints[0])):
                continue
            if labirints[ny][nx] == "#" or (ny, nx) in ieprieksejais:
                continue
            ieprieksejais[(ny, nx)] = (y, x)
            rinda.append((ny, nx))

    if merkis not in ieprieksejais:
        return None

    cels = []
    pozicija = merkis
    while pozicija is not None:
        cels.append(pozicija)
        pozicija = ieprieksejais[pozicija]
    cels.reverse()
    return cels


def iezimet_celu(labirints, cels):
    """Ceļu atzīmē ar punktiem; A un B paliek nemainīgi."""
    atbilde = [list(rinda) for rinda in labirints]
    if cels is not None:
        for y, x in cels[1:-1]:
            atbilde[y][x] = "."
    return "\n".join("".join(rinda) for rinda in atbilde) + "\n"


def atrisinat_failu(fails):
    labirints = nolasit_labirintu(fails)
    cels = isakais_cels(labirints)
    if cels is None:
        print(f"{Path(fails).name}: ceļš no A līdz B nav atrasts.")
        return False

    rezultats = Path(fails).with_name(Path(fails).stem + "_atrisinats.txt")
    rezultats.write_text(iezimet_celu(labirints, cels), encoding="utf-8")
    print(f"{Path(fails).name}: īsākais ceļš = {len(cels) - 1} soļi.")
    print(f"Rezultāts saglabāts: {rezultats.name}\n")
    print(iezimet_celu(labirints, cels))
    return True


def main():
    parser = argparse.ArgumentParser(description="Labirintu risinātājs no A līdz B")
    parser.add_argument("faili", nargs="*", type=Path,
                        help="labirinta .txt failu ceļi (bez argumentiem risina abus)")
    args = parser.parse_args()
    faili = args.faili or sorted(MAPE.glob("maze_*.txt"))
    faili = [f for f in faili if not f.stem.endswith("_atrisinats")]

    if not faili:
        parser.error("Nav atrasts neviens labirinta fails.")

    viss_atrasts = True
    for fails in faili:
        if not atrisinat_failu(fails):
            viss_atrasts = False
    if not viss_atrasts:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
