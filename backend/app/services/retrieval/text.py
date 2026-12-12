import re

STOPWORDS = frozenset(
    """a about above after again against all am an and any are as at be because been before being below between
    both but by can could did do does doing down during each few for from further had has have having he her here
    hers how i if in into is it its itself just me more most my no nor not now of off on once only or other our out
    over own same she should so some such than that the their them then there these they this those through to too
    under until up very was we were what when where which while who whom why will with would you your using use
    based via towards toward approach approaches study studies new paper novel improve improving improved""".split()
)

_TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def tokenize(text: str | None) -> list[str]:
    if not text:
        return []
    return [light_stem(t) for t in _TOKEN.findall(text.lower()) if t not in STOPWORDS and len(t) > 1]


def light_stem(token: str) -> str:
    """Very light suffix stripping so 'models'/'model' and 'retrieval'/'retrieving' line up a bit better."""
    for suffix in ("ations", "ation", "ings", "ing", "ies", "es", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            if suffix == "ies":
                return token[: -3] + "y"
            return token[: -len(suffix)]
    return token


def phrase_in_text(phrase: str, text: str) -> bool:
    """True if every content token of `phrase` occurs in `text` (order-insensitive, stemmed)."""
    p = set(tokenize(phrase))
    if not p:
        return False
    return p.issubset(set(tokenize(text)))
