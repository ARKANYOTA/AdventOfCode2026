"""Client IA partagé (par défaut : `agy`, optionnellement `openrouter`)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from typing import Any

from .config import load_env

DEFAULT_OPENROUTER_MODEL = "google/gemini-2.5-flash-lite"


class AIError(RuntimeError):
    """Erreur lors d'un appel au backend IA."""


def get_env_value(key: str) -> str | None:
    val = os.environ.get(key) or load_env().get(key)
    return val.strip() if val and val.strip() else None


def get_ai_provider() -> str:
    """Retourne le provider IA configuré ('agy' par défaut, ou 'openrouter')."""
    provider = (get_env_value("AOC_AI_PROVIDER") or "agy").lower()
    return provider if provider in ("agy", "openrouter") else "agy"


def get_ai_model() -> str | None:
    return get_env_value("AOC_AI_MODEL")


def delete_agy_conversation(conversation_id: str | None) -> bool:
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


def call_agy(
    prompt: str,
    json_schema: dict[str, Any] | None = None,
    model: str | None = None,
    timeout_seconds: int = 120,
) -> Any:
    """Exécute un prompt via `agy -p` et nettoie la session temporaire si possible.

    Retourne un `dict` si `json_schema` est fourni, sinon une `str`.
    """
    agy_bin = shutil.which("agy")
    if not agy_bin:
        raise AIError("La commande `agy` est introuvable dans le PATH.")

    cmd = [
        agy_bin,
        "-p",
        prompt,
        "--disable-slash-commands",
        "--output-format",
        "json",
        "--effort",
        "low",
        "--print-timeout",
        f"{timeout_seconds}s",
    ]
    if json_schema is not None:
        cmd.extend(["--json-schema", json.dumps(json_schema, ensure_ascii=False)])

    selected_model = model or get_ai_model()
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
        raise AIError("Délai dépassé lors de l'appel à `agy`.") from exc
    except OSError as exc:
        raise AIError(f"Impossible de lancer `agy` : {exc}") from exc

    raw_stdout = proc.stdout.strip()
    envelope: dict[str, Any] = {}
    if raw_stdout:
        try:
            parsed = json.loads(raw_stdout)
            if isinstance(parsed, dict):
                envelope = parsed
        except json.JSONDecodeError:
            pass

    conv_id = envelope.get("conversation_id")
    if isinstance(conv_id, str) and conv_id:
        delete_agy_conversation(conv_id)

    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise AIError(f"`agy` a échoué (code {proc.returncode}) : {detail}")

    if not envelope:
        raise AIError(f"Réponse JSON invalide reçue de `agy` : {raw_stdout[:300]}")

    if envelope.get("status") != "SUCCESS":
        raise AIError(
            f"`agy` a retourné le statut {envelope.get('status')!r} : {envelope.get('response', '')}"
        )

    if json_schema is not None:
        structured = envelope.get("structured_output")
        if isinstance(structured, dict):
            return structured
        response_text = str(envelope.get("response", "")).strip()
        try:
            return json.loads(response_text)
        except json.JSONDecodeError as exc:
            raise AIError("Impossible de lire le JSON structuré retourné par `agy`.") from exc

    return str(envelope.get("response", "")).strip()


def call_openrouter(
    prompt: str,
    json_schema: dict[str, Any] | None = None,
    schema_name: str = "response",
    model: str | None = None,
    timeout_seconds: int = 60,
) -> Any:
    """Exécute un prompt via OpenRouter (uniquement si demandé explicitement)."""
    api_key = get_env_value("OPENROUTER_API_KEY")
    if not api_key:
        raise AIError("Variable `OPENROUTER_API_KEY` absente.")

    selected_model = model or get_ai_model() or DEFAULT_OPENROUTER_MODEL
    payload: dict[str, Any] = {
        "model": selected_model,
        "temperature": 0,
        "messages": [{"role": "user", "content": prompt}],
    }
    if json_schema is not None:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {
                "name": schema_name,
                "strict": True,
                "schema": json_schema,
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
        raise AIError(f"Erreur HTTP {exc.code} OpenRouter : {detail}") from exc
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError, OSError) as exc:
        raise AIError(f"Échec de l'appel OpenRouter : {exc}") from exc

    choices = body.get("choices") or []
    if not choices:
        raise AIError(f"Réponse OpenRouter vide : {body}")

    content = choices[0].get("message", {}).get("content", "")
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    content = str(content).strip()

    if json_schema is not None:
        if content.startswith("```"):
            content = content.strip("`").lstrip("json").strip()
        try:
            return json.loads(content)
        except json.JSONDecodeError as exc:
            raise AIError(f"JSON invalide reçu d'OpenRouter : {content[:300]}") from exc

    return content
