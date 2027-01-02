# Legal document reader

Give it a contract in English or Spanish (PDF or scan). It splits the contract into clauses, finds the ones about nine topics (payment, termination, liability, and others), and marks them on a picture of the page.

The reader runs on a normal computer, without a GPU or a paid API, and the contract never leaves the computer. Only the second experiment below uses a paid model, with public contracts. **It is an experiment, not legal advice:** it can miss a clause.

## Use it

```sh
uv sync
uv run lit models pull ocria-nano      # once, about 60 MB
uv run python reader.py examples/contrato.pdf
uv run python reader.py contract.pdf "late payment fee"
```

It prints the clauses and writes a page in `data/` with each one marked. Ask in the language of the contract.

## How it works

1. **Read.** [LiteParse](https://github.com/run-llama/liteparse) and [OCRia-nano-1.5](https://huggingface.co/llamaindex/OCRia-nano) give each heading, paragraph and table with its position on the page.
2. **Split.** A new clause starts at a heading or at a number such as "2.1", "(a)" or "TERCERA".
3. **Search.** Keyword search (BM25, with [tantivy](https://github.com/quickwit-oss/tantivy-py)) finds the clauses closest to each topic.
4. **Show.** The clause is marked on the page.

## First experiment: is it better to split by clause?

**Procedure.** 50 random contracts from [CUAD](https://huggingface.co/datasets/theatticusproject/cuad), where lawyers marked the important texts: 1,015 marked texts of 8 words or more. Every version reads the same text, uses the same search, and may show 500 words per question. A marked text is found when 80% of its words are shown.

| How the contract is split | Marked texts found |
|:--|--:|
| Equal pieces of 100 words | 42.1% |
| Equal pieces of 250 words (baseline) | 44.4% |
| Equal pieces of 250 words, half shared with the next | 44.8% |
| One piece per paragraph | 51.5% |
| Clauses, by number only | 52.9% |
| Clauses, by heading only | 52.1% |
| **Clauses, by heading and number** | **53.6%** |

**Results**
- **Splitting by clause finds 9.2 points more than the baseline** (95% range: 6.1 to 12.3).
- **Most of the gain comes from respecting the paragraphs.** Clauses are only 2.1 points better than paragraphs (0.2 to 4.2). Headings and numbers together are not clearly better than one of them alone.
- **Scans lose little in a small test.** For the 10 shortest contracts turned into pictures, it found 84% of 45 texts, against 82% with the original PDFs. That is a difference of one text. Real scans can be worse.

**Limits**
- Almost half of the marked texts are still missed with 500 words. Keyword search is the weak part.
- The version with shared pieces was added after seeing the first results, to make the comparison harder.
- 20 marked texts were not located in the PDF text and are not counted.
- The questions are in English. Spanish has only one invented contract, `examples/contrato.pdf`, as a check.
- It does not measure how much LayoutNet, the layout model, adds over simpler rules to find paragraphs.

Repeat it:

```sh
uv run python fetch.py                               # 50 contracts, 10 MB, and the marks, 40 MB
uv run python experiment.py                          # results.csv
uv run --with "pillow<13" python make_scans.py
uv run python experiment.py scans                    # results-scans.csv
uv run python test_reader.py
```

## Examples: rental laws

**These are examples to build and test the code, not a benchmark.** We wrote the clauses and their answers, so they do not count in any score.

Three laws from [Legalize](https://github.com/legalize-dev/legalize), which saves each reform of a law as a dated commit: the rental laws of Spain (Ley 29/1994), Colombia (Ley 820 of 2003) and England (Tenant Fees Act 2019).

| Part | What it has | Where |
|:--|:--|:--|
| Real changes | 160 articles of the law of Spain before and after a reform. In 71 of them a period changes, such as "3 years" | `data/laws/changes.jsonl`, made by `laws.py` |
| Clauses against the law | 30 invented clauses, each in the language of its law, with the answer and the exact quote: 15 invalid, 11 valid, 4 changed by the law | [law-clauses.json](law-clauses.json) |

"Changed by the law" means that the clause is allowed, but the law completes it. For example, a rental of one year in Spain can be extended by the tenant up to 5 years. Two clauses appear twice with different dates, because the law changed and so does the answer.

```sh
uv run python laws.py        # downloads 5 MB, writes the changes and checks each quote
uv run python test_laws.py
```

**Checks.** Each quote is in the law that applied on the date of the contract. The 40 articles of Spain in force in 2013 and in 2023 are the same as in the official page of the BOE. The quotes of Colombia are also in the text of the Senado and of Función Pública.

**Limits**
- **No lawyer has reviewed the answers yet.** They are only about these three laws, and not about regional rules, decrees or court decisions.
- From Colombia and England we only use the text in force. The history of Colombia in Legalize has gaps, and the versions of the English law only change the format.
- Spain approved, cancelled and approved again a large reform between 30 September and 7 October 2026, so 97 of the 160 changes are from those days. Results must be shown by reform, and not only as one total.

## Review screen (prototype)

Open [`review/index.html`](review/index.html) in a browser. It shows three public contracts of ContractNLI with the saved answers of the model:

- Each note is next to its clause, and opens the exact sentence that it cites.
- A warning is **confirmed** or **to check**, and a person marks it as valid or false, with a comment.
- An accepted change shows on a copy, as before and after. These changes are examples written by hand.
- The contract stays in its language. The screen is in English or Spanish.

The look follows [Papers with Code](https://paperswithcode.co/). The decisions stay in the browser. It does not read a new contract yet.

## Second experiment: are the answers of a model right?

**The score uses only published benchmarks.** Nobody in this project wrote their questions or their answers.

| Benchmark | What it asks | Who decided the answers |
|:--|:--|:--|
| [ContractNLI](https://arxiv.org/abs/2110.01799) (Findings of EMNLP 2021), test set | 123 confidentiality agreements (NDAs), 17 statements each: does the contract support, contradict or not mention it? | A language researcher with trained helpers. Paralegals reviewed the statements. Not lawyers |
| [DeonticBench](https://arxiv.org/abs/2604.04443), housing (v2.0) | 759 yes or no questions about the housing laws of the states of the US, 70 of them hard | Taken from Housing Statute QA, and checked again by the authors |
| [Mind the Gap](https://proceedings.mlr.press/v356/manrique26a.html) (AI for Law workshop, ICML 2026) | 458 exam questions in Spanish with four options: Bolivia, Colombia and Puerto Rico | The question bank of the judiciary of Bolivia, practice booklets for the exam of lawyers of Colombia, and materials of the bar exam board of Puerto Rico |
| [SpaLawEx](https://huggingface.co/datasets/LenguajeNaturalAI/SpaLawEx) (used in [La Leaderboard](https://arxiv.org/abs/2507.00999)) | 119 exam questions in Spanish with four options: Spain | The exams to become a lawyer in Spain, 2022 and 2023 |

**A document is never translated.** It is read, analysed and quoted in the language in which it was written. Only the conversation with the user is in the language of the user.

**Procedure.** One model, DeepSeek V4.1 Flash (version 1214), 1 January 2027, one answer per question. The prompts were adjusted on 20 development contracts of ContractNLI. The scores use the formulas of each paper.

| Published test | Our result | Best result in its paper |
|:--|--:|--:|
| ContractNLI, right answers | **81.0%** (95% range: 79.4 to 82.5) | 88.5% |
| ContractNLI, contradictions (F1) | **0.231** | 0.389 |
| ContractNLI, supported statements (F1) | **0.752** | 0.855 |
| DeonticBench housing, hard questions (macro F1) | **62.9** (50.6 to 74.2) | 72.6 |
| DeonticBench housing, all the questions (macro F1) | **88.4** | Not in the paper |
| Mind the Gap, right answers | **82.5%** (79.0 to 86.0) | 79.7% |
| SpaLawEx, right answers | **84.0%** (77.3 to 89.9) | We did not find one |

- **In contracts and US housing, the model is below the best published results.** The best ones of ContractNLI were trained for that task with 423 contracts, and ours was not trained. The best one of DeonticBench writes a program with examples in the prompt; ours answers directly.
- **In the exams in Spanish, it is at the level of the best published result.** By country: Bolivia 82.5%, Colombia 82.6%, Puerto Rico 82.9%. The exams measure what the model knows about law, not how it reads a contract: it did not see the law. The paper tested older models, with another prompt.
- **The citations are good:** when the answer about a contract is right, it cites a correct sentence 98.7% of the time. The paper of ContractNLI measures citations in another way, so we cannot compare.
- **Contradictions are the weak part.** It finds 159 of 220, but gives 281 warnings: 122 are wrong according to the benchmark.

### Fewer false warnings: reading each contradiction again

The model reads the contract again only for the contradictions that it found, and can take them back. We chose the instructions with the 61 development contracts, and then ran the 123 test contracts once.

| 123 test contracts | Real contradictions found | Wrong warnings | Warnings that are right | F1 of the paper |
|:--|--:|--:|--:|--:|
| One reading | **159** of 220 | 122 | 57% | **0.231** |
| With the second reading | 137 of 220 | **72** | **66%** | 0.178 |

- **It is a trade, not a better score.** It removes 50 wrong warnings and loses 22 real contradictions. Counting all the answers together, the F1 does not change (0.635 and 0.639).
- **So the tool should not delete a warning.** It can show two levels: 209 confirmed (66% right) and 72 to check (31% right).
- **Some warnings that count as wrong look right to us.** For example, a contract says "The contractor will not retain any copies", and the benchmark says that it does not mention whether copies can be kept. We did not change any answer of the benchmark.

### Our extra measurements

They use a part of the same questions (60 contracts, 150 questions about laws). Nobody has published them, so they only compare our own options.

| Right answers | Contracts | Laws |
|:--|--:|--:|
| Model, with the contract or the law | 79.7% | 88.0% |
| Without the text of the law | | 72.0% |
| Model and solver: the model writes the rules and Z3 decides | 76.4% | |
| The user asks in Spanish, the document is in English | 80.0% | 86.0% |
| The same, and we translate the question first | 80.2% | 83.9% |

- **Giving the law to the model helps clearly:** 16.0 points more (95% range: 9.2 to 23.6).
- **The user can ask in Spanish about a document in English.** We found no clear loss: +0.3 points in contracts (-1.4 to +1.9) and -2.0 in laws (-6.4 to +2.6).
- **The solver does not give better answers:** -3.3 points (-6.9 to +0.1). It can work as a second opinion: when the two agree (80.4%), 85.9% are right. When they do not, the model is right in 54.5%.

**Limits**
- **No benchmark in Spanish with contracts.** We did not find a public one: the exams only measure legal knowledge.
- The model may have seen these public benchmarks during its training, and then the scores would be too good.
- When a statement has no contradiction in the test and the model warns of none, its F1 counts as 0. The paper does not say what it does.
- We wrote the Spanish statements about contracts, and the same model translated the questions about laws.
- The facts that each statement means for the solver were written by hand.

Repeat it:

```sh
uv run --group bench python bench.py report    # the tables, from results-benchmarks.csv, free
cp .env.example .env                           # then write your OPENROUTER_API_KEY in .env
uv run --env-file .env --group bench python bench.py test      # paid, needs the key and the data
uv run --group bench python test_bench.py
```

The data goes in `data/`: `contract-nli/contract-nli.zip` ([download](https://stanfordnlp.github.io/contract-nli/resources/contract-nli.zip)), `deonticbench/housing.parquet` ([download](https://huggingface.co/datasets/gydou/DeonticBench/resolve/main/housing/whole-00000-of-00001.parquet)) and `deonticbench/housing-hard.parquet` ([download](https://huggingface.co/datasets/gydou/DeonticBench/resolve/main/housing/hard-00000-of-00001.parquet)). The exams are `exams-latam/{bolivia,colombia,puertorico}.json` ([download](https://github.com/Ruframapi/ICML-AI4Law-Paper/tree/HEAD/Questions), files `*_banco_de_preguntas_completo.json`, without a licence) and `exams-spain/spalawex.parquet` ([download](https://huggingface.co/datasets/LenguajeNaturalAI/SpaLawEx/resolve/main/data/train-00000-of-00001.parquet), CC BY-NC-SA 4.0). We do not copy their questions here. Create also the folder `data/answers`.

We also checked [CLAUSE](https://github.com/clause-legal/clause-legal.github.io), a set of contracts with inserted contradictions, and did not use it. In 12 random cases out of 545 we did not find a clear contradiction.

## What comes next

The [plan](docs/PLAN.md): write the rules of the contract with a quote for each one, and warn when a change contradicts another clause. Not built yet.

## Licences

- **The code of this repository** is under [Apache 2.0](LICENSE).
- **OCRia-nano-1.5** is not completely open. It is free for research, personal use, and companies under US$2M in both revenue and funding. It cannot be used in a product that competes with LlamaParse or LlamaCloud. Read [its licence](https://huggingface.co/llamaindex/OCRia-nano/blob/main/LICENSE) before any commercial use. The model is downloaded by you and is not in this repository.
- **The laws** are official texts. Source of the Spanish law: Agencia Estatal Boletín Oficial del Estado (https://www.boe.es). Source of the Colombian law: SUIN-Juriscol, Ministerio de Justicia y del Derecho. Source of the English law: legislation.gov.uk, © Crown and database right, [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). They come through Legalize, are not in this repository, and are not an official version.
- **ContractNLI** is from Hitachi America, Ltd. and **DeonticBench** from its authors, both with licence CC BY 4.0. They are not in this repository; `results-benchmarks.csv` has only their identifiers and labels.
- **CUAD** is from The Atticus Project, licence CC BY 4.0. It is not in this repository either.
