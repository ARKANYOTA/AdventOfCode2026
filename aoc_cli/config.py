"""Gestion de la configuration (.env, cookie de session, année par défaut)."""

from __future__ import annotations

import datetime
import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT_DIR / ".env"


def load_env(env_path: Path = ENV_FILE) -> dict[str, str]:
    """Charge les paires KEY=VALUE depuis le fichier .env."""
    values: dict[str, str] = {}
    if not env_path.exists():
        return values

    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, val = stripped.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        values[key] = val
    return values


def save_env(updates: dict[str, str], env_path: Path = ENV_FILE) -> None:
    """Met à jour le fichier .env en préservant les autres clés."""
    current = load_env(env_path)
    current.update(updates)

    lines = [f"{k}={v}" for k, v in current.items()]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(env_path, 0o600)
    except OSError:
        pass


def get_session() -> str | None:
    """Retourne le cookie de session AoC (variable d'env prioritaire sur .env)."""
    session = os.environ.get("AOC_SESSION") or load_env().get("AOC_SESSION")
    if session:
        session = session.strip()
        if session.startswith("session="):
            session = session[len("session="):]
    return session or None


def get_default_year() -> int:
    """Retourne l'année par défaut (AOC_YEAR ou année AoC en cours)."""
    raw_year = os.environ.get("AOC_YEAR") or load_env().get("AOC_YEAR")
    if raw_year and raw_year.isdigit():
        return int(raw_year)

    today = datetime.date.today()
    # Si on est en décembre, c'est l'édition de l'année en cours, sinon l'année précédente.
    return today.year if today.month == 12 else today.year - 1


def day_dir(year: int, day: int) -> Path:
    """Retourne le chemin du dossier pour une année et un jour donnés."""
    return ROOT_DIR / str(year) / f"day{day:02d}"
