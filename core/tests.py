from django.test import TestCase, Client
from django.urls import reverse
from accounts.models import User, StudentProfile
from academics.models import Subject, Question
from core.models import Report


class CoreSearchModerationAndCookiesTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='core_admin',
            email='coreadmin@gyaansetu.test',
            password='AdminPass123!',
        )
        self.student = User.objects.create_user(
            username='core_student',
            email='corestudent@gyaansetu.test',
            password='StudentPass123!',
            role='student',
            first_name='Maya',
            last_name='Iyer',
        )
        StudentProfile.objects.create(user=self.student, enrollment_number='EN24CS301', department='CSE', semester=5)
        self.subject = Subject.objects.create(
            name='Operating Systems',
            subject_code='CS402',
            department='CSE',
            semester=5,
        )
        self.question = Question.objects.create(
            title='Explain Banker Algorithm for deadlock avoidance',
            description='How does the safety check work?',
            author=self.student,
            subject=self.subject,
            tags='deadlock, os',
        )

    def test_landing_page_and_global_search(self):
        client = Client()
        res_home = client.get(reverse('core:landing'))
        self.assertEqual(res_home.status_code, 200)
        self.assertContains(res_home, 'Knowledge Grows When We Share.')

        res_search = client.get(reverse('core:global_search'), {'q': 'Banker'})
        self.assertEqual(res_search.status_code, 200)
        self.assertContains(res_search, 'Banker Algorithm')

        res_suggest = client.get(reverse('core:search_suggestions'), {'q': 'Banker'})
        self.assertEqual(res_suggest.status_code, 200)
        self.assertTrue(len(res_suggest.json()['suggestions']) >= 1)

    def test_cookie_preference_persistence(self):
        client = Client()
        res = client.get(reverse('academics:question_list'), {'subject': str(self.subject.id)})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.cookies['gyaansetu_pref_subject'].value, str(self.subject.id))

    def test_report_submission_and_admin_resolution(self):
        c_student = Client()
        c_student.post(reverse('accounts:login'), {'login_id': 'core_student', 'password': 'StudentPass123!'})
        c_student.post(reverse('core:submit_report'), {
            'target_type': 'question',
            'target_id': str(self.question.id),
            'reason': 'incorrect',
            'description': 'Needs clarity check.',
        })
        report = Report.objects.first()
        self.assertIsNotNone(report)
        self.assertEqual(report.status, 'pending')

        c_admin = Client()
        c_admin.post(reverse('accounts:login'), {'login_id': 'core_admin', 'password': 'AdminPass123!'})
        c_admin.post(reverse('core:admin_resolve_report', args=[report.id]), {
            'action': 'take_action',
            'action_note': 'Closed for review.',
        })
        report.refresh_from_db()
        self.question.refresh_from_db()
        self.assertEqual(report.status, 'action_taken')
        self.assertEqual(self.question.status, 'closed')


class TemplateRenderAndAggregationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='render_admin',
            email='renderadmin@gyaansetu.test',
            password='AdminPass123!',
            first_name='Admin',
            last_name='User',
        )
        self.teacher = User.objects.create_user(
            username='render_teacher',
            email='renderteacher@gyaansetu.test',
            password='TeacherPass123!',
            role='teacher',
            first_name='Dr. Kavita',
            last_name='Rao',
        )
        from accounts.models import TeacherProfile
        TeacherProfile.objects.create(user=self.teacher, faculty_id='FAC-999', department='CSE')
        self.student = User.objects.create_user(
            username='render_student',
            email='renderstudent@gyaansetu.test',
            password='StudentPass123!',
            role='student',
            first_name='Rohan',
            last_name='Joshi',
        )
        StudentProfile.objects.create(user=self.student, enrollment_number='EN24CS999', department='CSE', semester=4)
        self.subject = Subject.objects.create(name='Computer Networks', subject_code='CS403', department='CSE', semester=4)
        self.subject.assigned_teachers.add(self.teacher)
        self.question = Question.objects.create(
            title='How does TCP congestion control adjust cwnd?',
            description='Explain slow start and AIMD.',
            author=self.student,
            subject=self.subject,
            tags='tcp, networks',
        )
        from academics.models import Answer
        Answer.objects.create(
            question=self.question,
            author=self.teacher,
            body='Slow start doubles cwnd every RTT until ssthresh.',
            is_faculty_verified=True,
            verified_by=self.teacher,
        )

    def test_all_key_pages_and_dashboards_render_200(self):
        c_student = Client()
        c_student.post(reverse('accounts:login'), {'login_id': 'render_student', 'password': 'StudentPass123!'})
        for url in [
            reverse('accounts:student_dashboard'),
            reverse('academics:question_list'),
            reverse('academics:question_detail', args=[self.question.id]),
            reverse('academics:ask_question'),
            reverse('academics:subject_list'),
            reverse('academics:subject_detail', args=[self.subject.id]),
            reverse('academics:bookmarks_list'),
            reverse('academics:leaderboard'),
            reverse('accounts:my_contributions'),
            reverse('resources:resource_list'),
            reverse('notifications:list'),
            reverse('accounts:profile'),
        ]:
            self.assertEqual(c_student.get(url).status_code, 200, f"Failed rendering {url}")

        c_teacher = Client()
        c_teacher.post(reverse('accounts:login'), {'login_id': 'render_teacher', 'password': 'TeacherPass123!'})
        for url in [
            reverse('accounts:teacher_dashboard'),
            reverse('academics:teacher_unanswered_queue'),
            reverse('academics:teacher_my_answers'),
            reverse('academics:teacher_verification_hub'),
            reverse('academics:teacher_subjects'),
            reverse('academics:teacher_discussions'),
            reverse('resources:pending_resources_queue'),
        ]:
            self.assertEqual(c_teacher.get(url).status_code, 200, f"Failed rendering {url}")

        c_admin = Client()
        c_admin.post(reverse('accounts:login'), {'login_id': 'render_admin', 'password': 'AdminPass123!'})
        for url in [
            reverse('accounts:admin_dashboard'),
            reverse('accounts:admin_students_list'),
            reverse('accounts:admin_teachers_list'),
            reverse('academics:admin_subjects'),
            reverse('academics:admin_questions'),
            reverse('academics:admin_verifications'),
            reverse('academics:admin_analytics'),
            reverse('resources:admin_resources_list'),
            reverse('core:admin_reports'),
            reverse('core:admin_announcements'),
            reverse('core:admin_settings'),
            reverse('core:admin_audit_logs'),
        ]:
            self.assertEqual(c_admin.get(url).status_code, 200, f"Failed rendering {url}")

