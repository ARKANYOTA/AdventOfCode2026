"""Téléchargement des fichiers d'entrée depuis adventofcode.com."""

from __future__ import annotations

import urllib.error
import urllib.request
from pathlib import Path

from .config import get_session

USER_AGENT = "github.com/arkanyota/AdventOfCode-cli (python urllib)"


class DownloadError(RuntimeError):
    """Erreur lors du téléchargement de l'input Advent of Code."""


def download_input(year: int, day: int, dest: Path, force: bool = False) -> Path:
    """Télécharge l'input du jour dans `dest`."""
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest

    session = get_session()
    if not session:
        raise DownloadError(
            "Cookie de session manquant.\n"
            "Configure-le avec : ./aoc config <ton_cookie_session>\n"
            "(Sur adventofcode.com -> F12 -> Application/Stockage -> Cookies -> 'session')"
        )

    url = f"https://adventofcode.com/{year}/day/{day}/input"
    req = urllib.request.Request(
        url,
        headers={
            "Cookie": f"session={session}",
            "User-Agent": USER_AGENT,
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            content = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        if exc.code == 400:
            raise DownloadError(
                "Erreur 400 : cookie de session invalide ou expiré. "
                "Mets-le à jour avec ./aoc config <nouveau_cookie>."
            ) from exc
        if exc.code == 404:
            raise DownloadError(
                f"Erreur 404 : le jour {day} de {year} n'est pas encore disponible "
                "(ou n'existe pas)."
            ) from exc
        raise DownloadError(f"Erreur HTTP {exc.code} en téléchargeant {url}") from exc
    except urllib.error.URLError as exc:
        raise DownloadError(f"Impossible de contacter adventofcode.com : {exc.reason}") from exc

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(content, encoding="utf-8")
    return dest
