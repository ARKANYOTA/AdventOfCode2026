"""Récupération et traduction automatique en français du sujet Advent of Code (Étapes 1 et 2)."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

from .ai import AIError, call_agy, call_openrouter, get_ai_provider
from .config import get_session
from .downloader import USER_AGENT

PART2_MARKER = "<!-- AOC_PART_2 -->"


class PuzzleError(RuntimeError):
    """Erreur lors de la récupération ou traduction du sujet."""


class _AoCArticleParser(HTMLParser):
    """Extrait les blocs <article class="day-desc"> en Markdown propre."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.articles: list[str] = []
        self._in_article = False
        self._article_depth = 0
        self._buf: list[str] = []
        self._in_pre = False
        self._in_code = False
        self._in_h2 = False
        self._in_em = False
        self._in_li = False
        self._link_href: str | None = None
        self._link_text: list[str] = []

    def _emit(self, text: str) -> None:
        if self._link_href is not None:
            self._link_text.append(text)
        else:
            self._buf.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        if tag == "article":
            classes = (attr_map.get("class") or "").split()
            if "day-desc" in classes and not self._in_article:
                self._in_article = True
                self._article_depth = 1
                self._buf = []
                return
            if self._in_article:
                self._article_depth += 1
                return

        if not self._in_article:
            return

        if tag == "h2":
            self._in_h2 = True
            self._emit("\n## ")
        elif tag == "p":
            self._emit("\n\n")
        elif tag == "pre":
            self._in_pre = True
            self._emit("\n\n```\n")
        elif tag == "code":
            self._in_code = True
            if not self._in_pre:
                self._emit("`")
        elif tag == "em":
            if not self._in_pre and not self._in_code:
                self._in_em = True
                self._emit("**")
        elif tag == "ul":
            self._emit("\n")
        elif tag == "li":
            self._in_li = True
            self._emit("\n- ")
        elif tag == "br":
            self._emit("\n")
        elif tag == "a":
            self._link_href = attr_map.get("href") or ""
            self._link_text = []

    def handle_endtag(self, tag: str) -> None:
        if not self._in_article:
            return

        if tag == "article":
            self._article_depth -= 1
            if self._article_depth <= 0:
                self._in_article = False
                md = "".join(self._buf).strip()
                md = re.sub(r"\n{3,}", "\n\n", md)
                self.articles.append(md)
                self._buf = []
            return

        if tag == "h2":
            self._in_h2 = False
            self._emit("\n")
        elif tag == "pre":
            self._in_pre = False
            if self._buf and not self._buf[-1].endswith("\n"):
                self._emit("\n")
            self._emit("```\n")
        elif tag == "code":
            if not self._in_pre:
                self._emit("`")
            self._in_code = False
        elif tag == "em":
            if self._in_em:
                self._emit("**")
                self._in_em = False
        elif tag == "li":
            self._in_li = False
        elif tag == "a" and self._link_href is not None:
            label = "".join(self._link_text).strip()
            href = self._link_href
            if href.startswith("/"):
                href = f"https://adventofcode.com{href}"
            self._link_href = None
            self._link_text = []
            if href:
                self._emit(f"[{label}]({href})")
            else:
                self._emit(label)

    def handle_data(self, data: str) -> None:
        if not self._in_article:
            return
        if self._in_pre:
            self._emit(data)
        else:
            # Compresse les retours à la ligne HTML superflus hors blocs <pre>
            cleaned = re.sub(r"[ \t\r\n]+", " ", data)
            self._emit(cleaned)


def parse_puzzle_html(html: str) -> list[str]:
    """Extrait les articles (Étape 1, et Étape 2 si présente) en Markdown."""
    parser = _AoCArticleParser()
    parser.feed(html)
    parser.close()
    cleaned_articles: list[str] = []
    for art in parser.articles:
        lines = [line.rstrip() if not line.startswith("```") else line for line in art.splitlines()]
        text = "\n".join(lines).strip()
        text = re.sub(r"\n{3,}", "\n\n", text)
        cleaned_articles.append(text)
    return cleaned_articles


def fetch_puzzle_articles(year: int, day: int) -> list[str]:
    """Télécharge la page du puzzle et retourne la liste des parties en Markdown."""
    url = f"https://adventofcode.com/{year}/day/{day}"
    headers = {"User-Agent": USER_AGENT}
    session = get_session()
    if session:
        headers["Cookie"] = f"session={session}"

    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise PuzzleError(
                f"Erreur 404 : le sujet du jour {day} ({year}) n'est pas encore disponible."
            ) from exc
        raise PuzzleError(f"Erreur HTTP {exc.code} en récupérant {url}") from exc
    except urllib.error.URLError as exc:
        raise PuzzleError(f"Impossible de contacter adventofcode.com : {exc.reason}") from exc

    articles = parse_puzzle_html(html)
    if not articles:
        raise PuzzleError("Impossible d'extraire le sujet depuis la page HTML.")
    return articles


def _ai_translate_markdown(markdown: str) -> str | None:
    """Traduit un article Markdown entier en une seule requête via `agy` (par défaut) ou OpenRouter."""
    prompt = (
        "Traduis cet énoncé Advent of Code de l'anglais vers un français naturel et fidèle.\n"
        "RÈGLES STRICTES :\n"
        "- N'utilise AUCUN outil et ne lis/modifie AUCUN fichier : tout le texte est ci-dessous.\n"
        "- Conserve EXACTEMENT la structure Markdown (`##`, `**`, `- `, liens `[texte](url)`).\n"
        "- NE MODIFIE JAMAIS le contenu des blocs de code (```...```) ni du code inline (`...`).\n"
        "- Retourne UNIQUEMENT le Markdown traduit, sans commentaire ni balise autour.\n\n"
        f"{markdown}"
    )

    provider = get_ai_provider()
    try:
        if provider == "openrouter":
            text = call_openrouter(prompt)
        else:
            text = call_agy(prompt)
        return text.strip() or None
    except AIError:
        return None


def _google_translate_chunk(text: str, source: str = "en", target: str = "fr") -> str:
    """Traduit un bloc de texte via Google Translate avec retry/backoff en cas de 429."""
    body = urllib.parse.urlencode(
        {
            "client": "gtx",
            "sl": source,
            "tl": target,
            "dt": "t",
            "q": text,
        }
    ).encode("utf-8")
    url = "https://translate.googleapis.com/translate_a/single"

    last_exc: Exception | None = None
    for attempt in range(4):
        req = urllib.request.Request(
            url,
            data=body,
            headers={
                "User-Agent": USER_AGENT,
                "Content-Type": "application/x-www-form-urlencoded",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            segments = payload[0] if isinstance(payload, list) and payload else []
            return "".join(seg[0] for seg in segments if isinstance(seg, list) and seg and seg[0])
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code == 429 and attempt < 3:
                time.sleep(1.5 * (2**attempt))
                continue
            raise PuzzleError(
                f"Échec de la traduction automatique (HTTP {exc.code} : {exc.reason}).\n"
                "Astuce : réessaie dans quelques secondes, ou utilise `--no-translate`."
            ) from exc
        except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as exc:
            last_exc = exc
            if attempt < 2:
                time.sleep(1.0)
                continue
            raise PuzzleError(f"Échec de la traduction automatique : {exc}") from exc

    raise PuzzleError(f"Échec de la traduction automatique : {last_exc}")


def _google_translate_markdown(markdown: str) -> str:
    """Traduit un texte Markdown en regroupant les blocs (1-2 requêtes max) pour éviter les 429."""
    placeholders: dict[str, str] = {}

    def _protect(match: re.Match[str]) -> str:
        key = f"ZXQPROT{len(placeholders)}ZXQ"
        placeholders[key] = match.group(0)
        return key

    # Protège d'abord les blocs ```...``` puis le code inline `...`
    protected = re.sub(r"```[\s\S]*?```", _protect, markdown)
    protected = re.sub(r"`[^`]+`", _protect, protected)

    # Découpe en gros paquets (~3000 caractères) sur les sauts de paragraphe
    paragraphs = protected.split("\n\n")
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for para in paragraphs:
        if current and current_len + len(para) + 2 > 3000:
            chunks.append("\n\n".join(current))
            current = [para]
            current_len = len(para)
        else:
            current.append(para)
            current_len += len(para) + 2
    if current:
        chunks.append("\n\n".join(current))

    translated_chunks: list[str] = []
    for idx, chunk in enumerate(chunks):
        if idx > 0:
            time.sleep(0.5)
        translated_chunks.append(_google_translate_chunk(chunk))

    translated = "\n\n".join(translated_chunks)

    # Restaure dans l'ordre inverse (inline puis blocs)
    for key, original in reversed(list(placeholders.items())):
        translated = translated.replace(key, original)

    return translated


def translate_markdown_to_fr(markdown: str) -> str:
    """Traduit un article Markdown en français (`agy` par défaut, sinon Google Translate groupé)."""
    translated = _ai_translate_markdown(markdown)
    if translated is not None:
        return translated
    return _google_translate_markdown(markdown)


def _extract_cached_part1(existing_doc: str) -> str | None:
    """Récupère la section Étape 1 déjà traduite dans un sujet.md existant."""
    marker = "### Étape 1\n\n"
    start = existing_doc.find(marker)
    if start == -1:
        return None
    rest = existing_doc[start + len(marker) :]
    end = rest.find("\n\n---\n\n")
    part1_body = rest[:end] if end != -1 else rest
    return part1_body.strip() or None


def format_puzzle_document(
    year: int,
    day: int,
    articles: list[str],
    translate: bool = True,
    cached_part1: str | None = None,
) -> str:
    """Formate le document final (Étape 1 + Étape 2 si débloquée), traduit si demandé."""
    sections: list[str] = [
        f"# Advent of Code {year} — Jour {day:02d}",
        f"Source : https://adventofcode.com/{year}/day/{day}",
    ]

    for idx, article in enumerate(articles, start=1):
        if idx == 1 and translate and cached_part1:
            content = cached_part1
        else:
            content = translate_markdown_to_fr(article) if translate else article

        if idx == 1:
            sections.append(f"### Étape 1\n\n{content}")
        elif idx == 2:
            sections.append(f"{PART2_MARKER}\n### Étape 2\n\n{content}")
        else:
            sections.append(content)

    if len(articles) < 2:
        sections.append(
            "> ℹ️ **Étape 2 non encore débloquée** (ou cookie `AOC_SESSION` non configuré).\n"
            f"> Une fois l'Étape 1 validée sur adventofcode.com, relance `./aoc sujet {day}` pour récupérer et traduire l'Étape 2."
        )

    return "\n\n---\n\n".join(sections) + "\n"


def get_puzzle(
    year: int,
    day: int,
    dest: Path,
    translate: bool = True,
    force: bool = False,
) -> tuple[str, int, bool]:
    """Récupère (et traduit) le sujet dans `dest`.

    Retourne `(contenu, nb_etapes, depuis_cache)`.
    Si le fichier existe déjà mais ne contient pas l'Étape 2, on re-télécharge automatiquement
    pour vérifier si l'Étape 2 a été débloquée (en réutilisant l'Étape 1 déjà traduite).
    """
    cached_part1: str | None = None
    if dest.exists() and not force:
        existing = dest.read_text(encoding="utf-8")
        if PART2_MARKER in existing:
            return existing, 2, True
        if translate:
            cached_part1 = _extract_cached_part1(existing)

    articles = fetch_puzzle_articles(year, day)
    doc = format_puzzle_document(
        year,
        day,
        articles,
        translate=translate,
        cached_part1=cached_part1,
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(doc, encoding="utf-8")
    return doc, len(articles), False
