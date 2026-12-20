"""Resolve guest records locally against a roster of contact owners."""

import argparse
import csv
import json
import os
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from contextlib import ExitStack, closing
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent
PROFILES = 'member,email,phone'
GUESTS = 'source,guest,email,phone'
TRUTH = 'source,guest,member'


class DataError(ValueError):
    """Safe to display without disclosing a path, key or contact."""


class Decision(NamedTuple):
    source: str
    guest: str
    status: str
    member: str | None
    reason: str
    emails: int
    phones: int
    pairs: int


ATOM = r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+"
LABEL = r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?'
EMAIL = re.compile(
    rf'({ATOM}(?:\.{ATOM})*)@(?:{LABEL}\.)+(?:[a-z]{{2,63}}|xn--[a-z0-9-]{{1,58}}[a-z0-9])'
)
# Area and exchange codes start with 2-9. A +1 number follows the same rules.
NXX = r'[2-9][0-9]{2}'
NANP = re.compile(
    rf'(?:\+?1[ .-]?)?(?:'
    rf'{NXX}([.-]?){NXX}\1'
    rf'|{NXX} {NXX}[ -]'
    rf'|\({NXX}\)[ .-]?{NXX}[ .-]?'
    r')[0-9]{4}'
)
INTERNATIONAL = re.compile(r'\+[2-9][0-9]{6,14}')


def contacts(email, phone):
    """Return normalized contacts and a veto if any supplied value is malformed."""
    email = email.strip(' ') if isinstance(email, str) else None
    phone = phone.strip(' ') if isinstance(phone, str) else None
    mail = number = None
    if email and email.isascii() and len(email) <= 254:
        match = EMAIL.fullmatch(email.lower())
        if match and len(match[1]) <= 64:
            mail = email.lower()
    if phone and NANP.fullmatch(phone):
        digits = re.sub(r'[^0-9]', '', phone)
        number = digits[1:] if digits.startswith('1') else digits
    elif phone and INTERNATIONAL.fullmatch(phone):
        number = phone
    invalid = (email != '' and mail is None) or (phone != '' and number is None)
    return mail, number, invalid


def key(value, field, where):
    if (not isinstance(value, str) or not value or value != value.strip()
            or any(unicodedata.category(c) in ('Cc', 'Cf', 'Cs', 'Zl', 'Zp') for c in value)):
        raise DataError(f'{where}: invalid {field} ID (blank, padded or control character)')
    return value


def profile_rows(profiles):
    seen = set()
    for i, (member, email, phone) in enumerate(profiles, 1):
        where = f'profiles record {i}'
        key(member, 'member', where)
        if member in seen:
            raise DataError(f'{where}: duplicate member')
        seen.add(member)
        mail, number, invalid = contacts(email, phone)
        if invalid:
            raise DataError(f'{where}: invalid profile contact')
        yield member, mail, number


def guest_rows(guests):
    for i, (source, guest, email, phone) in enumerate(guests, 1):
        where = f'guests record {i}'
        yield (key(source, 'source', where), key(guest, 'guest', where),
               *contacts(email, phone))


def resolve(profiles, guests, *, strict=False):
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript((ROOT / 'resolve.sql').read_text(encoding='utf-8'))
        db.executemany('INSERT INTO profile VALUES (?, ?, ?)', profile_rows(profiles))
        try:
            db.executemany('INSERT INTO guest VALUES (?, ?, ?, ?, ?)', guest_rows(guests))
        except sqlite3.IntegrityError:
            raise DataError('guests: duplicate (source, guest) key') from None
        rows = []
        for row in db.execute('SELECT * FROM decisions ORDER BY source, guest'):
            decision = Decision(*row)
            if strict and decision.status == 'matched' and not decision.pairs:
                decision = decision._replace(status='ambiguous', member=None, reason='single_contact')
            rows.append(decision)
        return rows


def index(rows, name):
    result = {}
    for i, (source, guest, member) in enumerate(rows, 1):
        where = f'{name} record {i}'
        pair = key(source, 'source', where), key(guest, 'guest', where)
        if pair in result:
            raise DataError(f'{where}: duplicate (source, guest) key')
        result[pair] = None if member in ('', None) else key(member, 'member', where)
    return result


def evaluate(decisions, truth, profiles=None):
    """Score exact links. Supply the full roster to validate member IDs."""
    actual = index(((d.source, d.guest, d.member) for d in decisions), 'decisions')
    expected = index(truth, 'truth')
    if actual.keys() != expected.keys():
        raise DataError('truth and decision keys differ')
    if profiles is not None:
        members = {member for member, _, _ in profile_rows(profiles)}
        for name, links in [('truth', expected), ('decisions', actual)]:
            if any(m and m not in members for m in links.values()):
                raise DataError(f'{name}: unknown member')
    assigned = sum(map(bool, actual.values()))
    labeled = sum(map(bool, expected.values()))
    correct = sum(m == expected[k] for k, m in actual.items() if m)
    return dict(tp=correct, fp=assigned - correct, fn=labeled - correct,
                coverage=assigned / len(actual) if actual else None,
                precision=correct / assigned if assigned else None,
                recall=correct / labeled if labeled else None)


def read(path, header, name):
    fields = header.split(',')
    try:
        with path.open(encoding='utf-8-sig', newline='') as stream:
            reader = csv.reader(stream, strict=True)
            if next(reader, None) != fields:
                raise DataError(f'{name}: expected header {header}')
            count = 0
            for count, row in enumerate(reader, 1):
                if len(row) != len(fields):
                    raise DataError(f'{name} record {count}: expected {len(fields)} fields')
                yield row
            if not count:
                raise DataError(f'{name}: no data records')
    except UnicodeDecodeError:
        raise DataError(f'{name}: expected UTF-8') from None
    except csv.Error:
        raise DataError(f'{name}: invalid CSV near line {reader.line_num}') from None
    except OSError:
        raise DataError(f'{name}: cannot read input file') from None


def validate_paths(inputs, outputs, *, private):
    # Compare resolved paths for new files and use samefile for hard links.
    used = [path.resolve(strict=True) for path in inputs]
    if private:
        used.extend((ROOT / folder / name).resolve()
                    for folder in ('data/venues', 'templates')
                    for name in ('profiles.csv', 'guests.csv', 'truth.csv'))
        used.extend((ROOT / 'reports' / name).resolve()
                    for name in ('decisions.csv', 'review.csv'))
    for path in outputs:
        if path is None:
            continue
        if (path.is_symlink() or not path.parent.is_dir()
                or (path.exists() and not path.is_file())):
            raise DataError('output and review need regular files in existing directories')
        target = path.resolve()
        if target in used or (target.exists() and any(
                other.exists() and target.samefile(other) for other in used)):
            raise DataError('output and review must be distinct from each other and all inputs')
        used.append(target)


def write_csv(stream, rows):
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(Decision._fields)
    writer.writerows(rows)


def publish(rows, output, review):
    # Finish both temporary files before replacing either destination.
    pending = []
    with ExitStack() as cleanup:
        unresolved = (row for row in rows if row.status != 'matched')
        for path, batch in [(output, rows), (review, unresolved)]:
            if path is None:
                continue
            with NamedTemporaryFile('w', encoding='utf-8', newline='',
                                    dir=path.parent.resolve(), delete=False) as stream:
                temp = Path(stream.name)
                cleanup.callback(temp.unlink, missing_ok=True)
                write_csv(stream, batch)
                stream.flush()
                os.fsync(stream.fileno())
            pending.append((temp, path))
        for temp, path in pending:
            os.replace(temp, path)
    if output is None:
        sys.stdout.reconfigure(encoding='utf-8', newline='')
        write_csv(sys.stdout, rows)
        sys.stdout.flush()


def run(args):
    profiles, guests, truth = args.profiles, args.guests, args.truth
    if profiles is None and guests is None and truth is None:
        base = ROOT / 'data' / 'venues'
        profiles, guests, truth = base / 'profiles.csv', base / 'guests.csv', base / 'truth.csv'
    elif profiles is None or guests is None:
        raise DataError('private runs require both --profiles and --guests')

    roster = list(read(profiles, PROFILES, 'profiles'))
    rows = resolve(roster, read(guests, GUESTS, 'guests'), strict=args.strict)
    counts = Counter(d.status for d in rows)
    report = dict(profiles=len(roster), guests=len(rows), matched=counts['matched'],
                  ambiguous=counts['ambiguous'], unmatched=counts['unmatched'],
                  coverage=counts['matched'] / len(rows))
    inputs = [profiles, guests, Path(__file__), ROOT / 'resolve.sql']
    if truth is not None:
        inputs.append(truth)
        report.update(evaluate(rows, read(truth, TRUTH, 'truth'), roster))
    validate_paths(inputs, [args.output, args.review], private=args.profiles is not None)
    publish(rows, args.output, args.review)
    print(json.dumps(report, sort_keys=True), file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description='Match guest contacts locally. With no inputs, use all three CSVs '
                    'in data/venues. For private runs supply both --profiles and --guests.',
        epilog='Use UTF-8 CSV with exact headers. IDs are case-sensitive strings. '
               'A JSON summary goes to stderr. Only labeled runs include scores.',
        allow_abbrev=False, exit_on_error=False)
    parser.add_argument('--profiles', type=Path, metavar='PATH', help=PROFILES)
    parser.add_argument('--guests', type=Path, metavar='PATH', help=GUESTS)
    parser.add_argument('--truth', type=Path, metavar='PATH',
                        help=f'optional labels ({TRUTH}), empty member means no link')
    parser.add_argument('--strict', action='store_true',
                        help='require both email and phone to agree before assigning a member')
    parser.add_argument('--output', type=Path, metavar='PATH',
                        help='replace this file with all decisions (default: stdout)')
    parser.add_argument('--review', type=Path, metavar='PATH',
                        help='replace this file with ambiguous and unmatched decisions')
    try:
        args, extra = parser.parse_known_args()
    except argparse.ArgumentError:
        parser.error('each file option needs a path')
    if extra:
        parser.error('unexpected arguments. See --help')
    try:
        run(args)
    except DataError as exc:
        parser.error(str(exc))
    except (OSError, RuntimeError, UnicodeError, csv.Error, sqlite3.Error):
        parser.error('cannot process files. Check paths, permissions and available space')


if __name__ == '__main__':
    main()
