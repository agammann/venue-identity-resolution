# Customer identity resolution at Harbor Lights Arena

[![Identity checks](https://github.com/agammann/venue-identity-resolution/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/agammann/venue-identity-resolution/actions/workflows/ci.yml)

**Two loyalty members share a phone number. Which one bought the ticket?** In this example, a unique email can settle the question. When the evidence conflicts, the guest stays unassigned.

[Python](arena.py) loads three small, synthetic CSV files. [SQLite](resolve.sql) matches ticketing and concessions records against the loyalty roster. Independent labels are used only to score the result.

## Run the demo

Use Python 3.11 or 3.12 with its built-in SQLite library. No additional packages or database server are needed.

If you have Git, run the two commands below. If you use a [ZIP download](https://github.com/agammann/venue-identity-resolution/archive/refs/heads/main.zip), extract it and open a terminal in the folder containing this README and skip to the Python commands.

```sh
git clone https://github.com/agammann/venue-identity-resolution.git
cd venue-identity-resolution
```

Run the demo and tests. If your Python command is `python3.11` on macOS or Linux, or `py -3.11` on Windows, substitute it for `python` on both lines.

```sh
python -B arena.py
python -B -m unittest -v
```

The demo prints a decision per guest, status counts and scores. The test output should end with `Ran 12 tests` and `OK`.

## Follow a decision

Compare [ticketing guests 02 and 03](guests.csv) with [members L2 and L3](profiles.csv). Both guests provided the same shared phone number. Only guest 02 supplied a matching email.

| Source and guest | Email owners | Phone owners | Owners of both | Result |
| --- | ---: | ---: | ---: | --- |
| ticketing 02 | 1 | 2 | 1 | Match L2 |
| ticketing 03 | 0 | 2 | 0 | Ambiguous, shared phone |
| ticketing 04 | 1 | 1 | 0 | Ambiguous, different owners |
| concessions 01 | 0 | 1 | 0 | Match L1 |

These counts appear as `emails`, `phones` and `pairs` in the output. The report shows IDs and counts without printing contact values. An ambiguous record is a candidate for manual review. The demo leaves it unassigned.

## Check the scores

Expect **7 matched, 4 ambiguous and 3 unmatched** across 14 guests and six profiles. The final line reports fractions. The percentages below are rounded.

| Measure | Calculation | Value |
| --- | --- | ---: |
| Coverage | 7 assignments / 14 guests | 0.5 (50%) |
| Precision | 7 correct / 7 assignments | 1.0 (100%) |
| Recall | 7 correct / 11 true links | 0.63636… (63.64%) |

All four ambiguous guests have true links in [the labels](truth.csv). Leaving those cases unresolved costs four matches. A wrong assignment counts as both a false positive and a missed true link. A rate with a zero denominator prints as `None`. These scores describe only this small example.

## Rules and limits

- A guest key is `(source, guest)`. IDs are case-sensitive strings, so 01 keeps its leading zero. The same guest ID can occur in different sources. Blank and duplicate keys stop the run.
- Each guest needs one label. A blank member means no true link. Every other label must name a member of the roster.
- Only loyalty records provide evidence. One contact must identify exactly one member and any other supplied contact must agree. Two shared contacts alone are insufficient, even if they have just one owner in common.
- Shared, conflicting or partially recognized contacts are ambiguous. A guest stays unmatched when both contacts are blank, no contact is recognized or either field is malformed. A malformed profile stops the run.
- Email addresses use `example.test`. The demo lowercases them and keeps tags and dots. Valid phones use `202-555-01xx`, optionally with a US prefix. Spaces, single dots or dashes between groups, and parentheses around `202` are allowed. Ticketing 07 deliberately contains an invalid phone.

[The tests](test_arena.py) exercise shared household contacts, duplicate IDs, reversed input order and deliberately incorrect assignments. The rules are specific to this fictional roster. In a real dataset a reused contact can appear unique if records are missing.

## Related examples

The [venue warehouse](https://github.com/agammann/venue-data-warehouse) reports revenue and loyalty activity by event. The [settlement pipeline](https://github.com/agammann/venue-airflow-pipeline) tests retries and rollbacks in PostgreSQL. Each example has its own synthetic inputs.
