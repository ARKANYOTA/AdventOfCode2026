"""Advent of Code 2026 - Jour 05

https://adventofcode.com/2026/day/5
"""

from pathlib import Path

DAY_DIR = Path(__file__).parent


def parse(raw: str) -> list[str]:
    """Nettoie et découpe le fichier d'entrée."""
    return raw.strip().splitlines()


import itertools
import re

def apply(nb, btn):
    basic_match = re.fullmatch(r"[0-9]", btn)
    if basic_match:
        if nb == 0:
            return int(btn)
        return int(str(nb) + btn)

    product_divide_match = re.fullmatch(r"(\*|/)[0-9]", btn)
    if product_divide_match:
        product = btn[0]
        btn_nb = btn[1]
        if product == "/":
            return int(nb // int(btn_nb))
        if product == "*":
            return int(nb * int(btn_nb))
        raise ValueError("Euh bizare l'ambiance")

    if btn == "oct":
        return int(oct(nb)[2:])
    if btn == "bksp":
        new_value = str(nb)[:-1]
        if new_value == "":
            return 0
        return int(new_value)

    nb_1 = btn[0]
    nb_2 = btn[3]
    if not(btn[1] == "-" and btn[2] == ">"):
        raise ValueError("Bizare l'ambiance 2")

    return int(str(nb).replace(nb_1, nb_2))
        





def part1(raw: str):
    """Résout la partie 1 et retourne le résultat."""
    lines = parse(raw)
    if len(lines) != 1:
        print("Trop de lignes")
        return None
    buttons = list(map(lambda x: x[1:-1], lines[0].split(" ")))
    print(buttons)

    # buttons.append("")

    # for i in itertools.product(buttons, repeat=3):
    #     print(i)
    nombres = set([0])
    for i in range(3):
        print(i, nombres)
        for nb in nombres.copy():
            for btn in buttons:
                nombres.add(apply(nb, btn))

    print(nombres)
    return sum(nombres)
    # TODO: implémenter la logique de la partie 1
    _ = lines
    return None


def part2(raw: str):
    """Résout la partie 2 et retourne le résultat."""
    lines = parse(raw)
    if len(lines) != 1:
        print("Trop de lignes")
        return None
    buttons = list(map(lambda x: x[1:-1], lines[0].split(" ")))
    print(buttons)

    # buttons.append("")

    # for i in itertools.product(buttons, repeat=3):
    #     print(i)
    nombres = set([0])
    added_element = True
    while added_element:
        added_element = False
        for nb in nombres.copy():
            for btn in buttons:
                new_nb = apply(nb, btn)
                if len(str(new_nb)) > 4:
                    continue
                if new_nb in nombres:
                    continue
                nombres.add(new_nb)
                added_element = True


    print(nombres)
    return sum(nombres)
    # TODO: implémenter la logique de la partie 1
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
