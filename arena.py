import csv
import re
import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).parent


def read(name, header):
    with (ROOT / name).open(encoding='utf-8', newline='') as stream:
        rows = csv.reader(stream, strict=True)
        if next(rows, None) != header.split():
            raise ValueError('Unexpected header')
        return [tuple(field.strip() for field in row) for row in rows]


def contacts(email, phone):
    email = email.strip().lower()
    phone = phone.strip()
    valid_email = re.fullmatch(r'[a-z0-9_+-]+(?:\.[a-z0-9_+-]+)*@example\.test', email)
    valid_phone = re.fullmatch(
        r'(?:\+?1[.-]?)?((?:202|\(202\))[.-]?555[.-]?01[0-9]{2})', phone.replace(' ', ''))
    invalid = bool(email and not valid_email or phone and not valid_phone)
    return (email if valid_email else None,
            re.sub(r'\D', '', valid_phone[1]) if valid_phone else None, invalid)


class Decision(NamedTuple):
    source: str
    guest: str
    status: str
    member: str | None
    reason: str
    emails: int
    phones: int
    pairs: int


def resolve(profiles, guests):
    with closing(sqlite3.connect(':memory:')) as db:
        db.executescript((ROOT / 'resolve.sql').read_text())
        for member, email, phone in profiles:
            mail, number, invalid = contacts(email, phone)
            if invalid:
                raise ValueError('Invalid profile contact')
            db.execute('INSERT INTO profile VALUES (?, ?, ?)', (member.strip(), mail, number))
        for source, guest, email, phone in guests:
            db.execute('INSERT INTO guest VALUES (?, ?, ?, ?, ?)',
                       (source.strip(), guest.strip(), *contacts(email, phone)))
        return [Decision(*row) for row in db.execute(
            'SELECT * FROM decisions ORDER BY source, guest')]


def index(rows):
    result = {}
    for source, guest, member in rows:
        key = source.strip(), guest.strip()
        if not all(key) or key in result:
            raise ValueError('Missing or duplicate evaluation key')
        result[key] = (member or '').strip() or None
    return result


def evaluate(decisions, truth, profiles=None):
    """Score exact links. Supply the full roster to reject unknown truth members."""
    actual = index((d.source, d.guest, d.member) for d in decisions)
    expected = index(truth)
    if actual.keys() != expected.keys():
        raise ValueError('Truth and decision keys differ')
    if profiles is not None:
        members = {member.strip() for member, _, _ in profiles}
        if any(member and member not in members for member in expected.values()):
            raise ValueError('Unknown member in truth')
    links = {(k, v) for k, v in actual.items() if v}
    gold = {(k, v) for k, v in expected.items() if v}
    correct = len(links & gold)
    return dict(tp=correct, fp=len(links - gold), fn=len(gold - links),
                coverage=len(links) / len(actual) if actual else None,
                precision=correct / len(links) if links else None,
                recall=correct / len(gold) if gold else None)


def demo():
    profiles = read('profiles.csv', 'member email phone')
    rows = resolve(profiles, read('guests.csv', 'source guest email phone'))
    scores = evaluate(rows, read('truth.csv', 'source guest member'), profiles)
    print(*Decision._fields)
    for row in rows:
        print(*row)
    print(dict(Counter(d.status for d in rows)))
    print(scores)


if __name__ == '__main__':
    demo()
