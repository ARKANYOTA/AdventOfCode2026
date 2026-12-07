"""Extraction automatique des cas de test d'exemple depuis le sujet via l'IA."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .ai import AIError, call_agy, call_openrouter, get_ai_provider
from .puzzle import PART2_MARKER

EXAMPLES_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "part1": {
            "type": "array",
            "description": "Liste des exemples complets pour la Partie 1 (entrée exacte + réponse finale attendue).",
            "items": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Court libellé descriptif de l'exemple (ex: 'Exemple principal' ou 'obbvb').",
                    },
                    "input": {
                        "type": "string",
                        "description": "Entrée exacte telle qu'elle serait passée à part1(raw), avec les retours à la ligne exacts.",
                    },
                    "expected": {
                        "type": "string",
                        "description": "Résultat final exact attendu pour cet exemple (sans backticks ni unité, ex: '186276').",
                    },
                },
                "required": ["name", "input", "expected"],
                "additionalProperties": False,
            },
        },
        "part2": {
            "type": "array",
            "description": "Liste des exemples complets pour la Partie 2 (vide si la Partie 2 n'est pas dans le sujet).",
            "items": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "Court libellé descriptif de l'exemple.",
                    },
                    "input": {
                        "type": "string",
                        "description": "Entrée exacte telle qu'elle serait passée à part2(raw), avec les retours à la ligne exacts.",
                    },
                    "expected": {
                        "type": "string",
                        "description": "Résultat final exact attendu pour cet exemple (sans backticks ni unité).",
                    },
                },
                "required": ["name", "input", "expected"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["part1", "part2"],
    "additionalProperties": False,
}


class ExampleExtractionError(RuntimeError):
    """Erreur lors de l'extraction IA des exemples du sujet."""


def _build_input_hint(input_path: Path | None) -> str:
    if input_path is None or not input_path.exists():
        return ""
    raw = input_path.read_text(encoding="utf-8")
    if not raw.strip():
        return ""
    lines = raw.splitlines()[:5]
    preview = "\n".join(line[:120] + ("..." if len(line) > 120 else "") for line in lines)
    return (
        "\n\nPour référence, voici les premières lignes du vrai fichier `input.txt` "
        "(utilise ce format pour distinguer une vraie entrée d'un schéma explicatif) :\n"
        f"```\n{preview}\n```"
    )


def _build_prompt(sujet_text: str, input_hint: str) -> str:
    return (
        "Tu es un extracteur de tests pour Advent of Code.\n"
        "RÈGLES STRICTES :\n"
        "- N'utilise AUCUN outil et ne lis/modifie AUCUN fichier : tout le contenu nécessaire est fourni ci-dessous.\n"
        "- Extrais TOUS les cas de test d'exemple présents dans l'énoncé qui donnent à la fois une entrée valide "
        "et la réponse finale attendue pour la Partie 1 (`part1`) et, si présente, la Partie 2 (`part2`).\n"
        "- Ne prends PAS les schémas/illustrations intermédiaires ou diagrammes explicatifs comme entrées : "
        "chaque `input` doit correspondre exactement au format du fichier d'entrée du puzzle.\n"
        "- Conserve exactement les retours à la ligne et espaces significatifs dans `input` (pas de backticks autour).\n"
        "- Si la Partie 2 réutilise le même exemple que la Partie 1 (ex: 'dans la liste d'exemples ci-dessus'), "
        "recopie cette même entrée complète dans `part2` avec la réponse attendue de la Partie 2.\n"
        "- Si la Partie 2 n'est pas encore présente dans l'énoncé, retourne une liste vide `[]` pour `part2`.\n"
        "- `expected` doit contenir uniquement la valeur finale attendue en chaîne de caractères (ex: `\"186276\"`, pas de texte autour).\n"
        f"{input_hint}\n\n"
        "Voici l'énoncé complet du puzzle :\n"
        "================ DÉBUT DU SUJET ================\n"
        f"{sujet_text}\n"
        "================= FIN DU SUJET =================\n"
    )


def extract_examples(
    sujet_text: str,
    input_path: Path | None = None,
    model: str | None = None,
    provider: str | None = None,
) -> dict[str, Any]:
    """Extrait les exemples via `agy` (par défaut) ou OpenRouter (si demandé)."""
    chosen = (provider or get_ai_provider()).lower()
    prompt = _build_prompt(sujet_text, _build_input_hint(input_path))

    try:
        if chosen == "openrouter":
            structured = call_openrouter(
                prompt,
                json_schema=EXAMPLES_SCHEMA,
                schema_name="aoc_examples",
                model=model,
            )
        else:
            structured = call_agy(
                prompt,
                json_schema=EXAMPLES_SCHEMA,
                model=model,
            )
    except AIError as exc:
        raise ExampleExtractionError(str(exc)) from exc

    return {
        "part1": _normalize_cases(structured.get("part1", [])),
        "part2": _normalize_cases(structured.get("part2", [])),
        "has_part2": PART2_MARKER in sujet_text,
    }


def _normalize_cases(cases: Any) -> list[dict[str, str]]:
    if not isinstance(cases, list):
        return []
    normalized: list[dict[str, str]] = []
    for idx, item in enumerate(cases, start=1):
        if not isinstance(item, dict):
            continue
        raw_input = item.get("input")
        expected = item.get("expected")
        if raw_input is None or expected is None:
            continue
        name = str(item.get("name") or f"Exemple {idx}").strip()
        normalized.append(
            {
                "name": name,
                "input": str(raw_input),
                "expected": str(expected).strip(),
            }
        )
    return normalized


def load_or_extract_examples(
    sujet_path: Path,
    examples_path: Path,
    input_path: Path | None = None,
    example_txt_path: Path | None = None,
    force: bool = False,
    model: str | None = None,
    provider: str | None = None,
) -> tuple[dict[str, Any], bool]:
    """Charge `examples.json` depuis le cache ou l'extrait via l'IA.

    Si `sujet.md` contient désormais l'Étape 2 alors que `examples.json` avait été
    généré uniquement avec l'Étape 1, ré-extrait automatiquement.
    Retourne `(data, depuis_cache)`.
    """
    if not sujet_path.exists():
        raise ExampleExtractionError(
            f"Sujet introuvable : {sujet_path}\n"
            "Récupère d'abord le sujet avec `./aoc sujet <jour>`."
        )

    sujet_text = sujet_path.read_text(encoding="utf-8")
    sujet_has_part2 = PART2_MARKER in sujet_text

    if examples_path.exists() and not force:
        try:
            cached = json.loads(examples_path.read_text(encoding="utf-8"))
            if isinstance(cached, dict) and "part1" in cached and "part2" in cached:
                cached_has_part2 = bool(cached.get("has_part2")) or bool(cached.get("part2"))
                if not sujet_has_part2 or cached_has_part2:
                    return cached, True
        except json.JSONDecodeError:
            pass

    data = extract_examples(
        sujet_text,
        input_path=input_path,
        model=model,
        provider=provider,
    )
    examples_path.parent.mkdir(parents=True, exist_ok=True)
    examples_path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # Pré-remplit example.txt avec le premier exemple de la Partie 1 s'il est vide
    if example_txt_path is not None and data["part1"]:
        if not example_txt_path.exists() or not example_txt_path.read_text(encoding="utf-8").strip():
            example_txt_path.write_text(data["part1"][0]["input"].rstrip("\n") + "\n", encoding="utf-8")

    return data, False
