"""Passing a quiz completes the topic and unlocks the next one. Offline.

Run from backend/:  python test_progress.py
"""
import unittest
from unittest import mock

from test_auth import app, token  # sets up the in-memory database and test key
from app import emotional_agent


class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.c = app.test_client()

    def plan(self, who):
        r = self.c.post('/api/study-plans/generate', json={}, headers=who)
        self.assertEqual(r.status_code, 200)
        return {c['id']: c['status'] for c in r.get_json()}

    def log(self, who, action, is_correct, concept='python_basics', **extra):
        r = self.c.post('/api/interactions', headers=who, json={
            'concept_id': concept, 'action': action, 'is_correct': is_correct,
            'skip_intervention': True, **extra})
        self.assertEqual(r.status_code, 200)
        return r.get_json()

    def me(self, who):
        return self.c.get('/api/learners/me', headers=who).get_json()

    def completed(self, who):
        return self.me(who)['completed_concepts']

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

    def test_failed_quizzes_raise_the_risk_score(self):
        who = token('quiz-risk')
        self.assertEqual(self.me(who)['risk_score'], 0)
        self.log(who, 'quiz_completed', True)
        self.log(who, 'quiz_completed', False, concept='statistics_101')
        self.assertEqual(self.me(who)['risk_score'], 50)

    def test_failing_a_completed_topic_twice_puts_it_up_for_review(self):
        who = token('quiz-review')
        self.log(who, 'quiz_completed', True)
        self.log(who, 'quiz_completed', False)
        self.log(who, 'quiz_completed', False)
        self.assertEqual(self.plan(who)['python_basics'], 'review')

    def test_interventions_are_only_generated_for_pages_that_show_them(self):
        with mock.patch.object(emotional_agent, 'get_intervention_content',
                               return_value={'type': 'hint'}) as generate:
            hidden = self.log(token('no-hint'), 'quiz_completed', False)
            self.assertIsNone(hidden['intervention'])
            generate.assert_not_called()
            shown = self.log(token('hint'), 'submit_answer', False, skip_intervention=False)
            self.assertEqual(shown['intervention'], {'type': 'hint'})

    def test_long_typed_topic_fits_the_database_column(self):
        who = token('long-topic')
        self.log(who, 'submit_answer', False, concept='x' * 80)
        self.assertEqual(self.me(who)['interaction_log'][0]['concept_id'], 'x' * 50)

    def test_progress_stays_with_its_own_learner(self):
        self.log(token('learner-a'), 'quiz_completed', True)
        self.assertEqual(self.completed(token('learner-b')), [])


if __name__ == '__main__':
    unittest.main()
