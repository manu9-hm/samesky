# SameSky

38 websites reported times for the same 100 flights, and they often disagreed. SameSky cleans their data, works out which time to trust, and gives people an Excel workbook for the cases it cannot settle.

**Stack:** SQL (SQLite), Python, Excel (openpyxl), pytest, GitHub Actions.

![The review sheet: a suggested time, what each site said, and yellow cells for the answer](docs/review-sheet.png)

The data is real: 2,376 rows and 9,504 times, [published by researchers](data/README.md) who collected them in 2011.

## What it found

| Of 9,504 times received | Values | Share |
| --- | ---: | ---: |
| Missing, now filled | 2,402 | 25.3% |
| Different from the trusted time, now corrected | 2,104 | 22.1% |
| Right, but written in another format | 378 | 4.0% |
| Already fine | 4,620 | 48.6% |

**The most common answer is often wrong.** For actual departure times, a majority vote matches the airline only 35% of the time. One reason is that sites repeat each other: 22 of them show just five feeds.

**Some sites measure something else.** Three sites never match the airline's scheduled arrival, and are typically 18 to 20 minutes early. An error that steady suggests a different definition, not bad typing.

## Is it right?

The airline's own website is trusted first, so checking against it would prove nothing. Instead I hid the airline, rebuilt the 386 times it had confirmed, and compared.

| Method | All | Actual departure | Actual arrival |
| --- | ---: | ---: | ---: |
| One vote per feed | 70.5% | 30.9% | 50.0% |
| Majority vote | 79.3% | 35.1% | 81.5% |
| **Site with the best record for that field** | **96.4%** | **90.4%** | **95.7%** |

Right means the same minute. Each flight was scored with a scorecard built only from other flights (five-fold cross-validation). I expected one vote per feed to win; it came last, because the most accurate sites share one feed and lose their weight.

## Run it

You need Python 3.11 or newer.

```bash
pip install -e ".[dev]"
samesky run                      # writes out/review.xlsx and out/samesky.db
samesky ask                      # lists the saved questions
samesky ask sites_to_avoid       # answers one, as CSV
samesky review back.xlsx         # saves the answers from a returned workbook
pytest
```

`samesky run` also takes another `.csv` or `.xlsx` file with the same columns.

## How it works

```mermaid
flowchart LR
  F[CSV or Excel] --> S[Read every time format] --> C[Score each site against the airline]
  C --> T[Pick one trusted time] --> K{Rules}
  K -->|pass| W[Excel workbook and database]
  K -->|stop| X[Earlier results kept]
  W --> P[People answer open cases] --> T
```

| Where | What |
| --- | --- |
| `src/samesky/standardise.py` | Reads the time formats, and refuses to guess at the rest |
| `src/samesky/sql/` | Scorecard, shared feeds, reconciliation and backtest |
| `src/samesky/rules.toml` | Ten checks: five stop a load, five are counted on every run |
| `requests/` | Saved questions. Add a `.sql` file to add one |
| `decisions/decisions.csv` | Every answer a person gave, with their name and reason |
| `out/history.csv` | Rule failures for every run, to show whether quality is improving |

## Limits

- It covers 100 flights from three airlines around one date. The match rates describe these sites in 2011, not today.
- 14 actual times were never confirmed by the airline. They carry a suggestion and wait in the review sheet.
- The scorecard needs some values from a source you already trust. Without one, it has nothing to rank sites by.
- Decisions are stored by flight code, without a date. Data for several days would need the date added to the key.
