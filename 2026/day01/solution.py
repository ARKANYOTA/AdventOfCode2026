"""Advent of Code 2026 - Jour 01

https://adventofcode.com/2026/day/1
"""

from pathlib import Path

DAY_DIR = Path(__file__).parent


def parse(raw: str) -> list[str]:
    """Nettoie et découpe le fichier d'entrée."""
    return raw.strip().splitlines()


def part1(raw: str):
    """Résout la partie 1 et retourne le résultat."""
    lines = parse(raw)
    count = {}
    for n in lines:
        if int(n) in count.keys():
            count[int(n)] += 1
        else:
            count[int(n)] = 1
    count_s = sorted(count.items(), key = lambda x: x[1], reverse = True)
    print(count_s)
    return count_s[0][0] * count_s[1][0] * count_s[2][0]


def part2(raw: str):
    lines = parse(raw)
    count = {}
    for n in lines:
        if int(n) in count.keys():
            count[int(n)] += 1
        else:
            count[int(n)] = 1
    count_s = sorted(count.items(), key = lambda x: x[1], reverse = False)
    print(count_s)
    return count_s[0][0] * count_s[1][0] * count_s[2][0]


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
