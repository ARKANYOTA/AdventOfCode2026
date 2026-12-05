"""Advent of Code 2026 - Jour 02

https://adventofcode.com/2026/day/2
"""

from pathlib import Path

DAY_DIR = Path(__file__).parent


def parse(raw: str) -> list[str]:
    """Nettoie et découpe le fichier d'entrée."""
    return raw.strip().splitlines()


def part1(raw: str):

    """Résout la partie 1 et retourne le résultat."""
    lines = parse(raw)
    if len(lines) != 1:
        return "Only one line required"
    line = lines[0]
    current = 0
    path = "roygbvroygbv"
    dist = 0
    for c in line:
        ind = path[current+1:].index(c) + 1
        dist += ind
        current += ind
        current %= 6
    return dist


def part2(raw: str):
    """Résout la partie 2 et retourne le résultat."""
    lines = parse(raw)
    if len(lines) != 1:
        return "Only one line required"
    line = lines[0]
    counts = {c:0 for c in "roygbv"}
    for c in line:
        counts[c] += 1
    for remaing_letter in list(counts.keys()):
        if counts[remaing_letter] == 0:
            del counts[remaing_letter]
    
    print(counts, "All need to be > 0")

    current_letter = line[0]
    current = 0
    path = "roygbvroygbv"
    for i in range(len(counts.keys())):
        print(counts, current_letter, current)
        current += counts[current_letter]*6
        del counts[current_letter]
        max_letter = ""
        max_letter_dist = 0
        for remaing_letter in counts.keys():
            ind = path[path.index(current_letter)+1:].index(remaing_letter) + 1
            if ind > max_letter_dist:
                max_letter_dist = ind
                max_letter = remaing_letter
        print(counts, current_letter, current, max_letter, max_letter_dist)
        if max_letter == "":
            return current
        current_letter = max_letter
        current += max_letter_dist
        counts[current_letter] -= 1
    return current

        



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
