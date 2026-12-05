"""Advent of Code 2026 - Jour 04

https://adventofcode.com/2026/day/4
"""

from pathlib import Path

DAY_DIR = Path(__file__).parent


def parse(raw: str) -> list[str]:
    """Nettoie et découpe le fichier d'entrée."""
    return raw.strip().splitlines()


def verifier_complexite(lines):
    count = 0
    for l in lines:
        le = len(l)
        s = set(l)
        s.discard("?")
        count = count + pow(le, len(s))
    return count

# def is_inculde(part, barcode):
#     # Verifie si "ra" est dans "rararar" : True
#     # Verifie si "ra" est dans "rar??ar" : True
#     for i in range(len(barcode)):
#         c = barcode[i]
#         if c == "?":
#             pass
#         elif c == part[i%len(part)]:
#             pass
#         else:
#             return False
#     return True

def fill(line, i):
    min_version = ["?"] * i
    for j in range(len(line)):
        c = line[j]
        if min_version[j%i] == c:
            pass
        elif min_version[j%i] == "?":
            min_version[j%i] = c
        elif c == "?":
            pass
        else:
            return False

    return "".join(min_version)
    

def verifier(line):
    for i in range(1, len(line)):
        filled = fill(line, i)
        if filled == False:
            continue
        return i
    return len(line)

def part1(raw: str):
    """Résout la partie 1 et retourne le résultat."""
    lines = parse(raw)
    print(verifier_complexite(lines))
    count = 0
    for line in lines:
        count += verifier(line)
    return count


def part2(raw: str):
    """Résout la partie 2 et retourne le résultat."""
    lines = parse(raw)
    line = "".join(lines)
    return verifier(line)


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
