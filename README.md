# Customer identity resolution at Harbor Lights Arena

[![Identity checks](https://github.com/agammann/venue-identity-resolution/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/agammann/venue-identity-resolution/actions/workflows/ci.yml)

**Two guests share a phone number. Which one bought the ticket?** A SQL rule can use a second, unique contact to settle the question. When the evidence conflicts, the guest stays unassigned. This demo uses a fictional loyalty roster and synthetic ticketing and concessions records.

## Run the example

Use Python 3.11 with its built-in SQLite library. No packages, database server or online account are needed. If you downloaded a ZIP, open the extracted folder and start with the Python commands.

```sh
git clone https://github.com/agammann/venue-identity-resolution.git
cd venue-identity-resolution
python -B arena.py
python -B -m unittest -v
```

The [demo](arena.py) loads [six members](profiles.csv) and [14 guest records](guests.csv) into an in-memory database, applies the [SQL rules](resolve.sql), then compares its decisions with [independent labels](truth.csv). It prints no emails or phone numbers.

## Follow a decision

| Guest | Evidence | Decision |
| --- | --- | --- |
| Ticketing 02 | Two members share the phone. Only L2 has the email. | Match L2 |
| Ticketing 03 | Same shared phone, no email | Hold for review |
| Ticketing 04 | The email belongs to L1 and the phone to L4 | Hold for review |
| Concessions 01 | A unique phone, no email | Match L1 |

To see why a match is withheld, compare the `reason`, `emails`, `phones` and `pairs` columns. A single common owner of two shared identifiers still needs review. [The tests](test_arena.py) cover this case and check that reversing the input does not change decisions.

## Expected results

**7 matched, 4 ambiguous and 3 unmatched**. Each guest needs one independent label. A blank member ID in the labels means there is no true loyalty link.

| Measure | Calculation | Result |
| --- | --- | ---: |
| Coverage | 7 assignments / 14 guests | 50% |
| Precision | 7 correct / 7 assignments | 100% |
| Recall | 7 correct / 11 true links | 63.64% |

The four ambiguous guests all have true links. Holding them for review avoids guessing and reduces recall. These scores describe this small fixture only. A wrong assignment counts as both a false positive and a missed true link. An undefined rate prints as `None`.

## Input rules and limits

Each guest has one row keyed by (source, guest). IDs are case-sensitive strings trimmed at the edges. Blank or duplicate keys abort the batch. The same guest ID can occur in both systems.

Only loyalty profiles supply evidence. Guest records never serve as links between other records.

- **Matched** requires a contact owned by exactly one profile. Every other supplied contact must agree with it. Ticketing 02 has one email owner among two phone owners, so it links to L2.
- **Ambiguous** covers shared contacts without a unique anchor, disjoint owners (conflict), or one recognized and one unknown contact (partial). These rows stay unassigned.
- **Unmatched** covers blank, unknown or malformed input. An invalid field vetoes a match. Malformed profile contacts abort the batch.

The fixtures use only example.test and reserved 202-555-01xx numbers. Email is lowercased, with dots and tags preserved. Phones ignore spaces, parentheses, dots, dashes and an optional US prefix. Blank contacts become SQL NULL. These checks are specific to the fictional data. A reused contact can still appear unique in an incomplete roster.

## Related examples

The [venue warehouse](https://github.com/agammann/venue-data-warehouse) reports revenue and loyalty activity by event. The [settlement pipeline](https://github.com/agammann/venue-airflow-pipeline) tests retries and rollbacks in PostgreSQL. Each example has its own synthetic inputs.
