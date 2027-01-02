"""Builds a small data set from the rental laws of Spain, Colombia and England, as saved by Legalize: each reform is a dated commit.

python laws.py     downloads the versions to data/laws and writes changes.jsonl: each article before and after a reform

It also checks law-clauses.json: each quote must be in the law that applied on the date of the contract.
"""
import json, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data" / "laws"
LAWS = json.loads((HERE / "law-versions.json").read_text())  # the exact commits, so that everybody builds the same data
ARTICLE = re.compile(r"#{2,6}\W*Art[ií]culo\W*(\d+)(?:\W*\b(bis|ter)\b)?", re.I)
SECTION, SCHEDULE = re.compile(r"##### (\d+[A-Z]*)\n"), re.compile(r"## (SCHEDULE \d+[A-Z]*)\n")  # the headings of a British law
NUMBER = r"(?:\d+|un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|quince|veinte|treinta)"
PERIOD = re.compile(rf"\b{NUMBER}\b(?: \(\d+\))? (?:primer[oa]s )?(?:años?|mes(?:es)?|días?|mensualidad(?:es)?)\b", re.I)


def get(url):
    with urllib.request.urlopen(url, timeout=60) as response: return response.read().decode()


def articles(text):
    """{number: text} of each article, without the editor's notes (lines that start with ">")."""
    found, schedule, british = {}, "", 'country: "uk"' in text
    for part in re.split(r"(?m)^(?=#{1,6} )", "\n".join(line for line in text.splitlines() if not line.startswith(">"))):
        if match := SCHEDULE.match(part): schedule = match[1].lower()
        if match := ARTICLE.match(part): name = " ".join(filter(None, match.groups())).lower()
        elif british and (match := SECTION.match(part)): name = f"{schedule} paragraph {match[1]}" if schedule else f"section {match[1]}"
        else: continue
        found[name] = re.sub(r"\s+", " ", re.sub(r"[#*\\]", "", part)).strip()
    return found


def versions(name):
    """The versions of a law with their articles, the oldest first. Colombia and England have only the last one: the history of the first has gaps, and the second only changed its format."""
    law, folder = LAWS[name], DATA / "versions" / name
    folder.mkdir(parents=True, exist_ok=True)

    def text(version):
        file = folder / f"{version['commit']}.md"
        if not file.exists(): file.write_text(get(f"https://raw.githubusercontent.com/{law['repo']}/{version['commit']}/{law['path']}"))
        return file.read_text()

    with ThreadPoolExecutor(6) as pool: texts = list(pool.map(text, law["versions"]))
    return [version | {"effective": version["effective"] or version["published"], "articles": articles(body)} for version, body in zip(law["versions"], texts)]


def in_force(history, date):
    """The version that applied on a date. When the day a reform starts is not given, we use the day it was published."""
    return [version for version in history if version["effective"] <= date][-1]


def changes(name, history):
    for before, after in zip(history, history[1:]):
        for number in sorted(before["articles"].keys() | after["articles"].keys(), key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", n)]):
            old, new = before["articles"].get(number), after["articles"].get(number)
            if old == new: continue
            periods = [sorted(period.lower() for period in PERIOD.findall(text or "")) for text in (old, new)]
            yield {"law": name, "article": number, "published": after["published"], "effective": after["effective"], "reform": after["reform"], "kind": "new" if old is None else "removed" if new is None else "changed",
                   "period_changed": bool(old and new) and periods[0] != periods[1], "before": old, "after": new, "commit": after["commit"], "official": LAWS[name]["official"]}


def check_clauses(histories):
    clauses = json.loads((HERE / "law-clauses.json").read_text())
    assert len({clause["id"] for clause in clauses}) == len(clauses)
    for clause in clauses:
        assert clause["answer"] in {"valid", "invalid", "changed by the law"}, clause["id"]
        version = in_force(histories[clause["law"]], clause["contract_date"])
        for citation in clause["citations"]: assert citation["quote"] in version["articles"][citation["article"]], f"{clause['id']}: the quote is not in article {citation['article']} of {version['published']}"
    return clauses


if __name__ == "__main__":
    if DATA.is_symlink() and not DATA.exists(): sys.exit("data/laws is a link to a disk that is not connected")
    histories = {name: versions(name) for name in LAWS}
    rows = [row for name, history in histories.items() for row in changes(name, history)]
    (DATA / "changes.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
    for name, history in histories.items():
        mine = [row for row in rows if row["law"] == name]
        print(f"{name}: {len(history)} versions, {len(history[-1]['articles'])} articles, {len(mine)} article changes ({sum(row['kind'] == 'new' for row in mine)} new, {sum(row['period_changed'] for row in mine)} change a period)")
    print(f"{len(check_clauses(histories))} clauses: every quote is in the law of its date")
