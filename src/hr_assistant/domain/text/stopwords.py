"""Deliberately small stopword lists (function words only).

Words that change the meaning of HR rules are NOT stopwords: negations (نمی، نیست، نه),
"without" (بدون), quantity words (حداقل، حداکثر، بیش، کمتر) and "each" (هر) must stay searchable.
Tokens are compared after normalization (Persian Yeh/Kaf, ZWNJ splitting).
"""

PERSIAN_STOPWORDS: frozenset[str] = frozenset(
    {
        "و", "در", "به", "از", "که", "این", "آن", "را", "با", "برای",
        "است", "بود", "شد", "شده", "هست", "باشد",
        "می",  # verb prefix: "می‌شود" -> "می", "شود"
        "ها", "های", "هایی",  # plural suffixes split off at the ZWNJ
        "هم", "یا", "تا", "بر", "اگر", "ولی", "اما", "نیز", "همین",
        "آنها", "اینها",
    }
)  # fmt: skip

ENGLISH_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "the", "of", "to", "in", "on", "for", "and", "or",
        "is", "are", "was", "were", "be", "been", "by", "with", "at",
        "as", "it", "its", "this", "that", "from",
    }
)  # fmt: skip

STOPWORDS: frozenset[str] = PERSIAN_STOPWORDS | ENGLISH_STOPWORDS
