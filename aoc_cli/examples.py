"""Extraction automatique des cas de test d'exemple depuis le sujet via l'IA."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .config import load_env
from .puzzle import PART2_MARKER

DEFAULT_OPENROUTER_MODEL = "google/gemini-2.5-flash-lite"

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


def _get_env_value(key: str) -> str | None:
    val = os.environ.get(key) or load_env().get(key)
    return val.strip() if val and val.strip() else None


def get_ai_provider() -> str:
    """Retourne le provider IA configuré ('auto', 'openrouter' ou 'agy')."""
    provider = (_get_env_value("AOC_AI_PROVIDER") or "auto").lower()
    return provider if provider in ("auto", "openrouter", "agy") else "auto"


def _get_ai_model() -> str | None:
    return _get_env_value("AOC_AI_MODEL")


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


def _delete_agy_conversation(conversation_id: str | None) -> bool:
    """Supprime la conversation temporaire agy via ConversationService si disponible."""
    if not conversation_id:
        return False
    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS")
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN")
    if not ls_addr or not csrf:
        return False

    url = f"http://{ls_addr}/product.v1.ConversationService/DeleteConversation"
    body = json.dumps({"conversationId": conversation_id}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5):
            return True
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def extract_examples_with_openrouter(
    sujet_text: str,
    input_path: Path | None = None,
    model: str | None = None,
    timeout_seconds: int = 60,
) -> dict[str, Any]:
    """Appelle OpenRouter en mode stateless (aucune session `/resume` créée)."""
    api_key = _get_env_value("OPENROUTER_API_KEY")
    if not api_key:
        raise ExampleExtractionError("Variable `OPENROUTER_API_KEY` absente.")

    selected_model = model or _get_ai_model() or DEFAULT_OPENROUTER_MODEL
    prompt = _build_prompt(sujet_text, _build_input_hint(input_path))

    payload = {
        "model": selected_model,
        "temperature": 0,
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "aoc_examples",
                "strict": True,
                "schema": EXAMPLES_SCHEMA,
            },
        },
    }
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "X-Title": "AdventOfCode CLI",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        raise ExampleExtractionError(f"Erreur HTTP {exc.code} OpenRouter : {detail}") from exc
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as exc:
        raise ExampleExtractionError(f"Échec de l'appel OpenRouter : {exc}") from exc

    choices = body.get("choices") or []
    if not choices:
        raise ExampleExtractionError(f"Réponse OpenRouter vide : {body}")

    content = choices[0].get("message", {}).get("content", "")
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    content = str(content).strip()
    if content.startswith("```"):
        content = content.strip("`").lstrip("json").strip()

    try:
        structured = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ExampleExtractionError(f"JSON invalide reçu d'OpenRouter : {content[:300]}") from exc

    return {
        "part1": _normalize_cases(structured.get("part1", [])),
        "part2": _normalize_cases(structured.get("part2", [])),
        "has_part2": PART2_MARKER in sujet_text,
    }


def extract_examples_with_agy(
    sujet_text: str,
    input_path: Path | None = None,
    model: str | None = None,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Appelle `agy -p` avec `--json-schema` et nettoie la session si l'API locale est disponible."""
    agy_bin = shutil.which("agy")
    if not agy_bin:
        raise ExampleExtractionError(
            "La commande `agy` est introuvable dans le PATH. "
            "Installe Antigravity CLI (`agy`) ou configure `OPENROUTER_API_KEY`."
        )

    prompt = _build_prompt(sujet_text, _build_input_hint(input_path))
    cmd = [
        agy_bin,
        "-p",
        prompt,
        "--disable-slash-commands",
        "--output-format",
        "json",
        "--json-schema",
        json.dumps(EXAMPLES_SCHEMA, ensure_ascii=False),
        "--effort",
        "low",
        "--print-timeout",
        f"{timeout_seconds}s",
    ]

    selected_model = model or _get_ai_model()
    if selected_model:
        cmd.extend(["--model", selected_model])

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds + 15,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ExampleExtractionError("Délai dépassé lors de l'appel à `agy`.") from exc
    except OSError as exc:
        raise ExampleExtractionError(f"Impossible de lancer `agy` : {exc}") from exc

    raw_stdout = proc.stdout.strip()
    envelope: dict[str, Any] = {}
    if raw_stdout:
        try:
            parsed = json.loads(raw_stdout)
            if isinstance(parsed, dict):
                envelope = parsed
        except json.JSONDecodeError:
            pass

    # Supprime immédiatement la conversation temporaire si l'API locale est joignable
    conv_id = envelope.get("conversation_id")
    if isinstance(conv_id, str) and conv_id:
        _delete_agy_conversation(conv_id)

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise ExampleExtractionError(f"`agy` a échoué (code {proc.returncode}) : {detail}")

    if not envelope:
        raise ExampleExtractionError(
            f"Réponse JSON invalide reçue de `agy` : {raw_stdout[:300]}"
        )

    if envelope.get("status") != "SUCCESS":
        raise ExampleExtractionError(
            f"`agy` a retourné le statut {envelope.get('status')!r} : {envelope.get('response', '')}"
        )

    structured = envelope.get("structured_output")
    if not isinstance(structured, dict):
        response_text = str(envelope.get("response", "")).strip()
        try:
            structured = json.loads(response_text)
        except json.JSONDecodeError as exc:
            raise ExampleExtractionError(
                "Impossible de lire le JSON structuré retourné par `agy`."
            ) from exc

    return {
        "part1": _normalize_cases(structured.get("part1", [])),
        "part2": _normalize_cases(structured.get("part2", [])),
        "has_part2": PART2_MARKER in sujet_text,
    }


def extract_examples(
    sujet_text: str,
    input_path: Path | None = None,
    model: str | None = None,
    provider: str | None = None,
) -> dict[str, Any]:
    """Extrait les exemples via OpenRouter (stateless, prioritaire en mode auto) ou `agy`."""
    chosen = (provider or get_ai_provider()).lower()

    if chosen == "openrouter":
        return extract_examples_with_openrouter(sujet_text, input_path=input_path, model=model)
    if chosen == "agy":
        return extract_examples_with_agy(sujet_text, input_path=input_path, model=model)

    # Mode auto : OpenRouter (stateless, ne pollue pas /resume) si configuré, sinon agy
    if _get_env_value("OPENROUTER_API_KEY"):
        try:
            return extract_examples_with_openrouter(sujet_text, input_path=input_path, model=model)
        except ExampleExtractionError:
            if shutil.which("agy"):
                return extract_examples_with_agy(sujet_text, input_path=input_path, model=model)
            raise

    return extract_examples_with_agy(sujet_text, input_path=input_path, model=model)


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
