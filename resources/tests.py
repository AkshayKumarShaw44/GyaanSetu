from django.test import TestCase, Client
from django.urls import reverse
from django.core.files.uploadedfile import SimpleUploadedFile
from accounts.models import User, StudentProfile, TeacherProfile
from academics.models import Subject
from resources.models import NoteResource


class StudyMaterialSecurityAndVerificationTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username='prof_dbms',
            email='dbms@gyaansetu.test',
            password='TeacherPass123!',
            role='teacher',
            first_name='Prof',
            last_name='Kulkarni',
        )
        TeacherProfile.objects.create(user=self.teacher, faculty_id='FAC-201', department='CSE')

        self.student = User.objects.create_user(
            username='student_notes',
            email='notes@gyaansetu.test',
            password='StudentPass123!',
            role='student',
            first_name='Kiran',
            last_name='Verma',
        )
        StudentProfile.objects.create(user=self.student, enrollment_number='EN24CS201', department='CSE', semester=4)

        self.other_student = User.objects.create_user(
            username='other_student',
            email='other@gyaansetu.test',
            password='StudentPass123!',
            role='student',
            first_name='Neha',
            last_name='Kapoor',
        )
        StudentProfile.objects.create(user=self.other_student, enrollment_number='EN24CS202', department='CSE', semester=4)

        self.subject = Subject.objects.create(
            name='Database Management Systems',
            subject_code='CS401',
            department='CSE',
            semester=4,
        )
        self.subject.assigned_teachers.add(self.teacher)

    def _login(self, client, username, password):
        return client.post(reverse('accounts:login'), {'login_id': username, 'password': password})

    def test_valid_pdf_upload_accepted_as_pending_for_student(self):
        client = Client()
        self._login(client, 'student_notes', 'StudentPass123!')
        valid_pdf = SimpleUploadedFile('normalization.pdf', b'%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF', content_type='application/pdf')

        res = client.post(reverse('resources:upload_resource'), {
            'title': 'BCNF and 3NF Notes',
            'subject': str(self.subject.id),
            'semester': 4,
            'unit': 'Unit 2',
            'resource_type': 'lecture_note',
            'description': 'Normalization lecture notes',
            'file': valid_pdf,
        })
        self.assertEqual(res.status_code, 302)
        resource = NoteResource.objects.get(title='BCNF and 3NF Notes')
        self.assertEqual(resource.verification_status, 'pending')
        self.assertFalse(resource.is_official)
        resource.file.delete(save=False)

    def test_invalid_executable_and_disguised_pdf_rejected(self):
        client = Client()
        self._login(client, 'student_notes', 'StudentPass123!')

        exe_file = SimpleUploadedFile('malware.exe', b'MZ\x90\x00', content_type='application/octet-stream')
        res_exe = client.post(reverse('resources:upload_resource'), {
            'title': 'Bad Exe',
            'subject': str(self.subject.id),
            'semester': 4,
            'unit': 'Unit 1',
            'resource_type': 'lecture_note',
            'file': exe_file,
        })
        self.assertEqual(res_exe.status_code, 200)
        self.assertEqual(NoteResource.objects.count(), 0)

        fake_pdf = SimpleUploadedFile('fake.pdf', b'MZ_NOT_A_REAL_PDF', content_type='application/pdf')
        res_fake = client.post(reverse('resources:upload_resource'), {
            'title': 'Fake PDF',
            'subject': str(self.subject.id),
            'semester': 4,
            'unit': 'Unit 1',
            'resource_type': 'lecture_note',
            'file': fake_pdf,
        })
        self.assertEqual(res_fake.status_code, 200)
        self.assertEqual(NoteResource.objects.count(), 0)

    def test_oversized_file_rejected(self):
        client = Client()
        self._login(client, 'student_notes', 'StudentPass123!')
        oversized = SimpleUploadedFile('huge.pdf', b'%PDF-1.4\n' + (b'0' * (11 * 1024 * 1024)), content_type='application/pdf')
        res = client.post(reverse('resources:upload_resource'), {
            'title': 'Oversized Notes',
            'subject': str(self.subject.id),
            'semester': 4,
            'unit': 'Unit 1',
            'resource_type': 'lecture_note',
            'file': oversized,
        })
        self.assertEqual(res.status_code, 200)
        self.assertEqual(NoteResource.objects.count(), 0)

    def test_student_cannot_approve_or_access_unapproved_other_resource(self):
        valid_pdf = SimpleUploadedFile('draft.pdf', b'%PDF-1.4\n%%EOF', content_type='application/pdf')
        res_obj = NoteResource.objects.create(
            title='Draft Notes',
            uploaded_by=self.student,
            subject=self.subject,
            file=valid_pdf,
            verification_status='pending',
        )

        try:
            c_s = Client()
            self._login(c_s, 'student_notes', 'StudentPass123!')
            res_verify = c_s.post(reverse('resources:verify_resource', args=[res_obj.id]))
            self.assertEqual(res_verify.status_code, 302)
            self.assertIn('/unauthorized/', res_verify.url)
            res_obj.refresh_from_db()
            self.assertEqual(res_obj.verification_status, 'pending')

            c_other = Client()
            self._login(c_other, 'other_student', 'StudentPass123!')
            res_detail = c_other.get(reverse('resources:resource_detail', args=[res_obj.id]))
            self.assertEqual(res_detail.status_code, 302)
            res_dl = c_other.get(reverse('resources:download_resource', args=[res_obj.id]))
            self.assertEqual(res_dl.status_code, 404)

            c_teacher = Client()
            self._login(c_teacher, 'prof_dbms', 'TeacherPass123!')
            c_teacher.post(reverse('resources:verify_resource', args=[res_obj.id]), {
                'verification_note': 'Approved for Semester 4.'
            })
            res_obj.refresh_from_db()
            self.assertEqual(res_obj.verification_status, 'approved')
            self.assertEqual(res_obj.verified_by, self.teacher)
        finally:
            res_obj.file.delete(save=False)
