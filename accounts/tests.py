from django.test import TestCase, Client
from django.urls import reverse
from accounts.models import User, StudentProfile, TeacherProfile


class AuthenticationAndAuthorizationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='test_admin',
            email='admin@gyaansetu.test',
            password='AdminPassword123!',
            first_name='System',
            last_name='Admin',
        )
        self.teacher1 = User.objects.create_user(
            username='prof_roy',
            email='roy@gyaansetu.test',
            password='TeacherPassword123!',
            role='teacher',
            first_name='Ananya',
            last_name='Roy',
        )
        TeacherProfile.objects.create(
            user=self.teacher1,
            faculty_id='FAC-001',
            department='Computer Science & Engineering',
            designation='Professor',
        )
        self.teacher2 = User.objects.create_user(
            username='prof_das',
            email='das@gyaansetu.test',
            password='TeacherPassword123!',
            role='teacher',
            first_name='Suman',
            last_name='Das',
        )
        TeacherProfile.objects.create(
            user=self.teacher2,
            faculty_id='FAC-002',
            department='Computer Science & Engineering',
            designation='Assistant Professor',
        )
        self.student = User.objects.create_user(
            username='rohit_cs',
            email='rohit@gyaansetu.test',
            password='StudentPassword123!',
            role='student',
            first_name='Rohit',
            last_name='Sharma',
        )
        StudentProfile.objects.create(
            user=self.student,
            enrollment_number='EN2024CS001',
            department='Computer Science & Engineering',
            semester=4,
        )

    def _login(self, client, username, password):
        return client.post(reverse('accounts:login'), {
            'login_id': username,
            'password': password,
        })

    def test_anonymous_cannot_access_protected_dashboards(self):
        client = Client()
        for url_name in ['accounts:student_dashboard', 'accounts:teacher_dashboard', 'accounts:admin_dashboard']:
            res = client.get(reverse(url_name))
            self.assertEqual(res.status_code, 302)
            self.assertIn('/auth/login/', res.url)

    def test_login_redirects_to_correct_role_dashboards(self):
        c_student = Client()
        res_s = self._login(c_student, 'rohit_cs', 'StudentPassword123!')
        self.assertRedirects(res_s, reverse('accounts:student_dashboard'), fetch_redirect_response=True)

        c_teacher = Client()
        res_t = self._login(c_teacher, 'prof_roy', 'TeacherPassword123!')
        self.assertRedirects(res_t, reverse('accounts:teacher_dashboard'), fetch_redirect_response=True)

        c_admin = Client()
        res_a = self._login(c_admin, 'test_admin', 'AdminPassword123!')
        self.assertRedirects(res_a, reverse('accounts:admin_dashboard'), fetch_redirect_response=True)

    def test_login_supports_enrollment_number_and_faculty_id(self):
        c_student = Client()
        res_s = self._login(c_student, 'EN2024CS001', 'StudentPassword123!')
        self.assertEqual(res_s.status_code, 302)
        self.assertEqual(c_student.get(reverse('accounts:student_dashboard')).status_code, 200)

        c_teacher = Client()
        res_t = self._login(c_teacher, 'FAC-001', 'TeacherPassword123!')
        self.assertEqual(res_t.status_code, 302)
        self.assertEqual(c_teacher.get(reverse('accounts:teacher_dashboard')).status_code, 200)

    def test_student_cannot_access_admin_or_teacher_pages(self):
        client = Client()
        self._login(client, 'rohit_cs', 'StudentPassword123!')

        for url in [
            reverse('accounts:admin_dashboard'),
            reverse('accounts:admin_students_list'),
            reverse('accounts:admin_register_teacher'),
            reverse('accounts:teacher_dashboard'),
            reverse('academics:teacher_unanswered_queue'),
            reverse('resources:pending_resources_queue'),
        ]:
            res = client.get(url)
            self.assertEqual(res.status_code, 302)
            self.assertIn('/unauthorized/', res.url)

    def test_teacher_cannot_access_admin_pages(self):
        client = Client()
        self._login(client, 'prof_roy', 'TeacherPassword123!')

        for url in [
            reverse('accounts:admin_dashboard'),
            reverse('accounts:admin_students_list'),
            reverse('academics:admin_subjects'),
            reverse('core:admin_settings'),
        ]:
            res = client.get(url)
            self.assertEqual(res.status_code, 302)
            self.assertIn('/unauthorized/', res.url)

    def test_admin_can_access_admin_pages(self):
        client = Client()
        self._login(client, 'test_admin', 'AdminPassword123!')
        self.assertEqual(client.get(reverse('accounts:admin_dashboard')).status_code, 200)
        self.assertEqual(client.get(reverse('accounts:admin_students_list')).status_code, 200)
        self.assertEqual(client.get(reverse('accounts:admin_teachers_list')).status_code, 200)

    def test_users_cannot_modify_their_own_role(self):
        client = Client()
        self._login(client, 'rohit_cs', 'StudentPassword123!')
        client.post(reverse('accounts:edit_profile'), {
            'first_name': 'Rohit',
            'last_name': 'Sharma',
            'role': 'admin',
            'enrollment_number': 'HACKED999',
        })
        self.student.refresh_from_db()
        self.assertEqual(self.student.role, 'student')
        self.assertEqual(self.student.student_profile.enrollment_number, 'EN2024CS001')

    def test_teacher_cannot_modify_another_teacher_profile(self):
        client = Client()
        self._login(client, 'prof_roy', 'TeacherPassword123!')
        client.post(reverse('accounts:edit_profile'), {
            'first_name': 'Updated',
            'last_name': 'Roy',
            'designation': 'Head of Department',
            'user': str(self.teacher2.id),
        })
        self.teacher2.refresh_from_db()
        self.assertEqual(self.teacher2.first_name, 'Suman')
        self.assertEqual(self.teacher2.teacher_profile.designation, 'Assistant Professor')
