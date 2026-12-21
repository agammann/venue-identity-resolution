# Venue identity resolution

[![Identity checks](https://github.com/agammann/venue-identity-resolution/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/agammann/venue-identity-resolution/actions/workflows/ci.yml)

Match ticketing, concessions or CRM records to a loyalty roster using email and phone. Get a CSV of decisions and a separate list of records that need review. [Python](arena.py) and [SQLite](resolve.sql) run locally, with no external services or additional packages.

**[Test a theater match](https://project-demos.alx21.chatgpt.site/venue-identity-resolution/)** · [Demo source](https://github.com/agammann/venue-identity-resolution/blob/main/docs/try-it.html)

Of 15 public listings, **7 matched and 8 went to review**. The 2016 *Gentleman’s Guide* program matched The 5th Avenue Theatre by email and phone. The 2015 *Matilda* program had the same phone but a different email. Compare the [decisions](reports/decisions.csv) with the [review queue](reports/review.csv).

**[Use your own files](#match-your-own-records)**

## Match your own records

Use Python 3.11 or 3.12. [Download and extract the ZIP](https://github.com/agammann/venue-identity-resolution/archive/refs/heads/main.zip) or clone the repository. Run commands from the folder containing `arena.py`. On Windows, you can use `py -3.11` in place of `python`.

Create a separate folder for your private files. The commands below use a folder named `private` beside the repository. Fill in copies of the header templates from your authorized exports.

| Input | Columns in order | One row per |
| --- | --- | --- |
| [profiles.csv](templates/profiles.csv) | `member,email,phone` | Loyalty member, with a unique member ID |
| [guests.csv](templates/guests.csv) | `source,guest,email,phone` | Record to resolve, unique by source and guest ID |
| [truth.csv](templates/truth.csv), optional | `source,guest,member` | Independently verified decision, for scoring only |

```sh
python arena.py --profiles ../private/profiles.csv --guests ../private/guests.csv --output ../private/decisions.csv --review ../private/review.csv
```

Supply both input paths together. The private run never adds public records or labels. Without `--output`, decisions go to standard output. The summary goes to standard error. Use `--output` to preserve the previous file if validation fails. Both output directories must already exist.

Use IDs that do not contain names, emails or phone numbers. The results contain IDs and counts and omit contact columns. **Treat the mapping as private** even when the IDs look anonymous. Keep customer files outside the repository, including generated reports. Private runs reject the bundled input, template and public report filenames as output destinations. Keep the tracked `data/venues` and `reports` folders for public listings only.

Add `--strict` when a single email or phone may be outdated or reassigned. By default, one unique contact is enough if the other is blank. Strict mode requires the email and phone to agree on the same member, with at least one contact unique. Use `--review` to save the records that need checking.

## Read a decision

The output keeps `source` and `guest` so you can join the file back to the source system. Only a matched row gets a `member`. The review file contains all ambiguous and unmatched rows.

| Status | Reason | Meaning |
| --- | --- | --- |
| Matched | `unique` | At least one contact has a single owner. Any other supplied contact agrees. |
| Ambiguous | `single_contact` | In strict mode, one contact has a unique owner and the other is blank. |
| Ambiguous | `shared` | The recognized contacts are shared. Even one common owner of two shared contacts is insufficient. |
| Ambiguous | `conflict` | Both contacts are known, but their owners do not overlap. |
| Ambiguous | `partial` | One contact is known and the other is unrecognized. |
| Unmatched | `invalid` | At least one contact is malformed or unsupported. |
| Unmatched | `blank` or `unknown` | No contact was supplied, or neither contact is on the roster. |

`emails`, `phones` and `pairs` count members who own the email, phone or both. Only roster entries contribute evidence. One guest cannot link another guest. The tool does not update source systems. A shared or reassigned contact can appear unique in an incomplete roster, so review the results before merging records.

## Prepare the inputs

Use UTF-8 CSV with the exact headers shown above. A byte order mark is accepted. Every input needs at least one data row. Keep empty fields as empty cells.

- **IDs.** Import ID columns as text to retain leading zeroes and punctuation. Keys are case-sensitive. Empty, padded, duplicate or control-character keys stop the run. Different sources may reuse a guest ID.
- **Email.** The matcher trims outer spaces, lowercases ordinary ASCII addresses and keeps dots and plus tags. Domains must include a dot. Quoted addresses and non-ASCII addresses are unsupported.
- **Phone.** Use ten-digit North American numbers with an optional `1` or `+1`. Common formats with parentheses, spaces, periods or hyphens are accepted. For other countries, use `+` followed by 7–15 digits including the country code. Extensions are unsupported. A valid format cannot establish current ownership.
- **Invalid contacts.** A malformed profile contact stops the run. A malformed guest contact blocks the assignment even when the other field matches. Review the source before correcting an invalid field.

SQLite builds the match tables in memory. Allow memory for the full roster, guest records and decisions. Both output files are staged before either destination is replaced. Each replacement is atomic on its own. If the second replacement fails, the first file can already be updated.

## Measure accuracy with reviewed labels

The JSON summary always includes record counts and coverage, the fraction of guests assigned to a member. To measure accuracy, add `--truth ../private/truth.csv` to the private command. Provide one reviewed label for every guest key. A blank member means a confirmed absence of a link. Do not use a blank for an unreviewed case. All nonblank member IDs must exist in the roster.

Labels are used only after matching. Precision is the fraction of assignments that are correct. Recall is the fraction of true links recovered. An incorrect assignment counts as a false positive and a missed true link. An undefined rate is `null`.

## Try it with published venue contacts

The public run compares 13 Washington performing arts venues and organizations with 13 TeenTix listings and two archived theater programs. It uses the same contact rules as a private run. The public `member` column identifies a venue, and `guest` identifies a listing. [Source links and label evidence](data/venues/README.md) are provided for each record.

```sh
python arena.py
```

The [decisions](reports/decisions.csv) include **7 matches, 5 ambiguous listings and 3 unmatched listings**. All eight unresolved listings appear in the [review queue](reports/review.csv).

- **Shared number.** The Francis J. Gaudette Theatre in Issaquah and Everett Performing Arts Center use the [same box office](https://villagetheatre.org/contact/). Neither phone-only listing gets an assignment.
- **Changed email.** The 2015 [Matilda program](https://encorespotlight.com/wp-content/uploads/2019/07/Matilda-2015-5th-Avenue-Theatre-Encore.pdf#page=38) gives the same phone as [The 5th Avenue Theatre](https://www.5thavenue.org/about/contact/) but a different email. The matcher flags the partial evidence. Both contacts agree in the [2016 program](https://encorespotlight.com/wp-content/uploads/2019/07/Gentlemans-Guide-2016-5th-Avenue-Theatre-Encore.pdf#page=32).

Each of the 15 listings has a manually checked counterpart. The seven assignments agree with their labels, and eight links remain unresolved. This small selection has no verified negative examples, so its scores cannot predict accuracy on customer records.

To regenerate the tracked public reports and run the tests, use these commands.

```sh
python arena.py --output reports/decisions.csv --review reports/review.csv
python -B -m unittest -v
```
