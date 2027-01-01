"""Downloads the contracts of the test: a fixed random sample of CUAD (CC BY 4.0)."""
import json, random, re, urllib.parse, urllib.request
from pathlib import Path

BASE = "https://huggingface.co/datasets/theatticusproject/cuad/resolve/main/"
TREE = "https://huggingface.co/api/datasets/theatticusproject/cuad/tree/main?recursive=true&limit=1000"
DATA = Path(__file__).parent / "data" / "cuad"
SAMPLE, SEED = 50, 7


def key(name): return re.sub(r"[^a-z0-9]", "", name.lower())


def download(url, path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url) as response: path.write_bytes(response.read())
    return path


def sample():
    """[(title, contract with its marked clauses, path of the PDF)]"""
    contracts = json.loads(download(BASE + "CUAD_v1/CUAD_v1.json", DATA / "CUAD_v1.json").read_text())["data"]
    files = json.loads(download(TREE, DATA / "tree.json").read_text())
    pdfs = {key(Path(f["path"]).stem): f["path"] for f in files if "full_contract_pdf" in f["path"] and f["path"].lower().endswith(".pdf")}
    known = sorted((c for c in contracts if key(c["title"]) in pdfs), key=lambda c: c["title"])
    chosen = random.Random(SEED).sample(known, SAMPLE)
    return [(c["title"], c["paragraphs"][0], download(BASE + urllib.parse.quote(pdfs[key(c["title"])]), DATA / "pdf" / f"{key(c['title'])}.pdf")) for c in chosen]


if __name__ == "__main__":
    print(len(sample()), "contracts in", DATA)
