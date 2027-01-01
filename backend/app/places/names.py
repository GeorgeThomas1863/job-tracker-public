import re
import unicodedata

SHORT_WORDS = {"st": "saint", "ste": "sainte", "ft": "fort", "mt": "mount"}


def town_search_name(name: str) -> str:
    """Writes a town's name one way, whatever its accents, capitals, marks and short forms."""
    letters = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    words = []
    for word in re.findall(r"[a-z0-9]+", letters.lower().replace("'", "")):
        words.append(SHORT_WORDS.get(word, word))
    return " ".join(words)
