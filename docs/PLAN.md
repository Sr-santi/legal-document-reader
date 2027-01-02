# Plan

**Goal:** read a contract, turn it into a model of its rules with a quote for each one, and warn when a change contradicts the rest. A lawyer decides.

![One example from the contract to the checked change](proposal.gif)

Source of the diagram: [proposal.d2](proposal.d2). Solid border: works today. Dashed border: proposed, not built.

## What each part does

| Part | Job | State |
|:--|:--|:--|
| OCRia-nano with LayoutNet, inside LiteParse | Reads each page once: text, blocks and positions. It receives no questions | Works |
| Splitting and keyword search | Makes one piece per clause and finds the closest ones | Works |
| Language model | Understands the request, in English or Spanish, and writes the rules with their quotes | Proposed |
| Simple checks | Remove a rule if its quote is not in the contract. Check names, dates and terms | Proposed |
| Solver ([Z3](https://github.com/Z3Prover/z3)) | Finds rules that cannot hold together. It is not an AI model | Proposed |

## The contract model

- **Players** and **definitions:** who they are, and the terms with a fixed meaning.
- **Rules:** who must, may or must not do what, under which condition, and before which date.
- **Timeline and states:** for example active, payment late, terminated, and the event that moves one to another.
- **Priority:** which rule wins ("except", "notwithstanding", a later amendment). Without it, a normal exception looks like a contradiction.
- **Citations:** each item points to one or more blocks, with page, position and exact quote.

## How the rules are checked

Most of these ideas come from [Open Math Harness](https://github.com/openmathmodel/open-math-harness), which checks mathematical proofs written by AI. We take the ideas, not its code.

- **The document is never translated.** The analysis, the rules, the quotes and the proposed changes stay in the language of the document. The screen, the questions and the explanations are in the language of the user. An explanation always shows the original quote next to it. The keyword search needs the words of the document, so there the question is translated, never the contract.
- **The approved model is frozen.** A change can never replace or soften it to pass the check.
- **The original goes first.** If it already contradicts itself, we say so before any change.
- **No hidden assumptions.** Anything not written in the contract is marked, and the final check refuses it until a person accepts it.
- **Empty rules are reported.** If the condition of a rule can never happen, "no contradiction" can mean nothing.
- **Three answers:** contradiction (with its clauses), none found, or not decided. An error or a timeout is always "not decided".
- **Code writes the Z3 rules,** not the language model.

## How we measure

- **Only published and reviewed benchmarks count as a score,** complete and with their own formulas. What we write ourselves is only an example or a comparison of our own options.
- Today: ContractNLI, DeonticBench, and two sets of exams in Spanish (Mind the Gap and SpaLawEx). Next: [CUAD](https://arxiv.org/abs/2103.06268), where lawyers marked the clauses of 510 contracts. Later, when the tool writes complete answers: [Global Legal Bench](https://huggingface.co/datasets/legalbenchmarks/glb), with work designed by lawyers, 3 of its 20 tasks in Spanish.

## Steps

1. **Start the repository.** Done.
2. **Answers with citations.** Measured: [second experiment](../README.md#second-experiment-are-the-answers-of-a-model-right). Not in the reader yet.
3. **Extract the contract model** from 5 short public contracts. A person reviews each rule next to its quote.
4. **Find contradictions.** Insert known ones, and count those found and the false alarms. Compare with asking the language model alone. The first measure says that the solver is a second opinion, not the judge: it gave fewer false warnings, but not better answers. [Reading each contradiction again](../README.md#fewer-false-warnings-reading-each-contradiction-again) removes 41% of the wrong warnings and loses 14% of the real contradictions found, so warnings have two levels: confirmed and to check.
5. **Propose changes** on a copy. The original is never edited. Export a list of changes.

6. **Check the contract against the law** of its date. First measure done with the states of the US: the text of the law must always be given to the model. There are [examples](../README.md#examples-rental-laws) of Spain, Colombia and England to build the code. Here the answer can also be "changed by the law".

Later: search by meaning, contracts in Spanish, use cases.

## Review screen

A person reviews the contract on a screen. There is a [prototype](../review/index.html) with three public contracts and saved answers, in the style of [Papers with Code](https://paperswithcode.co/). Next: connect it to the reader, to open a new contract.

- **The contract on one side and the notes on the other,** aligned: each note is next to the clause that it cites, and a click goes to the exact sentence on the page.
- **Two levels of warning:** confirmed, and to check.
- **The person decides on each note:** accept, reject or comment. The progress shows what is left.
- **Proposed changes** as before and after, on a copy.
- The contract in its language, and the screen in the language of the user.

## Speed

One contract of 13 pages (the middle one of 50), on an Apple M5, median of 5 times, 1 January 2027. Repeat it with `uv run --with z3-solver python speed.py`.

| Part | Milliseconds | Written in |
|:--|--:|:--|
| Read the pages, first time | 1,492 | Rust (LiteParse) |
| Split, index and search 9 topics | 11 | Python and Rust (tantivy) |
| Draw the pages with the marks | 66 | Rust (LiteParse) and Python |
| Solver: load and check 200 invented rules | 11 | C++ (Z3) |
| Solver: check one change, rules already loaded | 0.1 | C++ (Z3) |
| Language model | Not measured | |

**Decision: no Rust rewrite now.** The slow part is already in Rust, and our Python is in steps that take about 5% of the time at most. We expect the language model to be the slowest part, and Rust does not make it faster. Move the rule checker to Rust if our own code passes 10% of the total time, or if it must run inside a browser or desktop app.

What makes it fast instead:

- **Read each contract once** and save the result (works today).
- **After a change, process only the changed clauses** and keep the solver loaded.
- **Ask the language model about several clauses at the same time.**
- **Skip the OCR when the PDF already has its text.** On this contract it saved about 0.25 of 1.44 seconds. First check that no text is lost.

The real rules will be harder for the solver than the invented ones, so we measure again in step 4.

## Limits

- "No contradiction" is only about the rules that were extracted. A wrong extraction gives a wrong check.
- Outside this part: whether a condition really happened (was it paid?), and modelling the law (step 6).

## Read before step 3

[Symboleo](https://ruor.uottawa.ca/items/bb41b2ef-3709-46b1-be30-bc44469a7e85) (contracts as obligations, powers and events), [Catala](https://arxiv.org/abs/2103.03198) (law as code, with exceptions), and [CLAUSE](https://arxiv.org/abs/2511.00340) (contracts with inserted contradictions; we checked it and do not use its labels).
