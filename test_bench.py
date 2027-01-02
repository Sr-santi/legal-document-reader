"""uv run --group bench python test_bench.py   (calls no model)"""
import bench


def test_decide():
    assert bench.decide([["not", "may_share"]], "may_share") == "Contradiction"
    assert bench.decide([["implies", "employee", "may_share"], "employee"], "may_share") == "Entailment"
    assert bench.decide([], "may_share") == "NotMentioned"
    assert bench.decide([["<=", "deposit", 2]], [">=", "deposit", 3]) == "Contradiction"
    assert bench.decide(["a", ["not", "a"]], "b") == "not decided"  # rules that contradict each other prove anything
    assert bench.decide(["not", "may_share"], ["may_share"]) == "Contradiction"  # two ways in which the model writes the same
    for wrong in (["xor", "a", "b"], [">", "a", "b", "c"], {"a": 1}, None): assert bench.decide([wrong], "a") == "not decided", wrong


def test_statements(): assert bench.FACTS.keys() == bench.STATEMENTS_ES.keys()


def test_scores():
    rows = [dict(gold=g, answer=a) for g, a in (("Contradiction", "Contradiction"), ("Contradiction", "NotMentioned"), ("Entailment", "Contradiction"), ("Entailment", "Entailment"))]
    assert bench.accuracy(rows) == .5 and bench.f1(rows, "Contradiction") == .5
    two = [row | {"id": f"1/{name}"} for row, name in zip(rows, ("nda-1", "nda-1", "nda-2", "nda-2"))]
    assert abs(bench.f1_paper(two, "Contradiction") - (2 / 3 + 0) / 2) < 1e-9


if __name__ == "__main__":
    test_decide()
    test_statements()
    test_scores()
    print("ok")
