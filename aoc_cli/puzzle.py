"""Récupération et traduction automatique en français du sujet Advent of Code (Étapes 1 et 2)."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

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


def _google_translate_chunk(text: str, source: str = "en", target: str = "fr") -> str:
    """Traduit un bloc de texte via l'endpoint public Google Translate."""
    params = urllib.parse.urlencode(
        {
            "client": "gtx",
            "sl": source,
            "tl": target,
            "dt": "t",
            "q": text,
        }
    )
    url = f"https://translate.googleapis.com/translate_a/single?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as exc:
        raise PuzzleError(f"Échec de la traduction automatique : {exc}") from exc

    segments = payload[0] if isinstance(payload, list) and payload else []
    return "".join(seg[0] for seg in segments if isinstance(seg, list) and seg and seg[0])


def translate_markdown_to_fr(markdown: str) -> str:
    """Traduit un texte Markdown en français tout en préservant les blocs de code."""
    # Découpe en préservant les blocs de code ```...``` intacts
    parts = re.split(r"(```[\s\S]*?```)", markdown)
    translated_parts: list[str] = []

    for part in parts:
        if part.startswith("```"):
            translated_parts.append(part)
            continue

        # Traite paragraphe par paragraphe pour conserver la mise en forme Markdown
        paragraphs = part.split("\n\n")
        out_paragraphs: list[str] = []

        for para in paragraphs:
            if not para.strip():
                out_paragraphs.append(para)
                continue

            # Protège le code inline (`...`) et les liens [texte](url)
            placeholders: dict[str, str] = {}

            def _protect_code(match: re.Match[str]) -> str:
                key = f"ZXQCODE{len(placeholders)}ZXQ"
                placeholders[key] = match.group(0)
                return key

            protected = re.sub(r"`[^`]+`", _protect_code, para)

            # Traduit ligne par ligne si c'est une liste à puces ou un titre
            lines = protected.splitlines()
            if len(lines) > 1 and any(line.lstrip().startswith(("- ", "## ")) for line in lines):
                tr_lines = []
                for line in lines:
                    if not line.strip():
                        tr_lines.append(line)
                    elif line.startswith("## "):
                        tr_lines.append("## " + _google_translate_chunk(line[3:]))
                    elif line.startswith("- "):
                        tr_lines.append("- " + _google_translate_chunk(line[2:]))
                    else:
                        tr_lines.append(_google_translate_chunk(line))
                translated = "\n".join(tr_lines)
            else:
                if protected.startswith("## "):
                    translated = "## " + _google_translate_chunk(protected[3:])
                else:
                    translated = _google_translate_chunk(protected)

            # Restaure les segments de code protégés
            for key, original in placeholders.items():
                translated = translated.replace(key, original)

            out_paragraphs.append(translated)

        translated_parts.append("\n\n".join(out_paragraphs))

    return "".join(translated_parts)


def format_puzzle_document(
    year: int,
    day: int,
    articles: list[str],
    translate: bool = True,
) -> str:
    """Formate le document final (Étape 1 + Étape 2 si débloquée), traduit si demandé."""
    sections: list[str] = [
        f"# Advent of Code {year} — Jour {day:02d}",
        f"Source : https://adventofcode.com/{year}/day/{day}",
    ]

    for idx, article in enumerate(articles, start=1):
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
    pour vérifier si l'Étape 2 a été débloquée.
    """
    if dest.exists() and not force:
        existing = dest.read_text(encoding="utf-8")
        if PART2_MARKER in existing:
            return existing, 2, True

    articles = fetch_puzzle_articles(year, day)
    doc = format_puzzle_document(year, day, articles, translate=translate)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(doc, encoding="utf-8")
    return doc, len(articles), False
