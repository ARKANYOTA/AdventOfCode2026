"""Advent of Code 2026 - Jour 03

https://adventofcode.com/2026/day/3
"""

from pathlib import Path

DAY_DIR = Path(__file__).parent


def parse(raw: str) -> list[str]:
    """Nettoie et découpe le fichier d'entrée."""
    return raw.strip().splitlines()


def get_value(lines, x, y):
    if not(0 <= y < len(lines) and 0 <= x < len(lines[y])):
        return None
    return lines[x][y] == "#"


def part1(raw: str):
    """Résout la partie 1 et retourne le résultat."""
    lines = parse(raw)
    # TODO: implémenter la logique de la partie 1
    X, Y = len(lines), len(lines[0])
    counts = 0
    for x in range(X-1):
        for y in range(Y-1):
            start = get_value(lines, x, y)
            if not start:
                continue

            cube_size = 1
            while cube_size >= 1:
                # Si c'est un None, c'est fini
                # Si c'est un False, on passe a l'étape suivante
                # Si c'est un True on test les 3 coins restant
                value = get_value(lines, x+cube_size, y+cube_size)
                if value is None:
                    cube_size = 0
                    break
                if not value:
                    cube_size += 1
                    continue
                if get_value(lines, x+cube_size, y) and get_value(lines, x, y+cube_size):
                    counts += 1
                cube_size += 1

    return counts


from itertools import product
def part2(raw: str):
    """Résout la partie 2 et retourne le résultat."""
    lines = parse(raw)
    for i in lines:
        print(i)

    X, Y = len(lines[0]), len(lines)
    counts = 0
    for x in range(X-1):
        for y in range(Y-1):
            start = get_value(lines, x, y)
            if not start:
                continue

            for dx, dy in product(range(1, X - x+1), range(0, Y - y+1)):
                # Si c'est un None, c'est fini
                # Si c'est un False, on passe a l'étape suivante
                # Si c'est un True on test les 3 coins restant
                if get_value(lines, x+dx, y+dy) and get_value(lines, x+dx-dy, y+dy+dx) and get_value(lines, x-dy, y+dx):
                    counts += 1
                    print(x+dx, y+dy, x+dx-dy, y+dy+dx, x-dy, y+dx)

    return counts



if __name__ == "__main__":
    import sys

    use_example = "--example" in sys.argv or "-e" in sys.argv
    filename = "example.txt" if use_example else "input.txt"
    input_path = DAY_DIR / filename

    if not input_path.exists():
        print(f"Fichier introuvable : {input_path}")
        sys.exit(1)

    data = input_path.read_text(encoding="utf-8")
    print(f"Partie 1 : {part1(data)}")
    print(f"Partie 2 : {part2(data)}")
