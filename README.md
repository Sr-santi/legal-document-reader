# Legal document reader

Give it a contract in English or Spanish (PDF or scan). It splits the contract into clauses, finds the ones about nine topics (payment, termination, liability, and others), and marks them on a picture of the page.

It runs on a normal computer, without a GPU or a paid API, and the contract never leaves the computer. **It is an experiment, not legal advice:** it can miss a clause.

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

Two laws from [Legalize](https://github.com/legalize-dev/legalize), which saves each reform of a law as a dated commit: the rental laws of Spain (Ley 29/1994) and Colombia (Ley 820 of 2003).

| Part | What it has | Where |
|:--|:--|:--|
| Real changes | 160 articles of the law of Spain before and after a reform. In 71 of them a period changes, such as "3 years" | `data/laws/changes.jsonl`, made by `laws.py` |
| Clauses against the law | 20 invented clauses in Spanish with the answer and the exact quote: 10 invalid, 6 valid, 4 changed by the law | [law-clauses.json](law-clauses.json) |

"Changed by the law" means that the clause is allowed, but the law completes it. For example, a rental of one year in Spain can be extended by the tenant up to 5 years. Two clauses appear twice with different dates, because the law changed and so does the answer.

```sh
uv run python laws.py        # downloads 5 MB, writes the changes and checks each quote
uv run python test_laws.py
```

**Checks.** Each quote is in the law that applied on the date of the contract. The 40 articles of Spain in force in 2013 and in 2023 are the same as in the official page of the BOE. The quotes of Colombia are also in the text of the Senado and of Función Pública.

**Limits**
- **No lawyer has reviewed the answers yet.** They are only about these two laws, and not about regional rules, decrees or court decisions.
- From Colombia we only use the text in force. Its history in Legalize has gaps: two articles disappear for some years.
- Spain approved, cancelled and approved again a large reform between 30 September and 7 October 2026, so 97 of the 160 changes are from those days. Results must be shown by reform, and not only as one total.

## What comes next

The [plan](docs/PLAN.md): write the rules of the contract with a quote for each one, and warn when a change contradicts another clause. Not built yet.

## Licences

- **The code of this repository** is under [Apache 2.0](LICENSE).
- **OCRia-nano-1.5** is not completely open. It is free for research, personal use, and companies under US$2M in both revenue and funding. It cannot be used in a product that competes with LlamaParse or LlamaCloud. Read [its licence](https://huggingface.co/llamaindex/OCRia-nano/blob/main/LICENSE) before any commercial use. The model is downloaded by you and is not in this repository.
- **The laws** are official texts. Source of the Spanish law: Agencia Estatal Boletín Oficial del Estado (https://www.boe.es). Source of the Colombian law: SUIN-Juriscol, Ministerio de Justicia y del Derecho. They come through Legalize, are not in this repository, and are not an official version.
- **CUAD** is from The Atticus Project, licence CC BY 4.0. It is not in this repository either.
