from django.contrib.auth.forms import BaseUserCreationForm, UserChangeForm

from .models import User
from .validators import normalize_phone_number


class AdminUserCreationForm(BaseUserCreationForm):
    class Meta:
        model = User
        fields = ("phone_number",)

    def clean_phone_number(self):
        return normalize_phone_number(self.cleaned_data["phone_number"])


class AdminUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"
