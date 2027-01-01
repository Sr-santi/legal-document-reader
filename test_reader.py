"""python test_reader.py"""
import reader
from reader import Block, split


def block(text, kind="paragraph"): return Block(1, kind, text, {})


def test_split():
    blocks = [block("AGREEMENT", "heading"), block("Between A and B."), block("1. Payment. The client pays."), block("Within ten days."), block("Law", "heading"), block("(a) The law of Spain."), block("word " * 300)]
    clauses = split(blocks)
    assert [len(c.blocks) for c in clauses] == [2, 2, 2, 1]
    assert " ".join(c.text for c in clauses).split() == " ".join(b.text for b in blocks).split()  # nothing is lost
    text = " ".join(b.text for b in blocks).split()
    assert all(text[c.first_word] == c.text.split()[0] for c in clauses)


def test_spanish():
    found = reader.find("examples/contrato.pdf")
    expected = {"Dates and term": "Vigencia", "Renewal": "Vigencia", "Termination": "Terminación", "Payment": "Precio", "Limit of liability": "Responsabilidad", "Confidentiality": "Confidencialidad", "Transfer of the contract": "Cesión", "Applicable law": "Ley aplicable"}
    wrong = {topic: found[topic][0].text[:60] for topic, title in expected.items() if not found[topic] or title not in found[topic][0].text}
    assert not wrong, wrong
    assert reader.find("examples/contrato.pdf", "cesion")["cesion"], "a question without accents finds the word with them"


if __name__ == "__main__":
    test_split()
    test_spanish()
    print("ok")
