import csv
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

from arena import contacts, evaluate, resolve

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data' / 'venues'
REPORTS = ROOT / 'reports'
INVALID = (ValueError, sqlite3.IntegrityError)
HEADER = 'source,guest,status,member,reason,emails,phones,pairs'


def read_rows(name):
    with (DATA / name).open(encoding='utf-8-sig', newline='') as stream:
        rows = csv.reader(stream, strict=True)
        next(rows)
        return list(map(tuple, rows))


PROFILES = read_rows('profiles.csv')
GUESTS = read_rows('guests.csv')
TRUTH = read_rows('truth.csv')
FIFTH, PARAMOUNT, MOORE = PROFILES[:3]
MEMBER, EMAIL, PHONE = FIFTH
MATILDA = next(g for g in GUESTS if g[1] == 'Matilda-2015')
KEY = MATILDA[:2]


class PreviewLabelsTest(unittest.TestCase):
    def test_fictional_contact_inputs_have_distinct_labels(self):
        class Inputs(HTMLParser):
            def __init__(self):
                super().__init__()
                self.labels = {}

            def handle_starttag(self, tag, attrs):
                fields = dict(attrs)
                if tag == 'input' and fields.get('id'):
                    self.labels[fields['id']] = fields.get('aria-label')

        parser = Inputs()
        parser.feed((ROOT / 'docs' / 'try-it.html').read_text(encoding='utf-8'))
        for prefix, person in [('a', 'Customer A'), ('b', 'Customer B'), ('guest', 'Guest to resolve')]:
            for field in ('email', 'phone'):
                self.assertEqual(parser.labels[f'{prefix}-{field}'], f'{field.title()} for {person}')


class MatchTests(unittest.TestCase):
    def test_public_decisions_and_order(self):
        rows = resolve(PROFILES, GUESTS)
        self.assertEqual(Counter(d.status for d in rows),
                         dict(matched=7, ambiguous=5, unmatched=3))
        self.assertEqual([(d.source, d.guest) for d in rows], sorted(g[:2] for g in GUESTS))
        self.assertTrue(all((d.member is not None) == (d.status == 'matched') for d in rows))
        self.assertEqual(resolve(PROFILES[::-1], GUESTS[::-1]), rows)
        self.assertEqual(evaluate(rows, TRUTH[::-1], PROFILES),
                         dict(tp=7, fp=0, fn=8, coverage=7/15, precision=1, recall=7/15))

    def test_evidence(self):
        rep = next(p for p in PROFILES if p[0] == 'Seattle Rep')
        hunt = next(p for p in PROFILES if p[0] == 'Hunt Family Theatre')
        cases = [
            ('', '', 'unmatched', None, 'blank', 0, 0, 0),
            (EMAIL, '', 'matched', MEMBER, 'unique', 1, 0, 0),
            (EMAIL, rep[2], 'ambiguous', None, 'conflict', 1, 1, 0),
            (MATILDA[2], PHONE, 'ambiguous', None, 'partial', 0, 1, 0),
            (EMAIL, GUESTS[2][3], 'ambiguous', None, 'partial', 1, 0, 0),
            (*PARAMOUNT[1:], 'ambiguous', None, 'shared', 3, 3, 3),
            (*hunt[1:], 'matched', hunt[0], 'unique', 3, 1, 1),
        ]
        for email, phone, *expected in cases:
            with self.subTest(reason=expected[2]):
                row, = resolve(PROFILES, [(*KEY, email, phone)])
                self.assertEqual(row[2:], tuple(expected))

    def test_strict_preserves_two_contact_decisions_and_vetoes(self):
        profiles = [FIFTH, (MOORE[0], MOORE[1], PHONE), PARAMOUNT]
        for email, phone, reason in [(EMAIL, PHONE, 'unique'),
                                     (EMAIL, PARAMOUNT[2], 'conflict'),
                                     (MATILDA[2], PHONE, 'partial'),
                                     (EMAIL, 'bad', 'invalid'),
                                     ('', PHONE, 'shared')]:
            with self.subTest(reason=reason):
                guests = [(*KEY, email, phone)]
                row, = resolve(profiles, guests, strict=True)
                self.assertEqual(row.reason, reason)
                self.assertEqual([row], resolve(profiles, guests))

    def test_shared_phone_requires_independent_unique_evidence(self):
        profiles = [FIFTH, (MOORE[0], MOORE[1], PHONE)]
        guest = (*KEY, EMAIL, PHONE)
        row, = resolve(profiles, [guest])
        self.assertEqual(row[2:], ('matched', MEMBER, 'unique', 1, 2, 1))
        # Sharing the email too leaves just one intersection, still insufficient.
        profiles.append((PARAMOUNT[0], EMAIL, PARAMOUNT[2]))
        row, = resolve(profiles, [guest])
        self.assertEqual(row[2:], ('ambiguous', None, 'shared', 2, 2, 1))

    def test_no_guest_bridge(self):
        guest = (*GUESTS[0][:2], MATILDA[2], '')
        rows = resolve(PROFILES, [guest, MATILDA])
        self.assertEqual([(d.member, d.reason) for d in rows],
                         [(None, 'partial'), (None, 'unknown')])

    def test_email(self):
        tagged = EMAIL.replace('@', '.Box+Office@tickets.')
        self.assertEqual(contacts(' ' + tagged.upper() + ' ', ''), (tagged.lower(), None, False))
        for suffix in ('.Box', '+Office'):
            row, = resolve(PROFILES, [(*KEY, EMAIL.replace('@', suffix + '@'), '')])
            self.assertEqual(row[2:5], ('unmatched', None, 'unknown'))

    def test_phones(self):
        digits = PHONE.replace('.', '')
        canonical = contacts('', digits)
        self.assertIsNotNone(canonical[1])
        self.assertFalse(canonical[2])
        area, prefix, line = PHONE.split('.')
        formatted = f'+1 ({area}) {prefix}-{line}'
        for phone in (PHONE, MATILDA[3], '1' + digits, '+1' + digits, formatted):
            self.assertEqual(contacts('', phone), canonical)
        abroad = '+44' + digits
        guest = (*KEY, '', abroad)
        row, = resolve(PROFILES, [guest])
        self.assertEqual(row.reason, 'unknown')
        row, = resolve([(MEMBER, '', abroad)], [guest])
        self.assertEqual(row.member, MEMBER)

    def test_invalid_contact_vetoes_guest_and_aborts_profile(self):
        emails = [EMAIL.replace('@', token) for token in ('@@', '..@', '@-', '@.')]
        emails.append(EMAIL.replace('.org', ''))
        digits = PHONE.replace('.', '')
        phones = [PHONE.replace('.', ')', 1).replace('.', '('), '(' + digits,
                  PHONE + '-', PHONE.replace('.', '---'), PHONE + ' x100', '44' + digits]
        for email, phone in [(e, PHONE) for e in emails] + [(EMAIL, p) for p in phones]:
            with self.subTest(email=email, phone=phone):
                row, = resolve(PROFILES, [(*KEY, email, phone)])
                self.assertEqual(row[2:5], ('unmatched', None, 'invalid'))
                with self.assertRaises(INVALID):
                    resolve([(MEMBER, email, phone)], GUESTS)

    def test_exact_string_ids(self):
        source, guest = KEY
        year = guest.split('-')[-1]
        profiles = [(year, EMAIL, ''), ('0' + year, PARAMOUNT[1], ''),
                    (MEMBER, '', PHONE), (MEMBER.lower(), '', PARAMOUNT[2])]
        keys = [(source, year), (source, '0' + year), (source, guest),
                (source, guest.lower()), (source.upper(), year)]
        pairs = list(zip(keys, profiles + [profiles[0]], strict=True))
        guests = [(*key, email, phone) for key, (_, email, phone) in pairs]
        truth = [(*key, member) for key, (member, _, _) in pairs]
        rows = resolve(profiles, guests)
        self.assertEqual([(d.source, d.guest, d.member) for d in rows], sorted(truth))
        self.assertEqual(evaluate(rows, truth, profiles)['tp'], len(keys))

    def test_bad_keys(self):
        for batch in ((PROFILES * 2, GUESTS), (PROFILES, GUESTS * 2)):
            with self.assertRaises(INVALID):
                resolve(*batch)
        for bad in ('', ' ', MEMBER + ' ', ' ' + MEMBER, MEMBER + '\t' + MEMBER):
            with self.subTest(key=bad):
                with self.assertRaises(INVALID):
                    resolve([(bad, EMAIL, PHONE)], GUESTS)
                for key in ((bad, KEY[1]), (KEY[0], bad)):
                    with self.assertRaises(INVALID):
                        resolve(PROFILES, [(*key, EMAIL, PHONE)])


class ScoreTests(unittest.TestCase):
    def test_wrong_link_and_undefined_rates(self):
        rows = resolve(PROFILES, [(*KEY, EMAIL, PHONE)])
        self.assertEqual(evaluate(rows, [(*KEY, MOORE[0])], PROFILES),
                         dict(tp=0, fp=1, fn=1, coverage=1, precision=0, recall=0))
        self.assertEqual(evaluate(rows, [(*KEY, '')]),
                         dict(tp=0, fp=1, fn=0, coverage=1, precision=0, recall=None))
        self.assertEqual(evaluate(resolve(PROFILES, [MATILDA]), [(*KEY, MEMBER)]),
                         dict(tp=0, fp=0, fn=1, coverage=0, precision=None, recall=0))
        self.assertEqual(evaluate([], [], []),
                         dict(tp=0, fp=0, fn=0, coverage=None, precision=None, recall=None))

    def test_truth_keys_and_members(self):
        rows = resolve(PROFILES, [MATILDA])
        label = (*KEY, MEMBER)
        for truth in ([], [label, label], [label, TRUTH[0]], [(KEY[0].upper(), *label[1:])],
                      [(KEY[0], KEY[1] + ' ', MEMBER)], [(*KEY, MEMBER.lower())],
                      [(*KEY, ' ' + MEMBER)]):
            with self.subTest(truth=truth), self.assertRaises(INVALID):
                evaluate(rows, truth, PROFILES)
        with self.assertRaises(INVALID):
            evaluate(rows * 2, [label])


def csv_bytes(header, rows):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(header.split(','))
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8')


class CommandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / 'decisions.csv'
        self.review = self.root / 'review.csv'
        self.script = ROOT / 'arena.py'

    def run_cli(self, *args):
        return subprocess.run([sys.executable, '-B', str(self.script), *map(str, args)],
                              cwd=self.root, capture_output=True, timeout=30)

    def success(self, *args):
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads(result.stderr)
        self.assertIsInstance(summary, dict)
        for contact in (EMAIL, PHONE, PHONE.replace('.', ''), MATILDA[2]):
            self.assertNotIn(contact.encode(), result.stdout + result.stderr)
        return result.stdout, summary

    def test_public_reports(self):
        expected = (REPORTS / 'decisions.csv').read_bytes()
        self.assertEqual(self.success()[0], expected)
        self.assertEqual(self.success('--review', self.review)[0], expected)
        self.assertEqual(self.review.read_bytes(), (REPORTS / 'review.csv').read_bytes())

    def private_inputs(self, *, labeled=False):
        # Limiting the roster to two venues makes the Paramount phone unique.
        self.profiles = self.root / 'profiles.csv'
        self.guests = self.root / 'guests.csv'
        self.truth = self.root / 'truth.csv'
        self.profiles.write_bytes(b'\xef\xbb\xbf' + csv_bytes('member,email,phone', PROFILES[:2]))
        self.guests.write_bytes(csv_bytes('source,guest,email,phone', GUESTS[:2] + GUESTS[-2:]))
        args = ('--profiles', self.profiles, '--guests', self.guests)
        if labeled:
            self.truth.write_bytes(csv_bytes('source,guest,member', TRUTH[:2] + TRUTH[-2:]))
            args += ('--truth', self.truth)
        return args

    def test_strict_reviews_single_contacts(self):
        args = self.private_inputs()
        self.guests.write_bytes(csv_bytes('source,guest,email,phone', [
            ('crm', 'a', EMAIL, ''), ('crm', 'b', '', PHONE), ('crm', 'c', EMAIL, PHONE)]))
        self.assertEqual(self.success(*args)[1]['matched'], 3)
        stdout, summary = self.success(*args, '--strict', '--review', self.review)
        review = [('crm', 'a', 'ambiguous', '', 'single_contact', 1, 0, 0),
                  ('crm', 'b', 'ambiguous', '', 'single_contact', 0, 1, 0)]
        self.assertEqual(self.review.read_bytes(), csv_bytes(HEADER, review))
        self.assertEqual(stdout, csv_bytes(HEADER, review + [
            ('crm', 'c', 'matched', MEMBER, 'unique', 1, 1, 1)]))
        self.assertEqual(summary['ambiguous'], 2)
        self.assertEqual(summary['coverage'], 1/3)

    def test_private_without_labels_and_with_changed_truth(self):
        args = self.private_inputs()
        rows = resolve(PROFILES[:2], GUESTS[:2] + GUESTS[-2:])
        expected = csv_bytes(HEADER, rows)
        review = csv_bytes(HEADER, [d for d in rows if d.status != 'matched'])
        stdout, summary = self.success(*args, '--review', self.review)
        self.assertEqual(stdout, expected)
        self.assertEqual(self.review.read_bytes(), review)
        self.assertNotIn('precision', summary)
        self.assertNotIn('recall', summary)

        changed = [(*TRUTH[0][:2], PARAMOUNT[0]), TRUTH[1], *TRUTH[-2:]]
        self.truth.write_bytes(csv_bytes('source,guest,member', changed))
        self.output.write_bytes(review)
        stdout, _ = self.success(*args, '--truth', self.truth, '--output', self.output,
                                 '--review', self.review)
        self.assertEqual(stdout, b'')
        self.assertEqual(self.output.read_bytes(), expected)
        self.assertEqual(self.review.read_bytes(), review)

    def reject(self, *args):
        def snapshot():
            return {p: p.read_bytes() for p in self.root.iterdir() if p.is_file()}

        before = snapshot()
        result = self.run_cli(*args)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b'')
        self.assertTrue(result.stderr)
        for value in (MEMBER, EMAIL, EMAIL.replace('@', '@@'), PHONE, MATILDA[1], MATILDA[2]):
            self.assertNotIn(value.lower().encode(), result.stderr.lower())
        self.assertEqual(snapshot(), before)

    def test_incomplete_private_run(self):
        self.private_inputs(labeled=True)
        self.reject('--profiles', self.profiles)
        self.reject('--guests', self.guests)
        self.reject('--truth', self.truth)

    def test_collisions(self):
        args = self.private_inputs(labeled=True)
        self.reject(*args, '--output', self.profiles)
        self.reject(*args, '--review', self.guests)
        self.reject(*args, '--output', self.truth)
        self.reject(*args, '--output', self.output, '--review', self.output)
        self.output.write_bytes((REPORTS / 'decisions.csv').read_bytes())
        self.reject(*args, '--output', self.output, '--review', self.root)

    def test_private_outputs_protect_public_csvs(self):
        args = self.private_inputs()
        for name in ('arena.py', 'resolve.sql'):
            (self.root / name).write_bytes((ROOT / name).read_bytes())
        self.script = self.root / 'arena.py'
        for folder, names in [('reports', ('decisions.csv', 'review.csv')),
                              ('data/venues', ('profiles.csv', 'guests.csv', 'truth.csv')),
                              ('templates', ('profiles.csv', 'guests.csv', 'truth.csv'))]:
            directory = self.root / folder
            directory.mkdir(parents=True)
            self.success(*args, '--output', directory / 'private.csv')
            for name in names:
                for flag in ('--output', '--review'):
                    with self.subTest(folder=folder, name=name, flag=flag):
                        path = directory / name
                        self.reject(*args, flag, path)
                        self.assertFalse(path.exists())

    def test_input_alias(self):
        args = self.private_inputs()
        try:
            os.link(self.profiles, self.output)
        except OSError as exc:
            self.skipTest(str(exc))
        self.reject(*args, '--output', self.output)

    def test_invalid_input_preserves_both_reports(self):
        args = (*self.private_inputs(labeled=True), '--output', self.output, '--review', self.review)
        self.output.write_bytes((REPORTS / 'decisions.csv').read_bytes())
        self.review.write_bytes((REPORTS / 'review.csv').read_bytes())
        profiles = self.profiles.read_bytes()
        guests = self.guests.read_bytes()
        truth = self.truth.read_bytes()
        for path, bad in (
            (self.profiles, b''),
            (self.guests, guests.splitlines()[0] + b'\n'),
            (self.profiles, profiles.replace(b'member', b'Member')),
            (self.guests, guests.replace(MATILDA[2].encode(), MATILDA[2].encode() + b',')),
            (self.guests, guests.replace(b',,' + PHONE.encode(), b',' + PHONE.encode())),
            (self.guests, guests.replace(b'teentix,', b'teentix ,')),
            (self.profiles, profiles.replace(b'@', b'@@')),
            (self.truth, truth.replace(MEMBER.encode(), MEMBER.lower().encode())),
            (self.truth, truth.replace(MATILDA[1].encode(), MATILDA[1].lower().encode())),
        ):
            with self.subTest(file=path.name, size=len(bad)):
                original = path.read_bytes()
                path.write_bytes(bad)
                try:
                    self.reject(*args)
                finally:
                    path.write_bytes(original)


if __name__ == '__main__':
    unittest.main()
