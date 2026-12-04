"""Blog posts (English and Tamil). A post goes live only when finished and in its language.

We never write the studio's articles: this module only judges them (length, placeholders, language).
"""

import re

MIN_EXCERPT_CHARS = 40
MIN_BODY_CHARS = 300
MIN_BODY_WORDS = 50
_MARKERS = ("[tbd]", "[confirm", "lorem ipsum", "xxx", "todo")
_TAMIL = re.compile(r"[஀-௿]")
_LATIN = re.compile(r"[A-Za-z]")


def tamil_share(text: str) -> float:
    """Share of letters that are Tamil script (0 when there are no letters)."""
    ta = len(_TAMIL.findall(text))
    la = len(_LATIN.findall(text))
    return ta / (ta + la) if ta + la else 0.0


def content_problems(*, lang: str, title: str, excerpt: str, body: str) -> list[str]:
    problems: list[str] = []
    if len(title.strip()) < 8:
        problems.append("the title is too short")
    if len(excerpt.strip()) < MIN_EXCERPT_CHARS:
        problems.append(f"the summary needs at least {MIN_EXCERPT_CHARS} characters")
    flat = body.strip()
    if len(flat) < MIN_BODY_CHARS or len(flat.split()) < MIN_BODY_WORDS:
        problems.append(
            f"the article needs at least {MIN_BODY_WORDS} words ({MIN_BODY_CHARS} characters)"
        )
    everything = f"{title}\n{excerpt}\n{body}".lower()
    if any(m in everything for m in _MARKERS):
        problems.append("it still contains a placeholder such as [TBD]")
    if lang == "ta" and tamil_share(f"{title} {excerpt} {body}") < 0.5:
        problems.append("a Tamil article should be written mostly in Tamil script")
    if lang == "en" and tamil_share(f"{title} {excerpt} {body}") > 0.5:
        problems.append("this is marked English but is written in Tamil: change the language")
    return problems


def reading_minutes(body: str) -> int:
    return max(1, round(len(body.split()) / 200))
