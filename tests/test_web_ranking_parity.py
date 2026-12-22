"""Preserve exact ranking, snippet and tie behavior across optimizations."""
import random
import re
import unittest

from moxyshell.services import web_crawl as crawl, web_info as web


def reference_rank(pages, terms):
    """Independent baseline: score every matching offset, including ties."""
    results = []
    for page in pages:
        text = web._clean(page["text"])
        matches = [m for m in re.finditer(r"\w+", text)
                   if m.group().casefold() in terms]
        coverage = {m.group().casefold() for m in matches}
        if not coverage:
            continue
        windows = []
        for match in matches:
            left = max(0, match.start() - 180)
            right = min(len(text), left + 480)
            window = text[left:right]
            words = set(re.findall(r"\w+", window.casefold()))
            quality = (len(terms & words), min(len(words), 40))
            snippet = ("\u2026" if left else "") + window + ("\u2026" if right < len(text) else "")
            windows.append((quality, snippet))
        # max is stable: the first maximum wins, not the last tie.
        best = max(windows, key=lambda entry: entry[0])
        results.append((len(coverage), min(len(matches), 20), page["url"],
                        best[1], page["truncated"]))
    return sorted(results, key=lambda row: (-row[0], -row[1], row[2]))


class RankingParityTests(unittest.TestCase):
    def test_dense_sparse_unicode_and_ties(self):
        rng = random.Random(20261222)
        vocab = ["token" + str(i) for i in range(80)] + [
            "Python", "PYTHON", "documentation", "Stra\u00dfe", "STRASSE",
            "caf\u00e9", "CAFE", "a_b", "a-b", "Pythonista", "\u03a3", "\u03c2",
            "i\u0307", "\u0130",
        ]
        texts = [
            "Python " * 300,
            "Python documentation " + " ".join(vocab) + " Python documentation",
            "Python " + "x" * 180 + " documentation " + " ".join(vocab),
            " ".join(vocab) + " " + " ".join(reversed(vocab)),
            "unmatched",
        ]
        texts.extend(" ".join(rng.choices(vocab, k=rng.randrange(1, 350)))
                     for _ in range(60))
        pages = [{"url": f"https://example.test/{i}/", "text": text,
                  "truncated": bool(i % 2)} for i, text in enumerate(texts)]
        for query in ("Python documentation", "strasse caf\u00e9", "a_b a b",
                      "token22 token77", "neverpresent", "\u03c3 i"):
            with self.subTest(query=query):
                terms = crawl._query_terms(query, 5)
                self.assertEqual(crawl._rank_pages(pages, terms),
                                 reference_rank(pages, terms))
