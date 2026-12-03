
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

from claims.models import Claim


class AdminPanelTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_user(
            username='testadmin',
            password='testpass123',
            is_staff=True
        )

        self.student = User.objects.create_user(
            username='teststudent',
            password='testpass123'
        )

    # Login Tests

    def test_admin_login(self):
        result = self.client.login(
            username='testadmin',
            password='testpass123'
        )
        self.assertTrue(result)

    def test_student_login(self):
        result = self.client.login(
            username='teststudent',
            password='testpass123'
        )
        self.assertTrue(result)

    def test_invalid_login(self):
        result = self.client.login(
            username='wronguser',
            password='wrongpassword'
        )
        self.assertFalse(result)

    # Dashboard Tests

    def test_admin_can_open_dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 200)

    def test_student_cannot_open_dashboard(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 302)

    # Student Management Tests

    def test_admin_can_open_manage_students(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('manage_students'))
        self.assertEqual(response.status_code, 200)

    # Claim Management Tests

    def test_admin_can_open_manage_claims(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('manage_claims'))
        self.assertEqual(response.status_code, 200)

    def test_student_cannot_open_manage_claims(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse('manage_claims'))
        self.assertEqual(response.status_code, 302)

    def test_claim_search(self):
        Claim.objects.create(
            claimant_name='Test Student',
            item_name='Test Wallet',
            claim_message='Testing claim'
        )

        self.client.force_login(self.admin)

        response = self.client.get(
            reverse('manage_claims'),
            {'search': 'Test Wallet'}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Wallet')

    def test_claim_default_status(self):
        claim = Claim.objects.create(
            claimant_name='Test Student',
            item_name='Test Book',
            claim_message='Testing'
        )

        self.assertEqual(claim.status, 'Pending')

    def test_claim_can_be_approved(self):
        claim = Claim.objects.create(
            claimant_name='Test Student',
            item_name='Test Book',
            claim_message='Testing'
        )

        claim.status = 'Approved'
        claim.save()

        claim.refresh_from_db()
        self.assertEqual(claim.status, 'Approved')

    def test_claim_can_be_rejected(self):
        claim = Claim.objects.create(
            claimant_name='Test Student',
            item_name='Test Bag',
            claim_message='Testing'
        )

        claim.status = 'Rejected'
        claim.save()

        claim.refresh_from_db()
        self.assertEqual(claim.status, 'Rejected')
