"""Independent lexical checks over all pairs and the two development pilots."""

import json
from collections import Counter

from scripts.data.select_long import DEST, lines, save, short_pool, texts

from domainprompt.data.e5_review import LEXICAL, PILOT_LEXICAL, grams, jaccard, lexical_edges
from domainprompt.data.expansion_audit import DEV, PILOT
from domainprompt.data.long_cases import spec
from domainprompt.data.phase2 import require


def selected() -> list:
    config = spec()
    old = short_pool(config)
    refs = [{k: v for k, v in r.items() if k not in {"vi", "en"}} for r in old]
    require(refs == list(lines(DEST / "short_selection.jsonl")), "parent references changed")
    rows = old + [r for d in config["owners"]["codex"] for r in lines(DEST / (d + ".jsonl"))]
    require(len(rows) == len({r["group_id"] for r in rows}) == 9750, "ids")
    return rows


def main() -> None:
    rows = selected()
    vocab = {}

    def tokens(s: str) -> set:
        return {vocab.setdefault(t, len(vocab)) for t in grams(s)}

    terms = [tokens(s) for s in texts(rows)]
    pilots = [
        (key + "-" + c["id"], tokens(c["prompt"]))
        for key, path in (("E00", DEV), ("E01", PILOT))
        for c in json.loads(path.read_bytes())["cases"]
    ]
    print("lexical", len(terms), len(pilots), flush=True)
    pairs = {}
    flags = Counter()
    for a, b, x in lexical_edges(terms, LEXICAL):
        pairs[a, b] = max(pairs.get((a, b), 0), x)
    edges = []
    for (a, b), x in sorted(pairs.items()):
        flags["pairs"] += 1
        edges.append(dict(a=rows[a]["group_id"], b=rows[b]["group_id"], jaccard=x, kind="pairs"))
    for j, row in enumerate(rows):
        for name, ref in pilots:
            x = max(jaccard(s, ref) for s in terms[2 * j : 2 * j + 2])
            if x >= PILOT_LEXICAL:
                flags["pilot"] += 1
                edges.append(dict(a=row["group_id"], b=name, jaccard=x, kind="pilot"))
    save(DEST / "lexical.jsonl", edges)
    print("edges", flags)


if __name__ == "__main__":
    main()
