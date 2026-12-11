from django import forms
from .models import Question, Answer, Comment, Subject
from accounts.models import User


class QuestionForm(forms.ModelForm):
    """Academic question submission and editing form."""
    class Meta:
        model = Question
        fields = ['title', 'subject', 'description', 'code_snippet', 'tags', 'attachment']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white placeholder-gray-400 font-medium',
                'placeholder': 'What is your academic question or doubt? Be specific...',
            }),
            'subject': forms.Select(attrs={
                'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white text-[#25364A]',
            }),
            'description': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white placeholder-gray-400 font-mono text-sm leading-relaxed',
                'rows': 6,
                'placeholder': 'Describe your academic doubt in detail. Explain what you have tried, relevant concepts, and where you are stuck...',
            }),
            'code_snippet': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-[#fbfaf8] text-[#193653] font-mono text-xs leading-relaxed',
                'rows': 4,
                'placeholder': '// Paste optional code snippet, formula, or pseudo-code here',
            }),
            'tags': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2.5 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white placeholder-gray-400',
                'placeholder': 'e.g. dynamic-programming, graphs, time-complexity',
            }),
            'attachment': forms.FileInput(attrs={
                'class': 'w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-none file:border-0 file:text-xs file:font-semibold file:bg-[#193653] file:text-white hover:file:bg-[#294C68]',
            })
        }


class AnswerForm(forms.ModelForm):
    """Academic answer submission form for faculty and peer students."""
    class Meta:
        model = Answer
        fields = ['body', 'code_snippet', 'attachment']
        widgets = {
            'body': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white placeholder-gray-400 leading-relaxed',
                'rows': 5,
                'placeholder': 'Write a comprehensive, step-by-step academic explanation...',
            }),
            'code_snippet': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-[#fbfaf8] text-[#193653] font-mono text-xs leading-relaxed',
                'rows': 4,
                'placeholder': '// Optional code solution or mathematical derivation',
            }),
            'attachment': forms.FileInput(attrs={
                'class': 'text-sm text-gray-500 file:mr-3 file:py-1.5 file:px-3 file:rounded-none file:border-0 file:text-xs file:font-semibold file:bg-gray-100 file:text-gray-700 hover:file:bg-gray-200',
            })
        }


class CommentForm(forms.ModelForm):
    """Clarification comment form."""
    class Meta:
        model = Comment
        fields = ['body']
        widgets = {
            'body': forms.TextInput(attrs={
                'class': 'w-full px-3.5 py-1.5 rounded-none border border-[#C6BFA9] text-xs focus:outline-none focus:ring-1 focus:ring-[#193653] bg-white placeholder-gray-400',
                'placeholder': 'Add a constructive comment or ask for clarification...',
            })
        }


class SubjectForm(forms.ModelForm):
    """Admin form to create and manage university subjects."""
    assigned_teachers = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(role='teacher'),
        required=False,
        widget=forms.SelectMultiple(attrs={
            'class': 'w-full px-4 py-2 rounded-none border border-[#C6BFA9] text-sm focus:outline-none focus:ring-2 focus:ring-[#193653] bg-white',
            'size': 4
        })
    )

    class Meta:
        model = Subject
        fields = ['name', 'subject_code', 'department', 'semester', 'description', 'assigned_teachers']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm', 'placeholder': 'e.g. Database Management Systems'}),
            'subject_code': forms.TextInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm', 'placeholder': 'e.g. CS401'}),
            'department': forms.TextInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm', 'placeholder': 'e.g. Computer Science & Engineering'}),
            'semester': forms.NumberInput(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm'}),
            'description': forms.Textarea(attrs={'class': 'w-full px-3.5 py-2 rounded-none border border-[#C6BFA9] text-sm', 'rows': 3}),
        }
