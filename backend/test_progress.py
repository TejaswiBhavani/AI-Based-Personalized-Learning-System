"""Passing a quiz completes the topic and unlocks the next one. Offline.

Run from backend/:  python test_progress.py
"""
import unittest

from test_auth import app, token  # sets up the in-memory database and test key


class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.c = app.test_client()

    def plan(self, who):
        r = self.c.post('/api/study-plans/generate', json={}, headers=who)
        self.assertEqual(r.status_code, 200)
        return {c['id']: c['status'] for c in r.get_json()}

    def log(self, who, action, is_correct, concept='python_basics'):
        r = self.c.post('/api/interactions', headers=who, json={
            'concept_id': concept, 'action': action, 'is_correct': is_correct})
        self.assertEqual(r.status_code, 200)

    def completed(self, who):
        return self.c.get('/api/learners/me', headers=who).get_json()['completed_concepts']

    def test_passed_quiz_unlocks_the_next_topic(self):
        who = token('quiz-pass')
        before = self.plan(who)
        self.assertEqual((before['python_basics'], before['numpy_basics'], before['pandas_intro']),
                         ('unlocked', 'locked', 'locked'))
        self.log(who, 'quiz_completed', True)
        after = self.plan(who)
        self.assertEqual((after['python_basics'], after['numpy_basics'], after['pandas_intro']),
                         ('completed', 'unlocked', 'locked'))

    def test_passing_twice_counts_once(self):
        who = token('quiz-twice')
        self.log(who, 'quiz_completed', True)
        self.log(who, 'quiz_completed', True)
        self.assertEqual(self.completed(who), ['python_basics'])

    def test_failed_quiz_or_single_answer_completes_nothing(self):
        who = token('quiz-fail')
        self.log(who, 'quiz_completed', False)
        self.log(who, 'submit_answer', True)
        self.assertEqual(self.completed(who), [])

    def test_progress_stays_with_its_own_learner(self):
        self.log(token('learner-a'), 'quiz_completed', True)
        self.assertEqual(self.completed(token('learner-b')), [])


if __name__ == '__main__':
    unittest.main()
