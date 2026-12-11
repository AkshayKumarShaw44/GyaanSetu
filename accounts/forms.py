from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from .models import StudentProfile, TeacherProfile

User = get_user_model()


class LoginForm(forms.Form):
    """User authentication form supporting either username or email."""
    login_id = forms.CharField(
        label="University ID or Email",
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] focus:outline-none focus:ring-2 focus:ring-[#193653] focus:border-transparent bg-white text-[#25364A] placeholder-gray-400 text-sm transition',
            'placeholder': 'Enter your student/faculty ID or university email',
            'autofocus': True,
        })
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] focus:outline-none focus:ring-2 focus:ring-[#193653] focus:border-transparent bg-white text-[#25364A] placeholder-gray-400 text-sm transition',
            'placeholder': '••••••••',
        })
    )
    remember_me = forms.BooleanField(
        required=False,
        label="Remember this device",
        widget=forms.CheckboxInput(attrs={
            'class': 'w-4 h-4 text-[#193653] rounded border-gray-300 focus:ring-[#193653]'
        })
    )


class StudentRegistrationForm(forms.ModelForm):
    """Admin form for registering new students with academic profile details."""
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]',
            'placeholder': 'Initial student password'
        }),
        min_length=8
    )
    enrollment_number = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]',
            'placeholder': 'e.g. EN2024CS012'
        })
    )
    department = forms.ChoiceField(
        choices=(
            ('Computer Science & Engineering', 'Computer Science & Engineering'),
            ('Information Technology', 'Information Technology'),
            ('Electronics & Communication', 'Electronics & Communication'),
            ('Electrical Engineering', 'Electrical Engineering'),
            ('Mechanical Engineering', 'Mechanical Engineering'),
            ('Civil Engineering', 'Civil Engineering'),
            ('Mathematics & Computing', 'Mathematics & Computing'),
            ('Physics & Applied Sciences', 'Physics & Applied Sciences'),
        ),
        widget=forms.Select(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white'
        })
    )
    semester = forms.IntegerField(
        min_value=1,
        max_value=8,
        initial=1,
        widget=forms.NumberInput(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]'
        })
    )
    academic_year = forms.CharField(
        initial="2024-2028",
        widget=forms.TextInput(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]',
            'placeholder': 'e.g. 2024-2028'
        })
    )
    bio = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]',
            'rows': 3,
            'placeholder': 'Student academic interest / bio (optional)'
        })
    )
    profile_image = forms.ImageField(required=False)

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'password']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]', 'placeholder': 'e.g. rohit.sharma'}),
            'email': forms.EmailInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]', 'placeholder': 'student@university.edu'}),
            'first_name': forms.TextInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]', 'placeholder': 'First name'}),
            'last_name': forms.TextInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]', 'placeholder': 'Last name'}),
        }

    def clean_enrollment_number(self):
        enrollment = self.cleaned_data.get('enrollment_number')
        if StudentProfile.objects.filter(enrollment_number__iexact=enrollment).exists():
            raise ValidationError("A student with this enrollment number is already registered.")
        return enrollment.upper()

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'student'
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            StudentProfile.objects.create(
                user=user,
                enrollment_number=self.cleaned_data['enrollment_number'],
                department=self.cleaned_data['department'],
                semester=self.cleaned_data['semester'],
                academic_year=self.cleaned_data['academic_year'],
                bio=self.cleaned_data.get('bio', ''),
                profile_image=self.cleaned_data.get('profile_image')
            )
        return user


class TeacherRegistrationForm(forms.ModelForm):
    """Admin form for registering new faculty / teachers."""
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]',
            'placeholder': 'Initial faculty password'
        }),
        min_length=8
    )
    faculty_id = forms.CharField(
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]',
            'placeholder': 'e.g. FAC-CSE-045'
        })
    )
    department = forms.ChoiceField(
        choices=(
            ('Computer Science & Engineering', 'Computer Science & Engineering'),
            ('Information Technology', 'Information Technology'),
            ('Electronics & Communication', 'Electronics & Communication'),
            ('Electrical Engineering', 'Electrical Engineering'),
            ('Mechanical Engineering', 'Mechanical Engineering'),
            ('Civil Engineering', 'Civil Engineering'),
            ('Mathematics & Computing', 'Mathematics & Computing'),
            ('Physics & Applied Sciences', 'Physics & Applied Sciences'),
        ),
        widget=forms.Select(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white'
        })
    )
    designation = forms.ChoiceField(
        choices=(
            ('Professor', 'Professor'),
            ('Associate Professor', 'Associate Professor'),
            ('Assistant Professor', 'Assistant Professor'),
            ('Head of Department', 'Head of Department'),
            ('Visiting Faculty', 'Visiting Faculty'),
        ),
        widget=forms.Select(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white'
        })
    )
    office_room = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]',
            'placeholder': 'e.g. Block B, Cabin 304'
        })
    )
    bio = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]',
            'rows': 3,
            'placeholder': 'Faculty specialization & research areas'
        })
    )
    profile_image = forms.ImageField(required=False)

    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'password']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]', 'placeholder': 'e.g. dr.ananya.roy'}),
            'email': forms.EmailInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]', 'placeholder': 'faculty@university.edu'}),
            'first_name': forms.TextInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]', 'placeholder': 'First name'}),
            'last_name': forms.TextInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]', 'placeholder': 'Last name'}),
        }

    def clean_faculty_id(self):
        faculty_id = self.cleaned_data.get('faculty_id')
        if TeacherProfile.objects.filter(faculty_id__iexact=faculty_id).exists():
            raise ValidationError("A faculty member with this Faculty ID already exists.")
        return faculty_id.upper()

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'teacher'
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
            TeacherProfile.objects.create(
                user=user,
                faculty_id=self.cleaned_data['faculty_id'],
                department=self.cleaned_data['department'],
                designation=self.cleaned_data['designation'],
                office_room=self.cleaned_data.get('office_room', ''),
                bio=self.cleaned_data.get('bio', ''),
                profile_image=self.cleaned_data.get('profile_image')
            )
        return user


class StudentProfileEditForm(forms.ModelForm):
    """Student profile self-editing form (permitted fields only)."""
    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100)
    bio = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}))
    phone_number = forms.CharField(required=False, max_length=20)
    profile_image = forms.ImageField(required=False)

    class Meta:
        model = StudentProfile
        fields = ['bio', 'phone_number', 'profile_image']

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['first_name'].initial = self.user.first_name
            self.fields['last_name'].initial = self.user.last_name
            for field in self.fields.values():
                field.widget.attrs.update({
                    'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]'
                })

    def save(self, commit=True):
        profile = super().save(commit=False)
        if self.user:
            self.user.first_name = self.cleaned_data['first_name']
            self.user.last_name = self.cleaned_data['last_name']
            self.user.save()
        if commit:
            profile.save()
        return profile


class TeacherProfileEditForm(forms.ModelForm):
    """Faculty profile self-editing form."""
    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100)
    designation = forms.CharField(max_length=100)
    office_room = forms.CharField(required=False, max_length=100)
    bio = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 4}))
    profile_image = forms.ImageField(required=False)

    class Meta:
        model = TeacherProfile
        fields = ['designation', 'office_room', 'bio', 'profile_image']

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        if self.user:
            self.fields['first_name'].initial = self.user.first_name
            self.fields['last_name'].initial = self.user.last_name
            for field in self.fields.values():
                field.widget.attrs.update({
                    'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653]'
                })

    def save(self, commit=True):
        profile = super().save(commit=False)
        if self.user:
            self.user.first_name = self.cleaned_data['first_name']
            self.user.last_name = self.cleaned_data['last_name']
            self.user.save()
        if commit:
            profile.save()
        return profile


class AdminStudentEditForm(forms.ModelForm):
    """Admin form to update student enrollment details and identity."""
    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100)
    email = forms.EmailField()
    is_active = forms.BooleanField(required=False, label="Account Active")

    class Meta:
        model = StudentProfile
        fields = ['enrollment_number', 'department', 'semester', 'academic_year', 'bio']

    def __init__(self, *args, **kwargs):
        self.student_user = kwargs.pop('student_user', None)
        super().__init__(*args, **kwargs)
        if self.student_user:
            self.fields['first_name'].initial = self.student_user.first_name
            self.fields['last_name'].initial = self.student_user.last_name
            self.fields['email'].initial = self.student_user.email
            self.fields['is_active'].initial = self.student_user.is_active
        for name, field in self.fields.items():
            if name != 'is_active':
                field.widget.attrs.update({
                    'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white'
                })

    def save(self, commit=True):
        profile = super().save(commit=False)
        if self.student_user:
            self.student_user.first_name = self.cleaned_data['first_name']
            self.student_user.last_name = self.cleaned_data['last_name']
            self.student_user.email = self.cleaned_data['email']
            self.student_user.is_active = self.cleaned_data.get('is_active', True)
            self.student_user.save()
        if commit:
            profile.save()
        return profile


class AdminTeacherEditForm(forms.ModelForm):
    """Admin form to update faculty profile, permissions, and assigned subjects."""
    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100)
    email = forms.EmailField()
    is_active = forms.BooleanField(required=False, label="Faculty Account Active")

    class Meta:
        model = TeacherProfile
        fields = ['faculty_id', 'department', 'designation', 'office_room', 'bio']

    def __init__(self, *args, **kwargs):
        from academics.models import Subject
        self.teacher_user = kwargs.pop('teacher_user', None)
        super().__init__(*args, **kwargs)
        self.fields['assigned_subjects'] = forms.ModelMultipleChoiceField(
            queryset=Subject.objects.filter(is_archived=False),
            required=False,
            widget=forms.SelectMultiple(attrs={
                'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white',
                'size': 5,
            }),
            help_text="Hold Ctrl / Cmd to assign multiple subjects to this faculty member."
        )
        if self.teacher_user:
            self.fields['first_name'].initial = self.teacher_user.first_name
            self.fields['last_name'].initial = self.teacher_user.last_name
            self.fields['email'].initial = self.teacher_user.email
            self.fields['is_active'].initial = self.teacher_user.is_active
            self.fields['assigned_subjects'].initial = self.teacher_user.assigned_subjects.all()
        for name, field in self.fields.items():
            if name not in ('is_active', 'assigned_subjects'):
                field.widget.attrs.update({
                    'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white'
                })

    def save(self, commit=True):
        profile = super().save(commit=False)
        if self.teacher_user:
            self.teacher_user.first_name = self.cleaned_data['first_name']
            self.teacher_user.last_name = self.cleaned_data['last_name']
            self.teacher_user.email = self.cleaned_data['email']
            self.teacher_user.is_active = self.cleaned_data.get('is_active', True)
            self.teacher_user.save()
            selected_subjects = self.cleaned_data.get('assigned_subjects')
            if selected_subjects is not None:
                self.teacher_user.assigned_subjects.set(selected_subjects)
        if commit:
            profile.save()
        return profile


class PasswordResetRequestForm(forms.Form):
    """Academic password recovery request form."""
    email_or_username = forms.CharField(
        label="University Email or Username",
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white text-sm',
            'placeholder': 'Enter your registered email or university ID'
        })
    )


class SetNewPasswordForm(forms.Form):
    """Secure new password confirmation form."""
    new_password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white text-sm',
            'placeholder': 'Minimum 8 characters'
        })
    )
    confirm_password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white text-sm',
            'placeholder': 'Re-enter new password'
        })
    )

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get('new_password')
        p2 = cleaned.get('confirm_password')
        if p1 and p2 and p1 != p2:
            raise ValidationError("Passwords do not match.")
        return cleaned


