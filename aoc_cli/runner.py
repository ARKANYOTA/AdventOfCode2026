"""Exécution des scripts de solution et tests automatiques sur les exemples."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from .config import day_dir


class RunError(RuntimeError):
    """Erreur lors de l'exécution d'une solution."""


def _use_color() -> bool:
    return sys.stdout.isatty()


def _c(code: str, text: str) -> str:
    if not _use_color():
        return text
    return f"\033[{code}m{text}\033[0m"


def _load_solution_module(solution_path: Path):
    spec = importlib.util.spec_from_file_location("aoc_solution", solution_path)
    if spec is None or spec.loader is None:
        raise RunError(f"Impossible de charger {solution_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["aoc_solution"] = module
    spec.loader.exec_module(module)
    return module


def run_day(year: int, day: int, part: int | None = None, example: bool = False) -> None:
    """Exécute part1 et/ou part2 pour le jour demandé et affiche les résultats."""
    folder = day_dir(year, day)
    solution_path = folder / "solution.py"
    if not solution_path.exists():
        raise RunError(
            f"Script introuvable : {solution_path}\n"
            f"Initialise le jour d'abord avec : ./aoc {day} -y {year}"
        )

    input_filename = "example.txt" if example else "input.txt"
    input_path = folder / input_filename
    if not input_path.exists():
        raise RunError(
            f"Fichier d'entrée introuvable : {input_path}\n"
            + (
                "Colle l'exemple de l'énoncé dans example.txt ou lance `./aoc test <jour>`."
                if example
                else f"Télécharge l'input avec : ./aoc download {day} -y {year}"
            )
        )

    raw_data = input_path.read_text(encoding="utf-8")
    if not raw_data.strip():
        raise RunError(f"Le fichier {input_path} est vide.")

    module = _load_solution_module(solution_path)
    parts_to_run = [part] if part in (1, 2) else [1, 2]

    mode = "EXEMPLE" if example else "INPUT"
    print(f"=== Advent of Code {year} - Jour {day:02d} ({mode}) ===")

    for p in parts_to_run:
        fn_name = f"part{p}"
        fn = getattr(module, fn_name, None)
        if fn is None:
            print(f"Partie {p} : fonction `{fn_name}` introuvable")
            continue

        start = time.perf_counter()
        result = fn(raw_data)
        elapsed_ms = (time.perf_counter() - start) * 1000
        print(f"Partie {p} : {result}  ({elapsed_ms:.2f} ms)")


def _preview_input(raw: str, max_len: int = 60) -> str:
    single = raw.replace("\n", "\\n")
    if len(single) > max_len:
        return single[: max_len - 3] + "..."
    return single


def run_example_tests(
    year: int,
    day: int,
    examples_data: dict[str, Any],
    part: int | None = None,
    verbose: bool = False,
) -> bool:
    """Exécute `part1` et/ou `part2` sur chaque exemple extrait et compare au résultat attendu.

    Retourne True si tous les tests exécutés réussissent, False sinon.
    """
    folder = day_dir(year, day)
    solution_path = folder / "solution.py"
    if not solution_path.exists():
        raise RunError(
            f"Script introuvable : {solution_path}\n"
            f"Initialise le jour d'abord avec : ./aoc {day} -y {year}"
        )

    module = _load_solution_module(solution_path)
    parts_to_run = [part] if part in (1, 2) else [1, 2]

    print(f"=== Tests d'exemples — Advent of Code {year} - Jour {day:02d} ===")

    total = 0
    passed = 0
    failed = 0
    skipped = 0

    for p in parts_to_run:
        key = f"part{p}"
        cases = examples_data.get(key) or []
        print(f"\n-- Partie {p} --")

        if not cases:
            if p == 2 and not examples_data.get("has_part2"):
                print(_c("2", "  (Aucun exemple : Étape 2 non encore présente dans sujet.md)"))
            else:
                print(_c("2", "  (Aucun exemple extrait pour cette partie)"))
            continue

        fn = getattr(module, key, None)
        if fn is None:
            print(_c("31", f"  [!] Fonction `{key}` introuvable dans solution.py"))
            failed += len(cases)
            total += len(cases)
            continue

        for idx, case in enumerate(cases, start=1):
            total += 1
            name = case.get("name") or f"Exemple {idx}"
            raw_input = str(case.get("input", ""))
            expected = str(case.get("expected", "")).strip()

            buf = io.StringIO()
            start = time.perf_counter()
            err_tb: str | None = None
            actual: Any = None
            try:
                with contextlib.redirect_stdout(buf):
                    actual = fn(raw_input)
            except Exception:
                err_tb = traceback.format_exc()
            elapsed_ms = (time.perf_counter() - start) * 1000
            captured = buf.getvalue().rstrip()

            if err_tb is not None:
                failed += 1
                print(f"  {_c('31', '✗ ERREUR')} [{name}]  ({elapsed_ms:.2f} ms)")
                print(f"      entrée   : {_preview_input(raw_input)}")
                print(f"      attendu  : {expected}")
                for line in err_tb.strip().splitlines()[-4:]:
                    print(f"      {_c('31', line)}")
                if captured:
                    print(f"      stdout   : {captured}")
                continue

            if actual is None:
                skipped += 1
                print(
                    f"  {_c('33', '○ SKIP')}   [{name}]  retourne None "
                    f"(attendu : {expected})  ({elapsed_ms:.2f} ms)"
                )
                continue

            actual_str = str(actual).strip()
            if actual_str == expected:
                passed += 1
                print(
                    f"  {_c('32', '✓ OK')}     [{name}]  = {actual_str}  "
                    f"{_c('2', f'({elapsed_ms:.2f} ms)')}"
                )
                if verbose and captured:
                    for line in captured.splitlines():
                        print(f"      {_c('2', '| ' + line)}")
            else:
                failed += 1
                print(
                    f"  {_c('31', '✗ ÉCHEC')}  [{name}]  "
                    f"obtenu {_c('31', actual_str)} != attendu {_c('32', expected)}  "
                    f"{_c('2', f'({elapsed_ms:.2f} ms)')}"
                )
                print(f"      entrée   : {_preview_input(raw_input)}")
                if captured:
                    for line in captured.splitlines():
                        print(f"      {_c('2', '| ' + line)}")

    print()
    if total == 0:
        print(_c("33", "Aucun cas de test à exécuter."))
        return False

    summary = f"Résultat : {passed}/{total} réussi{'s' if passed > 1 else ''}"
    if skipped:
        summary += f", {skipped} ignoré{'s' if skipped > 1 else ''} (None)"
    if failed:
        summary += f", {failed} échec{'s' if failed > 1 else ''}"

    color = "32" if failed == 0 and skipped == 0 else ("33" if failed == 0 else "31")
    print(_c(color, summary))
    return failed == 0 and skipped == 0
