"""Advent of Code 2026 - Jour 04

https://adventofcode.com/2026/day/4
"""

from pathlib import Path

DAY_DIR = Path(__file__).parent


def parse(raw: str) -> list[str]:
    """Nettoie et découpe le fichier d'entrée."""
    return raw.strip().splitlines()


def part1(raw: str):
    """Résout la partie 1 et retourne le résultat."""
    lines = parse(raw)
    # TODO: implémenter la logique de la partie 1
    _ = lines
    return None


def part2(raw: str):
    """Résout la partie 2 et retourne le résultat."""
    lines = parse(raw)
    # TODO: implémenter la logique de la partie 2
    _ = lines
    return None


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
