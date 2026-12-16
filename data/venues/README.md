# Washington performing arts listings

These files let you check how the matcher handles real shared numbers, changing contact details and extensions. They cover 13 venues and arts organizations in Seattle, Issaquah and Everett. The records are public institutional contacts. There are no customer, employee or loyalty records in this snapshot.

## What each file contains

- [profiles.csv](profiles.csv) uses the organization's or venue's name as the roster key. Phone and general contact email come from the operator sources below. A venue can share its operator's box office. McCaw Hall has only the main phone in this selection.
- [guests.csv](guests.csv) contains 13 phone listings from TeenTix and two historical programs from Encore. The TeenTix extract uses only the contact phone, so its email fields are intentionally blank. The Encore entries use both fields from the programs. The record ID comes from the listing URL or program filename.
- [truth.csv](truth.csv) is a manual crosswalk for evaluation. The table below gives the venue name, location or organizational evidence used to assign each label. The matcher sees only email and phone as evidence. It does not compare names, addresses, URL slugs or labels.

## Verify the source pairs

Open a venue name for the roster source and the adjacent listing for the directory phone. All locations are in Seattle unless noted.

| Roster source | TeenTix listing | Evidence for the label |
| --- | --- | --- |
| [The 5th Avenue Theatre](https://www.5thavenue.org/about/contact/) | [5th-avenue-theatre](https://www.teentix.org/venues/5th-avenue-theatre/) | 1308 5th Avenue |
| [The Paramount Theatre](https://www.stgpresents.org/theatres/directions-parking/) | [paramount-theatre](https://www.teentix.org/venues/paramount-theatre/) | 911 Pine Street |
| [The Moore Theatre](https://www.stgpresents.org/theatres/directions-parking/) | [the-moore-theatre](https://www.teentix.org/venues/the-moore-theatre/) | 1932 Second Avenue |
| [The Neptune Theatre](https://www.stgpresents.org/theatres/directions-parking/) | [neptune-theatre](https://www.teentix.org/venues/neptune-theatre/) | 1303 Northeast 45th Street |
| [Seattle Rep](https://www.sct.org/app/uploads/2018/11/SCT__PRESS_SCTREPJOINFORCES_0618.pdf#page=3) | [seattle-rep](https://www.teentix.org/partners/seattle-rep/) | Organization name and seattlerep.org |
| [Seattle Children's Theatre](https://www.sct.org/about-us/contact-us/) | [seattle-childrens-theatre](https://www.teentix.org/venues/seattle-childrens-theatre/) | 201 Thomas Street |
| [Union Arts Center](https://www.unionartscenter.org/visit/box-office/) | [act-theater](https://www.teentix.org/venues/act-theater/) | 700 Union Street |
| [Taproot Theatre](https://taproottheatre.org/contact/) | [taproot-theatre-company](https://www.teentix.org/venues/taproot-theatre-company/) | 204 North 85th Street |
| [Seattle Public Theater](https://www.seattlepublictheater.org/contact-us) | [seattle-public-theater](https://www.teentix.org/venues/seattle-public-theater/) | 7312 West Green Lake Drive North |
| [Francis J. Gaudette Theatre](https://villagetheatre.org/contact/) | [francis-j-gaudette-theatre](https://www.teentix.org/venues/francis-j-gaudette-theatre/) | 303 Front Street North, Issaquah |
| [Everett Performing Arts Center](https://villagetheatre.org/contact/) | [everett-performing-arts-center](https://www.teentix.org/venues/everett-performing-arts-center/) | 2710 Wetmore Avenue, Everett |
| [Hunt Family Theatre](https://villagetheatre.org/mainstage/plan-your-visit/issaquah/) | [first-stage-theatre](https://www.teentix.org/venues/first-stage-theatre/) | 120 Front Street North, Issaquah |
| [McCaw Hall](https://www.mccawhall.com/contact-us) | [mccaw-hall](https://www.teentix.org/venues/mccaw-hall/) | 321 Mercer Street |

The Paramount, Moore and Neptune share the [Seattle Theatre Group ticket contact](https://www.stgpresents.org/about/contact-us/). For The 5th Avenue Theatre the roster uses its own guest services line. Its operator also lists a general group number. For Village Theatre the [operator directory](https://villagetheatre.org/contact/) provides the shared box office email and the Issaquah and Everett addresses. The Hunt Family entry uses its published administrative phone. Its directory listing adds an extension, which the matcher rejects.

## Verify the archived programs

Both Encore programs identify The 5th Avenue Theatre at 1308 5th Avenue. Their patron information sections give the same phone number and different email addresses.

| Record | Source | Outcome |
| --- | --- | --- |
| `Matilda-2015` | [Matilda, page 38](https://encorespotlight.com/wp-content/uploads/2019/07/Matilda-2015-5th-Avenue-Theatre-Encore.pdf#page=38) | Only the phone agrees. The row goes to review. |
| `Gentlemans-Guide-2016` | [A Gentleman's Guide to Love & Murder, page 32](https://encorespotlight.com/wp-content/uploads/2019/07/Gentlemans-Guide-2016-5th-Avenue-Theatre-Encore.pdf#page=32) | Both contacts agree with one venue. |

## Interpreting the result

These are selected listings with known counterparts in the roster. They include no verified negatives. They illustrate how the rules handle incomplete evidence and cannot estimate precision for an unseen customer population. Uniqueness depends on which records are present. A missing venue or member can make a shared number look unique.

The CSVs preserve the selected values reviewed on December 15, 2026. The program makes no network requests to refresh them. Pages and public contact details may change. To review a change, check both links and the label independently, then regenerate the [decisions](../../reports/decisions.csv) and [review queue](../../reports/review.csv) using the [project instructions](../../README.md).
