from django.conf import settings
from django.shortcuts import render, redirect

from .forms import UNIFOUNDPasswordResetForm


def custom_password_reset(request):
    if request.method == "POST":
        form = UNIFOUNDPasswordResetForm(request.POST)

        if form.is_valid():
            try:
                form.save(
                    request=request,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    email_template_name="accounts/password_reset_email.txt",
                    html_email_template_name="accounts/password_reset_email.html",
                    subject_template_name="accounts/password_reset_subject.txt",
                    use_https=request.is_secure(),
                )

                print("UNIFOUND PASSWORD RESET EMAIL PROCESS COMPLETED")
                return redirect("password_reset_done")

            except Exception as error:
                print("UNIFOUND EMAIL ERROR:", repr(error))
                raise
    else:
        form = UNIFOUNDPasswordResetForm()

    return render(
        request,
        "accounts/password_reset.html",
        {"form": form}
    )
