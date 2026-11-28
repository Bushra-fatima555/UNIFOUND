
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth import get_user_model

User = get_user_model()


class UNIFOUNDPasswordResetForm(PasswordResetForm):

    def get_users(self, email):
        return User.objects.filter(
            username="BushraFatima",
            email__iexact=email,
            is_active=True
        ).exclude(
            password=""
        ).iterator()
