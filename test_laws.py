"""python test_laws.py   (no downloads)"""
import json

import laws

OLD = "# Ley\n###### Artículo 9. Plazo.\nDuración mínima de tres años.\n> nota del editor: diez años\n###### Artículo 10. Otro.\nIgual.\n"
NEW = OLD.replace("tres años", "cinco años").replace("diez", "veinte") + "###### Artículo 10 bis. Nuevo.\nTexto.\n"


def version(text, date): return {"published": date, "effective": date, "reform": "r", "commit": "c", "articles": laws.articles(text)}


def test_changes():
    history = [version(OLD, "2013-06-06"), version(NEW, "2019-03-06")]
    found = [(row["article"], row["kind"], row["period_changed"]) for row in laws.changes("es-rental", history)]
    assert found == [("9", "changed", True), ("10 bis", "new", False)], found
    assert "tres años" in laws.in_force(history, "2019-03-05")["articles"]["9"]
    assert "cinco años" in laws.in_force(history, "2019-03-06")["articles"]["9"]


def test_colombian_headings():
    assert list(laws.articles("##### **Artículo 1º.** *Objeto*.\n##### **Artículo 3** º. *Forma*.\n### **CAPITULO II**\n##### **Artículo 16.** *Depósitos*.")) == ["1", "3", "16"]


def test_british_headings():
    text = "##### 3\nA payment.\n## SCHEDULE 1\n#### Rent\n##### 1\nRent."
    assert list(laws.articles('country: "uk"\n' + text)) == ["section 3", "schedule 1 paragraph 1"] and not laws.articles(text)


def test_same_clause_other_date():
    clauses = {clause["id"]: clause for clause in json.loads((laws.HERE / "law-clauses.json").read_text())}
    for one, other in (("es-04", "es-05"), ("es-06", "es-07")):
        assert clauses[one]["clause"] == clauses[other]["clause"] and clauses[one]["answer"] != clauses[other]["answer"]


if __name__ == "__main__":
    test_changes()
    test_colombian_headings()
    test_british_headings()
    test_same_clause_other_date()
    print("ok")
