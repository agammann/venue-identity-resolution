import sqlite3
import unittest
from collections import Counter

from arena import evaluate, read, resolve

PROFILES = read('profiles.csv', 'member email phone')
GUESTS = read('guests.csv', 'source guest email phone')
TRUTH = read('truth.csv', 'source guest member')


class ArenaTests(unittest.TestCase):
    def setUp(self):
        self.rows = resolve(PROFILES, GUESTS)

    def test_decisions(self):
        self.assertEqual(Counter(d.status for d in self.rows),
                         dict(matched=7, ambiguous=4, unmatched=3))
        for source, reasons in [
            ('ticketing', 'unique unique shared conflict blank unknown invalid'),
            ('concessions', 'unique unique shared partial unique unique unique')
        ]:
            group = [d for d in self.rows if d.source == source]
            self.assertEqual([d.reason for d in group], reasons.split())
            for d in group:
                self.assertEqual(d.status == 'matched', d.member is not None)

    def test_household_evidence(self):
        rows = {(d.source, d.guest): d for d in self.rows}
        self.assertEqual(rows['ticketing', '02'][3:], ('L2', 'unique', 1, 2, 1))
        self.assertEqual(rows['concessions', '02'][3:], ('L5', 'unique', 2, 1, 1))
        self.assertEqual(rows['ticketing', '04'][3:], (None, 'conflict', 1, 1, 0))

    def test_shared_contacts_never_suffice_even_with_one_common_owner(self):
        profiles = PROFILES + [('L7', 'crew@example.test', '2025550102')]
        row, = resolve(profiles, [('ticketing', '08', 'crew@example.test', '2025550102')])
        self.assertEqual(row[3:], (None, 'shared', 3, 3, 1))

    def test_no_guest_bridge(self):
        extra = [('ticketing', '08', '', '2025550198')]
        rows = resolve(PROFILES, GUESTS + extra)
        self.assertEqual(rows[:-1], self.rows)
        self.assertEqual(rows[-1].reason, 'unknown')

    def test_bad_email_vetoes_phone_and_tags_are_distinct(self):
        rows = resolve(PROFILES, [('ticketing', '01', 'quay@@example.test', '2025550101'),
                                  ('ticketing', '02', 'quay+vip@example.test', '')])
        self.assertEqual([d.reason for d in rows], ['invalid', 'unknown'])
        self.assertIsNone(evaluate(rows, TRUTH[:2])['precision'])

    def test_order_independence(self):
        self.assertEqual(resolve(PROFILES[::-1], GUESTS[::-1]), self.rows)
        self.assertEqual(evaluate(self.rows, TRUTH[::-1]), evaluate(self.rows, TRUTH))

    def test_bad_keys_abort_batch(self):
        for key in [('ticketing', ' 01 '), (' ', '01'), ('ticketing', '')]:
            with self.assertRaises(sqlite3.IntegrityError):
                resolve(PROFILES, GUESTS + [(*key, '', '')])
        with self.assertRaises(sqlite3.IntegrityError):
            resolve(PROFILES * 2, GUESTS)

    def test_scores_and_wrong_member(self):
        self.assertEqual(evaluate(self.rows, TRUTH),
                         dict(tp=7, fp=0, fn=4, coverage=.5, precision=1, recall=7/11))
        wrong = [self.rows[0]._replace(member='L2'), *self.rows[1:]]
        self.assertEqual(evaluate(wrong, TRUTH),
                         dict(tp=6, fp=1, fn=5, coverage=.5, precision=6/7, recall=6/11))

    def test_truth_requires_exact_keys(self):
        for truth in [TRUTH[1:], TRUTH * 2, TRUTH + [('ticketing', '08', '')]]:
            with self.assertRaises(ValueError):
                evaluate(self.rows, truth)
