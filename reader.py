"""Reads a contract, splits it into clauses, and shows where the clauses about each topic are.

python reader.py contract.pdf                      all the topics
python reader.py contract.pdf "late payment fee"   one question
"""
import base64, hashlib, html, json, re, subprocess, sys, tempfile, unicodedata
from dataclasses import dataclass
from pathlib import Path

import tantivy

CACHE = Path(__file__).parent / "data" / "parsed"
LIT = Path(sys.executable).parent / "lit"
CLAUSE_WORDS = 250  # a longer clause is cut here, at the end of a paragraph
SKIP = {"page_header", "page_footer"}
# The start of a clause: "1.", "2.3", "(a)", "Section 4", "Article IV", "Cláusula 5", "PRIMERA."
NUMBER = re.compile(r"^\W{0,3}(\d{1,2}(\.\d{1,2})*[.)]?\s|\([a-zA-Z0-9]{1,4}\)|(section|article|cl[aá]usula|art[ií]culo|secci[oó]n)\s+\w+|(primer|segund|tercer|cuart|quint|sext|s[eé]ptim|octav|noven|d[eé]cim)[ao]\b)", re.I)

TOPICS = {
    "Parties": ("agreement entered into between parties", "contrato celebrado entre las partes, comparecen, en adelante"),
    "Dates and term": ("effective date, initial term, expiration", "fecha de inicio, vigencia, plazo, duración, vencimiento"),
    "Renewal": ("renewal term, automatically renew, notice of non-renewal", "renovación, prórroga automática"),
    "Termination": ("terminate this agreement, termination notice, material breach", "terminación, resolución, rescisión del contrato, incumplimiento, preaviso"),
    "Payment": ("payment, fees, invoice, due, interest", "pago, precio, honorarios, factura, intereses de mora"),
    "Limit of liability": ("limitation of liability, consequential damages, aggregate liability", "limitación de responsabilidad, daños y perjuicios, lucro cesante"),
    "Confidentiality": ("confidential information, disclose, non-disclosure", "información confidencial, confidencialidad, divulgar"),
    "Transfer of the contract": ("assign this agreement, assignment, prior written consent", "ceder el contrato, cesión, consentimiento previo por escrito"),
    "Applicable law": ("governed by the laws, governing law, jurisdiction, arbitration", "ley aplicable, legislación, jurisdicción, tribunales, arbitraje"),
}


@dataclass
class Block:
    page: int
    kind: str
    text: str
    box: dict


@dataclass
class Clause:
    blocks: list
    first_word: int  # position in the words of the whole document

    @property
    def text(self): return "\n".join(block.text for block in self.blocks)


def block_text(block):
    if block.get("text"): return block["text"]
    return " ".join(cell.get("text", "") for row in block.get("rows", []) for cell in (row if isinstance(row, list) else row.get("cells", [])))


def parse(path):
    """The blocks of the document in reading order, without the headers and footers of each page."""
    data = Path(path).read_bytes()
    saved = CACHE / f"{hashlib.sha256(data).hexdigest()}.json"
    if not saved.exists():
        done = subprocess.run([LIT, "parse", path, "--format", "json", "--extract-blocks", "-q"], capture_output=True, text=True, timeout=600)
        if done.returncode: raise RuntimeError(f"{path} could not be read: {done.stderr}")
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_text(done.stdout)
    pages = json.loads(saved.read_text())["pages"]
    return [Block(page["page"], block["kind"], block_text(block), block["bbox"]) for page in pages for block in page.get("blocks", []) if block["kind"] not in SKIP and block_text(block).strip()]


def split(blocks, headings=True, numbers=True):
    """One piece per clause: a new one starts at a heading, at a number, or when the clause is too long."""
    clauses, current, size, position = [], [], 0, 0
    for block in blocks:
        words = len(block.text.split())
        only_headings = all(b.kind == "heading" for b in current)
        starts = (headings and block.kind == "heading" and not only_headings) or (numbers and NUMBER.match(block.text) and not only_headings)
        if current and (starts or size + words > CLAUSE_WORDS):
            clauses.append(Clause(current, position))
            position, current, size = position + size, [], 0
        current.append(block)
        size += words
    if current: clauses.append(Clause(current, position))
    return clauses


def plain(text):
    """Small letters without accents, so that "cesion" finds "Cesión"."""
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def language(text):
    words = re.findall(r"\w+", plain(text))
    return "es" if sum(w in {"el", "la", "los", "las", "del", "que", "por"} for w in words) > sum(w in {"the", "of", "and", "to", "shall", "by"} for w in words) else "en"


class Index:
    """Keyword search (BM25) over pieces of text."""
    def __init__(self, texts):
        name = {"en": "english", "es": "spanish"}[language(" ".join(texts))]
        analyzer = tantivy.TextAnalyzerBuilder(tantivy.Tokenizer.simple()).filter(tantivy.Filter.lowercase()).filter(tantivy.Filter.stopword(name)).filter(tantivy.Filter.stemmer(name)).filter(tantivy.Filter.ascii_fold()).build()
        schema = tantivy.SchemaBuilder().add_text_field("text", tokenizer_name="legal").add_unsigned_field("number", stored=True).build()
        self.index = tantivy.Index(schema)
        self.index.register_tokenizer("legal", analyzer)
        writer = self.index.writer(heap_size=15_000_000, num_threads=1)
        for number, text in enumerate(texts): writer.add_document(tantivy.Document(text=text, number=number))
        writer.commit()
        self.index.reload()

    def search(self, question, limit=5):
        """[(number of the piece, score)], the best first."""
        words = " ".join(re.findall(r"\w+", question.lower()))
        if not words: return []
        searcher = self.index.searcher()
        return [(searcher.doc(address)["number"][0], score) for score, address in searcher.search(self.index.parse_query(words, ["text"]), limit).hits]


def find(path, question=None, limit=3):
    """{topic or question: [clauses]}"""
    clauses = split(parse(path))
    if not clauses: raise ValueError(f"{path} has no text")
    index = Index([clause.text for clause in clauses])
    spanish = language(" ".join(clause.text for clause in clauses)) == "es"
    questions = {question: question} if question else {topic: words[spanish] for topic, words in TOPICS.items()}
    return {name: [clauses[number] for number, _ in index.search(words, limit)] for name, words in questions.items()}


def page_images(path, pages):
    """{page: PNG}"""
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([LIT, "screenshot", path, "--target-pages", ",".join(map(str, sorted(pages))), "--dpi", "110", "-o", folder, "-q"], check=True, capture_output=True, timeout=300)
        return {int(re.findall(r"\d+", image.stem)[-1]): image.read_bytes() for image in Path(folder).glob("*.png")}


def page_sizes(path):
    saved = json.loads((CACHE / f"{hashlib.sha256(Path(path).read_bytes()).hexdigest()}.json").read_text())
    return {page["page"]: (page["width"], page["height"]) for page in saved["pages"]}


def report(path, found):
    """A page with the best clause of each topic marked on the picture of the contract."""
    best = {name: clauses[0] for name, clauses in found.items() if clauses}
    images, sizes, parts = page_images(path, {c.blocks[0].page for c in best.values()}), page_sizes(path), []
    for name, clauses in found.items():
        if not clauses:
            parts.append(f"<section><h2>{html.escape(name)}</h2><p>Not found.</p></section>")
            continue
        page = clauses[0].blocks[0].page
        width, height = sizes[page]
        marks = "".join(f'<rect x="{b.box["x"]}" y="{b.box["y"]}" width="{b.box["width"]}" height="{b.box["height"]}"/>' for b in clauses[0].blocks if b.page == page)
        picture = base64.b64encode(images[page]).decode()
        others = ", ".join(map(str, sorted({c.blocks[0].page for c in clauses[1:]} - {page})))
        parts.append(f'<section><div><h2>{html.escape(name)}</h2><p>Page {page}{f". Also look at page {others}" if others else ""}</p><blockquote>{html.escape(clauses[0].text)}</blockquote></div>'
                     f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Page {page} with the clause marked"><image href="data:image/png;base64,{picture}" width="{width}" height="{height}"/>{marks}</svg></section>')
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{html.escape(Path(path).name)}</title>
<style>body{{font:16px/1.5 system-ui;max-width:1100px;margin:auto;padding:24px;background:#fff;color:#222}}section{{display:grid;grid-template-columns:1fr 1fr;gap:24px;border-top:1px solid #ccc;padding:24px 0}}
blockquote{{margin:0;white-space:pre-wrap}}svg{{width:100%;border:1px solid #ccc}}rect{{fill:#ffd400;fill-opacity:.35;stroke:#b38600}}@media(max-width:700px){{section{{grid-template-columns:1fr}}}}</style>
<h1>{html.escape(Path(path).name)}</h1><p>These are the clauses that look closest to each topic. A search can miss a clause: read the contract before deciding. This is not legal advice.</p>{"".join(parts)}</html>"""


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3): sys.exit(__doc__)
    results = find(*sys.argv[1:])
    for topic, clauses in results.items():
        print(f"\n## {topic}")
        for clause in clauses or []: print(f"page {clause.blocks[0].page}: {' '.join(clause.text.split())[:160]}")
        if not clauses: print("not found")
    target = Path("data") / f"{Path(sys.argv[1]).stem}.html"
    target.parent.mkdir(exist_ok=True)
    target.write_text(report(sys.argv[1], results))
    print(f"\nPages with the clauses marked: {target}")
