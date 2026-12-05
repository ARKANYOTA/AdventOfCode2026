"""Génération de la structure de fichiers et du script solution.py pour un jour."""

from __future__ import annotations

from pathlib import Path

from .config import day_dir

SOLUTION_TEMPLATE = '''"""Advent of Code {year} - Jour {day:02d}

https://adventofcode.com/{year}/day/{day}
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
        print(f"Fichier introuvable : {{input_path}}")
        sys.exit(1)

    data = input_path.read_text(encoding="utf-8")
    print(f"Partie 1 : {{part1(data)}}")
    print(f"Partie 2 : {{part2(data)}}")
'''


def scaffold_day(year: int, day: int, force: bool = False) -> dict[str, tuple[Path, bool]]:
    """Crée le dossier du jour, solution.py et example.txt.

    Retourne un dictionnaire {nom: (chemin, créé_ou_écrasé)}.
    """
    folder = day_dir(year, day)
    folder.mkdir(parents=True, exist_ok=True)

    results: dict[str, tuple[Path, bool]] = {}

    solution_path = folder / "solution.py"
    if force or not solution_path.exists():
        solution_path.write_text(
            SOLUTION_TEMPLATE.format(year=year, day=day),
            encoding="utf-8",
        )
        results["solution"] = (solution_path, True)
    else:
        results["solution"] = (solution_path, False)

    example_path = folder / "example.txt"
    if not example_path.exists():
        example_path.write_text("", encoding="utf-8")
        results["example"] = (example_path, True)
    else:
        results["example"] = (example_path, False)

    return results
