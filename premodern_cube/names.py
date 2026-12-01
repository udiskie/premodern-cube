"""Card-name normalisation shared by the ranking and the Scryfall matcher."""
import re
import unicodedata

_QUOTES = str.maketrans({"‘": "'", "’": "'", "ʼ": "'", "`": "'", "´": "'", "“": '"', "”": '"'})


def normalize(name: str) -> str:
    s = name.replace("Æ", "Ae").replace("æ", "ae").translate(_QUOTES)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace('"', "")
    s = re.sub(r"\s*/{1,2}\s*", " // ", s)  # "Fire/Ice", "Fire // Ice" -> "fire // ice"
    return " ".join(s.lower().split())
