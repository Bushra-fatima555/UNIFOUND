
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User
from django.contrib.messages import get_messages

from .models import StudentProfile


class StudentSignupTests(TestCase):

    def setUp(self):
        self.signup_url = reverse('signup')

        self.valid_data = {
            'first_name': 'Aeman',
            'last_name': 'Khan',
            'email': 'aeman@example.com',
            'roll_number': 'SE-001',
            'department': 'Software Engineering',
            'semester': '5',
            'password': 'StrongPass123',
            'confirm_password': 'StrongPass123',
        }

    def get_messages(self, response):
        return [str(message) for message in
                get_messages(response.wsgi_request)]

    @patch('accounts.views.send_mail')
    def test_signup_with_valid_details(self, mock_email):
        response = self.client.post(
            self.signup_url, self.valid_data
        )

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response, reverse('login'),
            fetch_redirect_response=False
        )

        user = User.objects.get(username='SE-001')

        self.assertEqual(user.email, 'aeman@example.com')
        self.assertTrue(user.check_password('StrongPass123'))

        profile = StudentProfile.objects.get(user=user)

        self.assertEqual(profile.full_name, 'Aeman Khan')
        self.assertEqual(profile.roll_number, 'SE-001')
        self.assertEqual(profile.department, 'Software Engineering')
        self.assertEqual(profile.semester, 5)

        mock_email.assert_called_once()

    def test_signup_with_missing_fields(self):
        data = self.valid_data.copy()
        data['first_name'] = ''

        response = self.client.post(self.signup_url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 0)

        self.assertIn(
            'Please fill in all required fields.',
            self.get_messages(response)
        )

    def test_signup_with_password_mismatch(self):
        data = self.valid_data.copy()
        data['confirm_password'] = 'DifferentPass123'

        response = self.client.post(self.signup_url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 0)

        self.assertIn(
            'Passwords do not match.',
            self.get_messages(response)
        )

    def test_signup_with_short_password(self):
        data = self.valid_data.copy()
        data['password'] = '12345'
        data['confirm_password'] = '12345'

        response = self.client.post(self.signup_url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 0)

        self.assertIn(
            'Password must contain at least 8 characters.',
            self.get_messages(response)
        )

    def test_signup_with_existing_email(self):
        User.objects.create_user(
            username='OLD-001',
            email='aeman@example.com',
            password='ExistingPass123'
        )

        response = self.client.post(
            self.signup_url, self.valid_data
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 1)

        self.assertIn(
            'Email already exists.',
            self.get_messages(response)
        )

    def test_signup_with_existing_roll_number(self):
        User.objects.create_user(
            username='SE-001',
            email='existing@example.com',
            password='ExistingPass123'
        )

        response = self.client.post(
            self.signup_url, self.valid_data
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            'This roll number is already being used.',
            self.get_messages(response)
        )

    def test_signup_with_invalid_department(self):
        data = self.valid_data.copy()
        data['department'] = 'Invalid Department'

        response = self.client.post(self.signup_url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 0)

        self.assertIn(
            'Please select a valid department.',
            self.get_messages(response)
        )

    def test_signup_with_invalid_semester(self):
        data = self.valid_data.copy()
        data['semester'] = '10'

        response = self.client.post(self.signup_url, data)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 0)

        self.assertIn(
            'Please select a valid semester.',
            self.get_messages(response)
        )


class StudentLoginTests(TestCase):

    def setUp(self):
        self.login_url = reverse('login')

        self.user = User.objects.create_user(
            username='SE-001',
            email='aeman@example.com',
            password='StrongPass123',
            first_name='Aeman'
        )

        self.valid_data = {
            'email': 'aeman@example.com',
            'password': 'StrongPass123'
        }

    def get_messages(self, response):
        return [str(message) for message in
                get_messages(response.wsgi_request)]

    def test_login_with_valid_credentials(self):
        response = self.client.post(
            self.login_url, self.valid_data
        )

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response, reverse('item_list'),
            fetch_redirect_response=False
        )

        self.assertTrue(
            int(self.client.session['_auth_user_id']) == self.user.pk
        )

    def test_login_with_incorrect_password(self):
        data = self.valid_data.copy()
        data['password'] = 'WrongPassword123'

        response = self.client.post(self.login_url, data)

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

        self.assertIn(
            'Invalid email or password.',
            self.get_messages(response)
        )

    def test_login_with_unregistered_email(self):
        data = {
            'email': 'unknown@example.com',
            'password': 'StrongPass123'
        }

        response = self.client.post(self.login_url, data)

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

        self.assertIn(
            'Invalid email or password.',
            self.get_messages(response)
        )

    def test_login_with_empty_fields(self):
        response = self.client.post(
            self.login_url,
            {'email': '', 'password': ''}
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

        self.assertIn(
            'Invalid email or password.',
            self.get_messages(response)
        )

    def test_login_with_email_in_different_case(self):
        data = {
            'email': 'AEMAN@EXAMPLE.COM',
            'password': 'StrongPass123'
        }

        response = self.client.post(self.login_url, data)

        self.assertEqual(response.status_code, 302)
        self.assertIn('_auth_user_id', self.client.session)


class LogoutTests(TestCase):

    def setUp(self):
        self.logout_url = reverse('logout')
        self.user = User.objects.create_user(
            username='SE-001',
            email='aeman@example.com',
            password='StrongPass123'
        )

    def test_logout_authenticated_user(self):
        self.client.force_login(self.user)

        response = self.client.post(self.logout_url)

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response, reverse('landing'),
            fetch_redirect_response=False
        )

        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_using_get_request(self):
        self.client.force_login(self.user)

        response = self.client.get(self.logout_url)

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response, reverse('landing'),
            fetch_redirect_response=False
        )

        # GET must not log the user out.
        self.assertIn('_auth_user_id', self.client.session)
