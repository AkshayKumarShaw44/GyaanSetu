import json
from django.test import TestCase, Client
from django.urls import reverse
from accounts.models import User, StudentProfile, TeacherProfile
from academics.models import Subject, Question, Answer, Upvote


class AcademicsQuestionAnswerVotingTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='prof_algo',
            email='algo@gyaansetu.test',
            password='TeacherPass123!',
            role='teacher',
            first_name='Dr. Arvind',
            last_name='Mehta',
        )
        TeacherProfile.objects.create(user=self.teacher, faculty_id='FAC-101', department='CSE')

        self.student1 = User.objects.create_user(
            username='student_one',
            email='s1@gyaansetu.test',
            password='StudentPass123!',
            role='student',
            first_name='Aarav',
            last_name='Patel',
        )
        StudentProfile.objects.create(user=self.student1, enrollment_number='EN24CS101', department='CSE', semester=3)

        self.student2 = User.objects.create_user(
            username='student_two',
            email='s2@gyaansetu.test',
            password='StudentPass123!',
            role='student',
            first_name='Priya',
            last_name='Nair',
        )
        StudentProfile.objects.create(user=self.student2, enrollment_number='EN24CS102', department='CSE', semester=3)

        self.subject = Subject.objects.create(
            name='Data Structures & Algorithms',
            subject_code='CS301',
            department='CSE',
            semester=3,
        )
        self.subject.assigned_teachers.add(self.teacher)

        self.question = Question.objects.create(
            title='How does AVL tree rotation preserve balance factor?',
            description='Please explain LL and LR rotations clearly.',
            author=self.student1,
            subject=self.subject,
            tags='avl, trees',
        )

    def _login(self, client, username, password):
        return client.post(reverse('accounts:login'), {'login_id': username, 'password': password})

    def test_student_can_create_question(self):
        client = Client()
        self._login(client, 'student_one', 'StudentPass123!')
        res = client.post(reverse('academics:ask_question'), {
            'title': 'Time complexity of Dijkstra with binary heap',
            'subject': str(self.subject.id),
            'description': 'Why is it O((V+E) log V)?',
            'tags': 'graphs, dijkstra',
        })
        self.assertEqual(res.status_code, 302)
        self.assertTrue(Question.objects.filter(title__icontains='Dijkstra').exists())

    def test_unauthenticated_cannot_submit_answer(self):
        client = Client()
        res = client.post(reverse('academics:submit_answer', args=[self.question.id]), {
            'body': 'Anonymous attempt',
        })
        self.assertEqual(res.status_code, 302)
        self.assertIn('/auth/login/', res.url)
        self.assertEqual(Answer.objects.count(), 0)

    def test_student_peer_answer_and_teacher_answer_and_verification(self):
        c_s2 = Client()
        self._login(c_s2, 'student_two', 'StudentPass123!')
        c_s2.post(reverse('academics:submit_answer', args=[self.question.id]), {
            'body': 'LL rotation performs a single right rotation.',
        })
        peer_ans = Answer.objects.get(author=self.student2)
        self.assertFalse(peer_ans.is_faculty_verified)

        # Student cannot verify an answer
        res_unauth_verify = c_s2.post(reverse('academics:verify_answer', args=[peer_ans.id]), {
            'verification_note': 'Self verified',
        })
        self.assertEqual(res_unauth_verify.status_code, 302)
        peer_ans.refresh_from_db()
        self.assertFalse(peer_ans.is_faculty_verified)

        # Teacher can verify peer answer and submit official teacher answer
        c_teacher = Client()
        self._login(c_teacher, 'prof_algo', 'TeacherPass123!')
        c_teacher.post(reverse('academics:verify_answer', args=[peer_ans.id]), {
            'verification_note': 'Correct explanation.',
        })
        peer_ans.refresh_from_db()
        self.assertTrue(peer_ans.is_faculty_verified)
        self.assertEqual(peer_ans.verified_by, self.teacher)

        c_teacher.post(reverse('academics:submit_answer', args=[self.question.id]), {
            'body': 'Formal proof of balance restoration.',
        })
        teacher_ans = Answer.objects.get(author=self.teacher)
        self.assertTrue(teacher_ans.is_faculty_verified)

    def test_only_question_owner_can_accept_answer(self):
        ans = Answer.objects.create(question=self.question, author=self.student2, body='Accepted candidate')

        c_s2 = Client()
        self._login(c_s2, 'student_two', 'StudentPass123!')
        c_s2.post(reverse('academics:accept_answer', args=[ans.id]))
        ans.refresh_from_db()
        self.assertFalse(ans.is_accepted)

        c_s1 = Client()
        self._login(c_s1, 'student_one', 'StudentPass123!')
        c_s1.post(reverse('academics:accept_answer', args=[ans.id]))
        ans.refresh_from_db()
        self.question.refresh_from_db()
        self.assertTrue(ans.is_accepted)
        self.assertEqual(self.question.status, 'resolved')

    def test_voting_rules_prevent_self_vote_and_duplicate_votes(self):
        ans = Answer.objects.create(question=self.question, author=self.student2, body='Helpful answer')

        c_s2 = Client()
        self._login(c_s2, 'student_two', 'StudentPass123!')
        res_self = c_s2.post(
            reverse('academics:vote_ajax'),
            data=json.dumps({'target_type': 'answer', 'target_id': str(ans.id)}),
            content_type='application/json',
        )
        self.assertEqual(res_self.status_code, 400)

        c_s1 = Client()
        self._login(c_s1, 'student_one', 'StudentPass123!')
        res1 = c_s1.post(
            reverse('academics:vote_ajax'),
            data=json.dumps({'target_type': 'answer', 'target_id': str(ans.id)}),
            content_type='application/json',
        )
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res1.json()['upvotes_count'], 1)
        self.assertTrue(res1.json()['voted'])
        self.assertEqual(Upvote.objects.filter(user=self.student1, target_id=str(ans.id)).count(), 1)

        res2 = c_s1.post(
            reverse('academics:vote_ajax'),
            data=json.dumps({'target_type': 'answer', 'target_id': str(ans.id)}),
            content_type='application/json',
        )
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res2.json()['upvotes_count'], 0)
        self.assertFalse(res2.json()['voted'])

    def test_session_based_view_counting(self):
        c1 = Client()
        c1.get(reverse('academics:question_detail', args=[self.question.id]))
        c1.get(reverse('academics:question_detail', args=[self.question.id]))
        self.question.refresh_from_db()
        self.assertEqual(self.question.views, 1)

        c2 = Client()
        c2.get(reverse('academics:question_detail', args=[self.question.id]))
        self.question.refresh_from_db()
        self.assertEqual(self.question.views, 2)
