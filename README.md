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

## Data set: rental laws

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

## Second experiment: are the answers of a model right?

**A document is never translated.** It is read, analysed and quoted in the language in which it was written. Only the conversation with the user is in the language of the user.

**Our benchmark** is this set of questions with known answers. **Our evaluation** is `bench.py`: it asks the questions, compares the answers, and gives the scores below.

| Part | Questions | Documents | Who wrote the answers |
|:--|--:|:--|:--|
| [ContractNLI](https://stanfordnlp.github.io/contract-nli/): does the contract support, contradict or not mention a statement? | 1,020 | 60 real confidentiality agreements (NDAs), English | The authors of ContractNLI |
| [DeonticBench](https://huggingface.co/datasets/gydou/DeonticBench), housing: yes or no | 150 | Laws of 47 states and territories of the US, English | The authors of DeonticBench |
| Our clauses: is it valid under the law of that place and date? | 30 | Laws of Spain and Colombia, Spanish (20), and England, English (10) | Us. **Not reviewed yet** |

**Procedure.** One model, DeepSeek V4.1 Flash (version 1214), 1 January 2027. The prompts were adjusted on 20 other contracts. "Solver" means that the model writes the rules of the contract and Z3 decides.

| Score, in the language of the document | Model | Model and solver |
|:--|--:|--:|
| Right answers about contracts | **79.7%** | 76.4% |
| Cites a correct sentence, when the answer is right | 98.9% | 98.4% |
| Contradictions found | 73 of 99 | 62 of 99 |
| Real among its contradiction warnings | 73 of 147 | 62 of 99 |
| Contradictions, both things together (F1) | 0.593 | 0.626 |

Always choosing the most common answer would be right 46.5% of the time.

| Right answers about laws | Without the law | With the law |
|:--|--:|--:|
| States of the US | 72.0% | **88.0%** |
| Spain, Colombia and England | 25 of 30 | **29 of 30** |

**A user who asks in Spanish about a document in English**

| Right answers | Asks in English | Asks in Spanish | Asks in Spanish, and we translate the question first |
|:--|--:|--:|--:|
| Contracts | 79.7% | 80.0% | 80.2% |
| States of the US | 88.0% | 86.0% | 84.0% |

**Results**
- **Giving the law to the model helps clearly:** 16.0 points more in the states of the US (95% range: 8.7 to 23.4).
- **The user can ask in Spanish about a document in English.** We found no clear loss: +0.3 points in contracts (-1.4 to +1.9) and -2.0 in laws (-6.4 to +2.6).
- **Translating the question first does not help clearly:** +0.5 points in contracts (-1.1 to +2.0) and -4.0 in laws (-8.8 to +1.3), against asking in English.
- **The solver does not give better answers:** -3.3 points (-6.9 to +0.1). Often the model writes a condition and does not connect it with the rest, so the solver cannot conclude anything. It gives fewer false warnings of contradiction, but it also misses more.
- **The solver can work as a second opinion.** The two agree in 80.4% of the answers, and then 85.9% are right. When they do not agree, the model is right in 54.5%: those are the ones to review first.

**Limits**
- **There is no contract written in Spanish yet.** We did not find a public set with answers that we can download. In Spanish we only measure 20 clauses against two laws.
- We did not measure a user who asks in English about a document in Spanish, or if the explanation in the language of the user is clear.
- **Contradictions are still weak:** half of the warnings of the model are false.
- The questions of the US in Spanish were translated by the same model, and the ones that we translate first go through two translations.
- Our clauses are few and easy: the model knows most of them from memory.
- The facts that each statement means for the solver were written by hand. A new kind of contract needs new ones.
- We used 60 of the 123 test contracts to keep the cost low. The best result in the paper of ContractNLI, with a trained model and all the contracts, is 88.5%, so the two numbers cannot be compared exactly.
- A quote counts only if it is copied exactly. Some quotes of our clauses fail because they join real parts of the law with "...".

An earlier version translated the contracts to Spanish. We removed it, because a translated contract is not what the user signed.

Repeat it (the code stops at $1.98; all our runs together cost $1.85):

```sh
uv run --group bench python bench.py report    # the tables, from results-benchmarks.csv, free
uv run --group bench python bench.py test      # needs OPENROUTER_API_KEY and the data
uv run --group bench python test_bench.py
```

The data goes in `data/contract-nli/contract-nli.zip` ([download](https://stanfordnlp.github.io/contract-nli/resources/contract-nli.zip)) and `data/deonticbench/housing.parquet` ([download](https://huggingface.co/datasets/gydou/DeonticBench/resolve/main/housing/whole-00000-of-00001.parquet)). Create also the folder `data/answers`.

We also checked [CLAUSE](https://github.com/clause-legal/clause-legal.github.io), a set of contracts with inserted contradictions, and did not use it. In 12 random cases out of 545 we did not find a clear contradiction.

## What comes next

The [plan](docs/PLAN.md): write the rules of the contract with a quote for each one, and warn when a change contradicts another clause. Not built yet.

## Licences

- **The code of this repository** is under [Apache 2.0](LICENSE).
- **OCRia-nano-1.5** is not completely open. It is free for research, personal use, and companies under US$2M in both revenue and funding. It cannot be used in a product that competes with LlamaParse or LlamaCloud. Read [its licence](https://huggingface.co/llamaindex/OCRia-nano/blob/main/LICENSE) before any commercial use. The model is downloaded by you and is not in this repository.
- **The laws** are official texts. Source of the Spanish law: Agencia Estatal Boletín Oficial del Estado (https://www.boe.es). Source of the Colombian law: SUIN-Juriscol, Ministerio de Justicia y del Derecho. Source of the English law: legislation.gov.uk, © Crown and database right, [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). They come through Legalize, are not in this repository, and are not an official version.
- **ContractNLI** is from Hitachi America, Ltd. and **DeonticBench** from its authors, both with licence CC BY 4.0. They are not in this repository; `results-benchmarks.csv` has only their identifiers and labels.
- **CUAD** is from The Atticus Project, licence CC BY 4.0. It is not in this repository either.
