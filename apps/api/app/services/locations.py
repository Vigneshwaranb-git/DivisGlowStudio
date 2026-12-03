"""Location landing pages (spec section 10): `/bridal-makeup-<town>` with UNIQUE content for each town.

Search engines demote near-duplicate "doorway" pages, so a location page can only be published when its text is
long enough, really about that town, free of placeholder markers, and not a near-copy of another published town page.
The studio owner writes the content (we never invent local facts); this module only judges it.
"""

import re

MIN_INTRO_CHARS = 60
MIN_BODY_CHARS = 400
MIN_BODY_WORDS = 60
MAX_SIMILARITY = 0.45  # share of 4-word phrases a page may have in common with another town's page
MAX_FAQS = 6

_WORD = re.compile(r"[a-z0-9]+")
_MARKERS = ("[tbd]", "[confirm", "lorem ipsum", "xxx", "todo")


def _normalise(text: str, town: str) -> list[str]:
    """Lower-cased words with the town's own name masked, so swapping 'Namakkal' for 'Erode' does not hide a copy."""
    t = text.lower()
    if town.strip():
        t = re.sub(re.escape(town.strip().lower()), " townname ", t)
    return _WORD.findall(t)


def _shingles(words: list[str], n: int = 4) -> set[str]:
    return {" ".join(words[i : i + n]) for i in range(max(0, len(words) - n + 1))}


def similarity(text_a: str, town_a: str, text_b: str, town_b: str) -> float:
    """Overlap coefficient of 4-word phrases: 0 = nothing shared, 1 = one text is contained in the other."""
    a = _shingles(_normalise(text_a, town_a))
    b = _shingles(_normalise(text_b, town_b))
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def parse_faqs(text: str | None) -> list[dict[str, str]]:
    """One 'Question | Answer' per line. Raises ValueError with the line number on a bad line."""
    out: list[dict[str, str]] = []
    for n, raw in enumerate((text or "").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        q, sep, a = line.partition("|")
        q, a = q.strip(), a.strip()
        if not sep or not q or not a:
            raise ValueError(f"FAQ line {n}: use the form  Question | Answer")
        if len(q) > 200 or len(a) > 600:
            raise ValueError(f"FAQ line {n}: question max 200 and answer max 600 characters")
        out.append({"q": q, "a": a})
    if len(out) > MAX_FAQS:
        raise ValueError(f"At most {MAX_FAQS} FAQs per town")
    return out


def faqs_to_text(faqs: list[dict[str, str]] | None) -> str:
    return "\n".join(f"{f['q']} | {f['a']}" for f in (faqs or []))


def content_problems(
    *, town: str, intro: str, body: str, others: list[tuple[str, str]]
) -> list[str]:
    """Why this page cannot be published yet (empty list = fine). `others` = (town, body) of OTHER published pages."""
    problems: list[str] = []
    if len(intro.strip()) < MIN_INTRO_CHARS:
        problems.append(f"The intro needs at least {MIN_INTRO_CHARS} characters")
    words = _WORD.findall(body.lower())
    if len(body.strip()) < MIN_BODY_CHARS or len(words) < MIN_BODY_WORDS:
        problems.append(
            f"The page text needs at least {MIN_BODY_CHARS} characters ({MIN_BODY_WORDS} words) written for this town"
        )
    if town.strip().lower() not in f"{intro} {body}".lower():
        problems.append(f"The text never mentions {town}: write it about this town")
    blob = f"{intro} {body}".lower()
    found = [m for m in _MARKERS if m in blob]
    if found:
        problems.append(f"Remove placeholder text ({', '.join(found)})")
    for other_town, other_body in others:
        if similarity(body, town, other_body, other_town) >= MAX_SIMILARITY:
            problems.append(
                f"Too similar to the {other_town} page: search engines ignore copied pages, so write this one specifically for {town}"
            )
    return problems
