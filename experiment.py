"""Does splitting a contract by clause find the right text better than equal pieces?

Every version reads the same text with the same search, and may show the same number of words.
A marked text counts as found when 80% of its words are in the words shown.
"""
import csv, random, re, sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import fetch, reader

BUDGETS = (250, 500, 1000)  # words shown to the reader for each question
MAIN = 500
FOUND = 0.8
SHORTEST = 8  # names and dates repeat all over a contract: they do not say where the clause is

VERSIONS = {
    "equal pieces, 50 words": lambda blocks, words: equal(words, 50),
    "equal pieces, 100 words": lambda blocks, words: equal(words, 100),
    "equal pieces, 250 words": lambda blocks, words: equal(words, 250),
    "equal pieces, 250, half shared": lambda blocks, words: equal(words, 250, 125),
    "one piece per paragraph": lambda blocks, words: paragraphs(blocks),
    "clauses, by number only": lambda blocks, words: ranges(reader.split(blocks, headings=False)),
    "clauses, by heading only": lambda blocks, words: ranges(reader.split(blocks, numbers=False)),
    "clauses, by heading and number": lambda blocks, words: ranges(reader.split(blocks)),
}


def equal(words, size, step=None): return [(start, min(start + size, len(words))) for start in range(0, len(words), step or size)]


def paragraphs(blocks):
    pieces, start = [], 0
    for block in blocks:
        end = start + len(block.text.split())
        pieces.append((start, end))
        start = end
    return pieces


def ranges(clauses): return [(c.first_word, c.first_word + len(c.text.split())) for c in clauses]


def letters(word): return re.sub(r"[^a-z0-9]", "", word.lower())


def locate(marked, joined, starts):
    """The positions of the words of a marked text. Spaces and signs are ignored, because the PDF and CUAD's text differ in them."""
    text = letters(marked)
    at = joined.find(text)
    if at < 0: return None
    return {starts[i] for i in range(at, at + len(text))}


def question(qa):
    """The name and the explanation that CUAD gives for the clause."""
    return qa["id"].rsplit("__", 1)[1] + " " + qa["question"].split("Details:")[-1]


def one_contract(item):
    """(one row per version and marked text, marked texts not located, pieces per version, words)"""
    title, contract, path = item
    blocks = reader.parse(str(path))
    words = " ".join(block.text for block in blocks).split()
    cleaned = [letters(word) for word in words]
    joined, starts = "".join(cleaned), [n for n, word in enumerate(cleaned) for _ in word]
    marked, lost = [], 0
    for qa in contract["qas"]:
        for answer in qa["answers"]:
            if len(answer["text"].split()) < SHORTEST: continue
            place = locate(answer["text"], joined, starts)
            if place: marked.append((qa, place))
            else: lost += 1
    rows = []
    for version, cut in VERSIONS.items():
        pieces = [p for p in cut(blocks, words) if p[1] > p[0]]
        index = reader.Index([" ".join(words[a:b]) for a, b in pieces])
        for qa, place in marked:
            order = list(dict.fromkeys(n for a, b in (pieces[number] for number, _ in index.search(question(qa), 100)) for n in range(a, b)))
            row = {"contract": title, "clause": qa["id"].rsplit("__", 1)[1], "version": version, "words": len(place)}
            for budget in BUDGETS: row[f"found_{budget}"] = int(len(place & set(order[:budget])) >= FOUND * len(place))
            rows.append(row)
    return rows, lost, {v: len(cut(blocks, words)) for v, cut in VERSIONS.items()}, len(words)


def scans():
    """The 10 shortest contracts as pictures without text, to test the OCR. Made by make_scans.py."""
    folder = fetch.DATA / "scans"
    return [(title, contract, folder / path.name) for title, contract, path in fetch.sample() if (folder / path.name).exists()]


def difference(rows, a, b, column, rounds=2000):
    """Points of a over b, with the 95% range of drawing other contracts."""
    by = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["version"] == a: by[r["contract"]][0] += r[column]; by[r["contract"]][1] += 1
        if r["version"] == b: by[r["contract"]][0] -= r[column]
    values, rng = list(by.values()), random.Random(0)
    share = lambda drawn: 100 * sum(d for d, _ in drawn) / sum(n for _, n in drawn)
    drawn = sorted(share(rng.choices(values, k=len(values))) for _ in range(rounds))
    return share(values), drawn[int(.025 * rounds)], drawn[int(.975 * rounds)]


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool: results = list(pool.map(one_contract, scans() if "scans" in sys.argv else fetch.sample()))
    rows = [row for r in results for row in r[0]]
    total = len(rows) // len(VERSIONS)
    print(f"{len(results)} contracts, {total} marked texts located, {sum(r[1] for r in results)} not located in the PDF text\n")
    print(f"{'version':32}{'words/piece':>12}" + "".join(f"{b:>8}" for b in BUDGETS))
    for version in VERSIONS:
        own = [r for r in rows if r["version"] == version]
        size = sum(r[3] for r in results) / sum(r[2][version] for r in results)
        print(f"{version:32}{size:12.0f}" + "".join(f"{100 * sum(r[f'found_{b}'] for r in own) / total:7.1f}%" for b in BUDGETS))
    print(f"\nclauses by heading and number, against each one, {MAIN} words shown (points, 95% range)")
    for version in list(VERSIONS)[:-1]: print(f"{version:32}{'%+.1f (%+.1f to %+.1f)' % difference(rows, 'clauses, by heading and number', version, f'found_{MAIN}')}")
    with open("results-scans.csv" if "scans" in sys.argv else "results.csv", "w", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
