from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import AppUser


class SignupForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta(UserCreationForm.Meta):
        model = AppUser
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if AppUser.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email
