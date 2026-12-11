from django import forms
from .models import NoteResource
from .validators import validate_academic_file


class NoteResourceUploadForm(forms.ModelForm):
    """Academic study material upload form with strict security and size validation."""
    file = forms.FileField(
        validators=[validate_academic_file],
        widget=forms.FileInput(attrs={
            'class': 'w-full text-sm text-gray-500 file:mr-4 file:py-2.5 file:px-4 file:rounded-none file:border-0 file:text-xs file:font-semibold file:bg-[#193653] file:text-white hover:file:bg-[#294C68] cursor-pointer',
            'accept': '.pdf,.doc,.docx,.ppt,.pptx,.txt,.zip'
        })
    )

    class Meta:
        model = NoteResource
        fields = ['title', 'subject', 'semester', 'unit', 'resource_type', 'tags', 'description', 'file']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white placeholder-gray-400',
                'placeholder': 'e.g. Unit 3 - Tree Traversals and Balanced BSTs Lecture Notes',
            }),
            'subject': forms.Select(attrs={
                'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white',
            }),
            'semester': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white',
                'min': 1, 'max': 8
            }),
            'unit': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white placeholder-gray-400',
                'placeholder': 'e.g. Unit 3 or Module 2',
            }),
            'resource_type': forms.Select(attrs={
                'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white',
            }),
            'tags': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white placeholder-gray-400',
                'placeholder': 'e.g. trees, algorithms, midsem (optional)',
            }),
            'description': forms.Textarea(attrs={
                'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white placeholder-gray-400',
                'rows': 4,
                'placeholder': 'Provide an overview of the concepts covered, syllabus reference, or textbook alignment...',
            }),
        }

    def save(self, commit=True, user=None):
        instance = super().save(commit=False)
        if user:
            instance.uploaded_by = user
            if user.is_teacher or user.is_admin_user:
                instance.is_official = True
                instance.verification_status = 'approved'
                instance.verified_by = user
            else:
                instance.is_official = False
                instance.verification_status = 'pending'

        uploaded_file = self.cleaned_data.get('file')
        if uploaded_file:
            instance.file_name = uploaded_file.name
            instance.file_size_bytes = uploaded_file.size

        if commit:
            instance.save()
        return instance
