
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import authenticate
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.models import User
from django.db import transaction, IntegrityError
from django.core.mail import send_mail

from .models import StudentProfile


# Landing Page
def landing(request):
    return render(request, 'landing.html')


# Student Signup
def signup(request):

    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect('dashboard')
        return redirect('item_list')

    if request.method == 'POST':

        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        roll_number = request.POST.get('roll_number', '').strip()
        department = request.POST.get('department', '').strip()
        semester = request.POST.get('semester', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        full_name = f"{first_name} {last_name}".strip()
        username = roll_number

        if not all([
            first_name, last_name, email, roll_number,
            department, semester, password, confirm_password
        ]):
            messages.error(
                request,
                'Please fill in all required fields.'
            )

        elif password != confirm_password:
            messages.error(
                request,
                'Passwords do not match.'
            )

        elif len(password) < 8:
            messages.error(
                request,
                'Password must contain at least 8 characters.'
            )

        elif User.objects.filter(username=username).exists():
            messages.error(
                request,
                'This roll number is already being used.'
            )

        elif User.objects.filter(email__iexact=email).exists():
            messages.error(
                request,
                'Email already exists.'
            )

        elif StudentProfile.objects.filter(
            roll_number=roll_number
        ).exists():
            messages.error(
                request,
                'Roll number already registered.'
            )

        elif department not in dict(
            StudentProfile.DEPARTMENT_CHOICES
        ):
            messages.error(
                request,
                'Please select a valid department.'
            )

        elif (
            not semester.isdigit()
            or int(semester) not in dict(
                StudentProfile.SEMESTER_CHOICES
            )
        ):
            messages.error(
                request,
                'Please select a valid semester.'
            )

        else:
            try:
                with transaction.atomic():

                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        password=password,
                        first_name=first_name,
                        last_name=last_name,
                        is_staff=False,
                        is_superuser=False
                    )

                    StudentProfile.objects.create(
                        user=user,
                        full_name=full_name,
                        roll_number=roll_number,
                        department=department,
                        semester=int(semester)
                    )

                try:
                    send_mail(
                        subject='Welcome to UNIFOUND!',
                        message=f'''Hello {full_name},

Welcome to UNIFOUND!

Your student account has been successfully created.

You can now log in using your email and password.

Thank you,
UNIFOUND Team
''',
                        from_email=None,
                        recipient_list=[email],
                        fail_silently=False,
                    )

                    messages.success(
                        request,
                        'Account created successfully! Welcome email sent. Please log in.'
                    )

                except Exception as e:
                    print('SIGNUP EMAIL ERROR:', e)

                    messages.warning(
                        request,
                        'Account created successfully, but welcome email could not be sent.'
                    )

                return redirect('login')

            except IntegrityError:
                messages.error(
                    request,
                    'Roll number, email or account is already registered.'
                )

    return render(request, 'signup.html')


# Student and Admin Login
def login(request):

    if request.method == 'POST':

        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        user_record = User.objects.filter(
            email__iexact=email
        ).first()

        if user_record:

            user = authenticate(
                request,
                username=user_record.username,
                password=password
            )

            if user is not None:

                auth_login(request, user)

                if user.is_staff:
                    return redirect('dashboard')

                return redirect('item_list')

        messages.error(
            request,
            'Invalid email or password.'
        )

    return render(request, 'login.html')


# Logout
# GET: Redirect to landing without logging out.
# POST: Log out the authenticated user and redirect.
def logout(request):

    if request.method == 'POST':

        auth_logout(request)

        messages.success(
            request,
            'You have been logged out.'
        )

    return redirect('landing')


# Admin Login Page
def admin_login(request):
    return render(request, 'admin_login.html')
