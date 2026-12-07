"""Point d'entrée CLI pour l'application Advent of Code."""

from __future__ import annotations

import argparse
import os
import sys

from .ai import get_ai_provider
from .config import day_dir, get_default_year, get_session, load_env, save_env
from .downloader import DownloadError, download_input
from .examples import ExampleExtractionError, load_or_extract_examples
from .puzzle import PuzzleError, get_puzzle
from .runner import RunError, run_day, run_example_tests
from .scaffold import scaffold_day


def _valid_day(value: str) -> int:
    try:
        day = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Le jour doit être un entier entre 1 et 25.") from exc
    if not 1 <= day <= 25:
        raise argparse.ArgumentTypeError("Le jour doit être compris entre 1 et 25.")
    return day


def _format_examples_summary(data: dict) -> str:
    n1 = len(data.get("part1") or [])
    n2 = len(data.get("part2") or [])
    return f"Étape 1 : {n1}, Étape 2 : {n2}"


def _cmd_init(args: argparse.Namespace) -> int:
    year = args.year
    day = args.day
    folder = day_dir(year, day)

    created = scaffold_day(year, day, force=args.force)
    sol_path, sol_created = created["solution"]
    ex_path, ex_created = created["example"]

    print(f"Dossier : {folder}")
    print(f"  - {sol_path.name} : {'créé' if sol_created else 'déjà existant (conservé)'}")
    print(f"  - {ex_path.name} : {'créé' if ex_created else 'déjà existant'}")

    input_path = folder / "input.txt"
    had_error = False
    if not args.no_download:
        try:
            already = input_path.exists() and input_path.stat().st_size > 0 and not args.force
            download_input(year, day, input_path, force=args.force)
            status = "déjà téléchargé" if already else "téléchargé"
            print(f"  - {input_path.name} : {status}")
        except DownloadError as exc:
            print(f"\n[!] Téléchargement de l'input impossible :\n{exc}", file=sys.stderr)
            had_error = True

        if not args.no_sujet:
            sujet_path = folder / "sujet.md"
            sujet_ok = False
            try:
                _, nb_parts, cached = get_puzzle(
                    year,
                    day,
                    sujet_path,
                    translate=not args.no_translate,
                    force=args.force,
                )
                sujet_ok = True
                label = "déjà complet" if cached else f"récupéré et traduit ({nb_parts}/2 étape{'s' if nb_parts > 1 else ''})"
                if args.no_translate and not cached:
                    label = f"récupéré en anglais ({nb_parts}/2 étape{'s' if nb_parts > 1 else ''})"
                print(f"  - {sujet_path.name} : {label}")
            except PuzzleError as exc:
                print(f"\n[!] Sujet non récupéré : {exc}", file=sys.stderr)

            if sujet_ok and not args.no_examples:
                examples_path = folder / "examples.json"
                try:
                    print("  - Extraction des exemples...", flush=True)
                    data, ex_cached = load_or_extract_examples(
                        sujet_path=sujet_path,
                        examples_path=examples_path,
                        input_path=input_path,
                        example_txt_path=ex_path,
                        force=args.force,
                    )
                    tag = "depuis le cache" if ex_cached else "extraits"
                    print(f"  - {examples_path.name} : {tag} ({_format_examples_summary(data)})")
                except ExampleExtractionError as exc:
                    print(f"\n[!] Exemples non extraits : {exc}", file=sys.stderr)

    if had_error:
        return 1

    year_flag = f" -y {year}" if year != get_default_year() else ""
    print(f"\nPrêt ! Édite {sol_path} puis :")
    print(f"  ./aoc test {day}{year_flag}   # tester sur les exemples extraits")
    print(f"  ./aoc run {day}{year_flag}    # calculer sur input.txt")
    return 0


def _cmd_sujet(args: argparse.Namespace) -> int:
    folder = day_dir(args.year, args.day)
    filename = "sujet_en.md" if args.no_translate else "sujet.md"
    sujet_path = folder / filename
    try:
        doc, nb_parts, cached = get_puzzle(
            args.year,
            args.day,
            sujet_path,
            translate=not args.no_translate,
            force=args.force,
        )
    except PuzzleError as exc:
        print(f"[!] {exc}", file=sys.stderr)
        return 1

    if not args.no_print:
        print(doc)

    status = "depuis le cache" if cached else f"enregistré ({nb_parts}/2 étape{'s' if nb_parts > 1 else ''})"
    print(f"Sujet {status} : {sujet_path}")

    if not args.no_examples and not args.no_translate:
        examples_path = folder / "examples.json"
        input_path = folder / "input.txt"
        ex_txt = folder / "example.txt"
        try:
            data, ex_cached = load_or_extract_examples(
                sujet_path=sujet_path,
                examples_path=examples_path,
                input_path=input_path,
                example_txt_path=ex_txt,
                force=args.force,
            )
            if not ex_cached:
                print(f"Exemples mis à jour ({_format_examples_summary(data)}) : {examples_path}")
        except ExampleExtractionError as exc:
            print(f"[!] Exemples non mis à jour : {exc}", file=sys.stderr)

    return 0


def _ensure_sujet_and_examples(
    year: int,
    day: int,
    force: bool = False,
    model: str | None = None,
    provider: str | None = None,
) -> tuple[dict, bool]:
    folder = day_dir(year, day)
    sujet_path = folder / "sujet.md"
    examples_path = folder / "examples.json"
    input_path = folder / "input.txt"
    ex_txt = folder / "example.txt"

    if not sujet_path.exists():
        print(f"Récupération du sujet ({year} jour {day:02d})...", flush=True)
        get_puzzle(year, day, sujet_path, translate=True, force=False)

    needs_extract = force or not examples_path.exists()
    if not needs_extract:
        # Vérifie aussi si l'Étape 2 vient d'apparaître dans sujet.md
        try:
            import json
            from .puzzle import PART2_MARKER

            cached = json.loads(examples_path.read_text(encoding="utf-8"))
            if PART2_MARKER in sujet_path.read_text(encoding="utf-8") and not (
                cached.get("has_part2") or cached.get("part2")
            ):
                needs_extract = True
        except Exception:
            needs_extract = True

    if needs_extract:
        print("Extraction des exemples depuis le sujet...", flush=True)

    return load_or_extract_examples(
        sujet_path=sujet_path,
        examples_path=examples_path,
        input_path=input_path,
        example_txt_path=ex_txt,
        force=force,
        model=model,
        provider=provider,
    )


def _cmd_test(args: argparse.Namespace) -> int:
    try:
        data, _ = _ensure_sujet_and_examples(
            args.year,
            args.day,
            force=args.force,
            model=args.model,
            provider=args.provider,
        )
        ok = run_example_tests(
            args.year,
            args.day,
            data,
            part=args.part,
            verbose=args.verbose,
        )
    except (PuzzleError, ExampleExtractionError, RunError) as exc:
        print(f"[!] {exc}", file=sys.stderr)
        return 1
    return 0 if ok else 1


def _cmd_examples(args: argparse.Namespace) -> int:
    try:
        data, cached = _ensure_sujet_and_examples(
            args.year,
            args.day,
            force=args.force,
            model=args.model,
            provider=args.provider,
        )
    except (PuzzleError, ExampleExtractionError) as exc:
        print(f"[!] {exc}", file=sys.stderr)
        return 1

    examples_path = day_dir(args.year, args.day) / "examples.json"
    source = "cache" if cached else "extrait"
    print(f"=== Exemples {args.year} Jour {args.day:02d} ({source}) ===")
    for p in (1, 2):
        cases = data.get(f"part{p}") or []
        print(f"\nPartie {p} ({len(cases)} exemple{'s' if len(cases) > 1 else ''}) :")
        if not cases:
            print("  (aucun)")
        for idx, case in enumerate(cases, start=1):
            inp = case["input"].replace("\n", "\\n")
            if len(inp) > 65:
                inp = inp[:62] + "..."
            print(f"  {idx}. [{case['name']}]  input='{inp}'  =>  attendu={case['expected']}")
    print(f"\nFichier : {examples_path}")
    return 0


def _cmd_download(args: argparse.Namespace) -> int:
    input_path = day_dir(args.year, args.day) / "input.txt"
    try:
        download_input(args.year, args.day, input_path, force=args.force)
    except DownloadError as exc:
        print(f"[!] {exc}", file=sys.stderr)
        return 1
    print(f"Input téléchargé : {input_path}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        run_day(args.year, args.day, part=args.part, example=args.example)
    except RunError as exc:
        print(f"[!] {exc}", file=sys.stderr)
        return 1
    return 0


def _cmd_config(args: argparse.Namespace) -> int:
    updates: dict[str, str] = {}
    if args.session:
        token = args.session.strip()
        if token.startswith("session="):
            token = token[len("session="):]
        updates["AOC_SESSION"] = token
    if args.year:
        updates["AOC_YEAR"] = str(args.year)
    if args.provider:
        updates["AOC_AI_PROVIDER"] = args.provider
    if args.model is not None:
        updates["AOC_AI_MODEL"] = args.model.strip()

    if updates:
        save_env(updates)
        print("Configuration enregistrée dans .env.")

    session = get_session()
    masked = f"{session[:6]}...{session[-4:]}" if session and len(session) > 12 else ("défini" if session else "non défini")
    ai_model = os.environ.get("AOC_AI_MODEL") or load_env().get("AOC_AI_MODEL") or "(défaut)"
    print(f"  AOC_SESSION     : {masked}")
    print(f"  AOC_YEAR        : {get_default_year()}")
    print(f"  AOC_AI_PROVIDER : {get_ai_provider()}")
    print(f"  AOC_AI_MODEL    : {ai_model}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    default_year = get_default_year()

    parser = argparse.ArgumentParser(
        prog="./aoc",
        description="CLI Advent of Code : télécharge l'input, traduit le sujet, extrait les exemples (via agy) et teste/exécute la solution.",
        epilog=(
            "Raccourci : `./aoc 3` est équivalent à `./aoc init 3`.\n"
            "Exemples :\n"
            "  ./aoc config <cookie_session>\n"
            "  ./aoc 3\n"
            "  ./aoc test 3\n"
            "  ./aoc run 3\n"
            "  ./aoc sujet 3"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", aliases=["i"], help="Crée le script du jour, télécharge l'input, traduit le sujet et extrait les exemples")
    p_init.add_argument("day", type=_valid_day, help="Numéro du jour (1-25)")
    p_init.add_argument("-y", "--year", type=int, default=default_year, help=f"Année (défaut: {default_year})")
    p_init.add_argument("-f", "--force", action="store_true", help="Écrase solution.py, re-télécharge input.txt, sujet.md et examples.json")
    p_init.add_argument("--no-download", action="store_true", help="Ne télécharge pas input.txt ni le sujet")
    p_init.add_argument("--no-sujet", action="store_true", help="Ne récupère pas le sujet")
    p_init.add_argument("--no-examples", action="store_true", help="N'extrait pas les exemples via agy")
    p_init.add_argument("--no-translate", action="store_true", help="Garde le sujet en anglais sans traduire")
    p_init.set_defaults(func=_cmd_init)

    # test
    p_test = sub.add_parser("test", aliases=["t"], help="Extrait les exemples du sujet et teste part1/part2 dessus")
    p_test.add_argument("day", type=_valid_day, help="Numéro du jour (1-25)")
    p_test.add_argument("-y", "--year", type=int, default=default_year, help=f"Année (défaut: {default_year})")
    p_test.add_argument("-p", "--part", type=int, choices=[1, 2], help="Teste uniquement la partie 1 ou 2")
    p_test.add_argument("-f", "--force", action="store_true", help="Ré-extrait les exemples avant de tester")
    p_test.add_argument("-v", "--verbose", action="store_true", help="Affiche aussi les print() des tests réussis")
    p_test.add_argument("--provider", choices=["agy", "openrouter"], help="Backend IA (défaut: agy)")
    p_test.add_argument("--model", help="Modèle IA à utiliser pour l'extraction")
    p_test.set_defaults(func=_cmd_test)

    # examples
    p_ex = sub.add_parser("examples", aliases=["ex"], help="Extrait et affiche les exemples du sujet (examples.json)")
    p_ex.add_argument("day", type=_valid_day, help="Numéro du jour (1-25)")
    p_ex.add_argument("-y", "--year", type=int, default=default_year, help=f"Année (défaut: {default_year})")
    p_ex.add_argument("-f", "--force", action="store_true", help="Force la ré-extraction")
    p_ex.add_argument("--provider", choices=["agy", "openrouter"], help="Backend IA (défaut: agy)")
    p_ex.add_argument("--model", help="Modèle IA à utiliser pour l'extraction")
    p_ex.set_defaults(func=_cmd_examples)

    # sujet
    p_sujet = sub.add_parser(
        "sujet",
        aliases=["s", "puzzle"],
        help="Récupère et traduit automatiquement le sujet en français (Étapes 1 et 2)",
    )
    p_sujet.add_argument("day", type=_valid_day, help="Numéro du jour (1-25)")
    p_sujet.add_argument("-y", "--year", type=int, default=default_year, help=f"Année (défaut: {default_year})")
    p_sujet.add_argument("-f", "--force", action="store_true", help="Force la récupération et la retraduction")
    p_sujet.add_argument("--no-translate", action="store_true", help="Affiche le sujet original en anglais")
    p_sujet.add_argument("--no-examples", action="store_true", help="Ne met pas à jour examples.json")
    p_sujet.add_argument("--no-print", action="store_true", help="Enregistre le fichier sans l'afficher dans le terminal")
    p_sujet.set_defaults(func=_cmd_sujet)

    # run
    p_run = sub.add_parser("run", aliases=["r"], help="Exécute la solution du jour et affiche les résultats")
    p_run.add_argument("day", type=_valid_day, help="Numéro du jour (1-25)")
    p_run.add_argument("-y", "--year", type=int, default=default_year, help=f"Année (défaut: {default_year})")
    p_run.add_argument("-p", "--part", type=int, choices=[1, 2], help="Exécute uniquement la partie 1 ou 2")
    p_run.add_argument("-e", "--example", action="store_true", help="Utilise example.txt au lieu de input.txt")
    p_run.set_defaults(func=_cmd_run)

    # download
    p_dl = sub.add_parser("download", aliases=["dl"], help="Télécharge uniquement input.txt")
    p_dl.add_argument("day", type=_valid_day, help="Numéro du jour (1-25)")
    p_dl.add_argument("-y", "--year", type=int, default=default_year, help=f"Année (défaut: {default_year})")
    p_dl.add_argument("-f", "--force", action="store_true", help="Re-télécharge même si le fichier existe")
    p_dl.set_defaults(func=_cmd_download)

    # config
    p_cfg = sub.add_parser("config", aliases=["cfg"], help="Configure le cookie de session, l'année par défaut et le backend IA")
    p_cfg.add_argument("session", nargs="?", help="Valeur du cookie 'session' de adventofcode.com")
    p_cfg.add_argument("-y", "--year", type=int, help="Définit l'année par défaut (AOC_YEAR)")
    p_cfg.add_argument("--provider", choices=["agy", "openrouter"], help="Backend IA par défaut (AOC_AI_PROVIDER, défaut: agy)")
    p_cfg.add_argument("--model", help="Définit le modèle IA pour l'extraction (AOC_AI_MODEL)")
    p_cfg.set_defaults(func=_cmd_config)

    return parser


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    # Raccourci ergonomique : `./aoc 3` -> `./aoc init 3`
    if argv and argv[0].isdigit():
        argv.insert(0, "init")

    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)
