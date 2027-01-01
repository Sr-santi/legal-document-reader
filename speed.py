"""Measures where the time goes, to decide what to make faster.

uv run --with z3-solver python speed.py     needs the contracts of fetch.py
"""
import random, shutil, statistics, subprocess, time

from z3 import And, Bool, Implies, Int, Solver, sat, unsat

import fetch, reader

reader.LIT = shutil.which("lit")  # "uv run --with" starts Python from another folder


def median_ms(action, times=5):
    taken = []
    for _ in range(times):
        start = time.perf_counter()
        action()
        taken.append(1000 * (time.perf_counter() - start))
    return statistics.median(taken)


def solver(rules, seed=0):
    """Invented rules ("if this condition holds, this must happen before that day"), then a change that contradicts one."""
    rng, checker = random.Random(seed), Solver()
    checker.set(unsat_core=True)
    conditions, periods = [Bool(f"condition{i}") for i in range(12)], [Int(f"period{i}") for i in range(8)]
    for period in periods: checker.add(period >= 1, period <= 365)
    for number in range(rules):
        action = rng.randrange(rules // 2)
        checker.assert_and_track(Implies(And(rng.choice(conditions), Bool(f"done{action}")), Int(f"day{action}") <= rng.randrange(60, 400) + rng.choice(periods)), f"rule{number}")
    assert checker.check() == sat
    return checker


def change(checker):
    done, day = Bool("done1"), Int("day1")
    checker.push()
    checker.assert_and_track(And(done, day <= 30), "old rule")
    checker.assert_and_track(And(done, day >= 900), "changed rule")
    assert checker.check() == unsat and {str(rule) for rule in checker.unsat_core()} == {"old rule", "changed rule"}
    checker.pop()


if __name__ == "__main__":
    contracts = sorted((max(block.page for block in reader.parse(str(path))), str(path)) for _, _, path in fetch.sample())
    pages, path = contracts[len(contracts) // 2]
    found = reader.find(path)
    print(f"Contract of {pages} pages (the middle one of {len(contracts)}), median of 5 times, in milliseconds")
    for name, action in {
        "read the pages, first time": lambda: subprocess.run([reader.LIT, "parse", path, "--format", "json", "--extract-blocks", "-q"], check=True, capture_output=True),
        "split, index and search 9 topics": lambda: reader.find(path),
        "draw the pages with the marks": lambda: reader.report(path, found),
        "solver: load and check 200 rules": lambda: solver(200),
        "solver: load and check 1,000 rules": lambda: solver(1000),
    }.items(): print(f"{median_ms(action):8.1f}  {name}")
    checker = solver(200)
    print(f"{median_ms(lambda: change(checker)):8.1f}  solver: check one change against 200 rules already loaded")
