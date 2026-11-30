
from django.test import TestCase
from django.urls import reverse
from django.contrib.messages import get_messages

from .models import Claim


class ClaimModelTests(TestCase):

    def setUp(self):
        self.claim = Claim.objects.create(
            claimant_name='Bushra Fatima',
            item_name='Lost Laptop',
            claim_message='This laptop belongs to me.'
        )

    def test_claim_creation(self):
        self.assertEqual(Claim.objects.count(), 1)

    def test_claimant_name_saved_correctly(self):
        self.assertEqual(self.claim.claimant_name, 'Bushra Fatima')

    def test_item_name_saved_correctly(self):
        self.assertEqual(self.claim.item_name, 'Lost Laptop')

    def test_claim_message_saved_correctly(self):
        self.assertEqual(
            self.claim.claim_message,
            'This laptop belongs to me.'
        )

    def test_default_status_is_pending(self):
        self.assertEqual(self.claim.status, 'Pending')

    def test_claim_string_representation(self):
        self.assertEqual(str(self.claim), 'Lost Laptop')

    def test_created_at_is_saved(self):
        self.assertIsNotNone(self.claim.created_at)


class ClaimSubmissionTests(TestCase):

    def setUp(self):
        self.url = reverse('submit_claim')

        self.valid_data = {
            'claimant_name': 'Bushra Fatima',
            'item_name': 'Lost Laptop',
            'claim_message': 'This laptop belongs to me.'
        }

    def test_claim_submission_page_loads(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            'claims/submit_claim.html'
        )

    def test_valid_claim_submission(self):
        response = self.client.post(
            self.url,
            self.valid_data
        )

        self.assertEqual(Claim.objects.count(), 1)

        claim = Claim.objects.first()

        self.assertEqual(
            claim.claimant_name,
            'Bushra Fatima'
        )
        self.assertEqual(
            claim.item_name,
            'Lost Laptop'
        )
        self.assertEqual(
            claim.claim_message,
            'This laptop belongs to me.'
        )

        self.assertRedirects(response, self.url)

    def test_success_message_after_submission(self):
        response = self.client.post(
            self.url,
            self.valid_data,
            follow=True
        )

        messages_list = list(get_messages(response.wsgi_request))

        self.assertEqual(len(messages_list), 1)
        self.assertEqual(
            str(messages_list[0]),
            'Your claim has been submitted successfully!'
        )

    def test_new_claim_has_pending_status(self):
        self.client.post(
            self.url,
            self.valid_data
        )

        claim = Claim.objects.first()

        self.assertEqual(claim.status, 'Pending')

    def test_multiple_claims_can_be_submitted(self):
        self.client.post(self.url, self.valid_data)

        second_data = {
            'claimant_name': 'Aeman',
            'item_name': 'Lost Mobile',
            'claim_message': 'This mobile belongs to me.'
        }

        self.client.post(self.url, second_data)

        self.assertEqual(Claim.objects.count(), 2)

    def test_get_request_does_not_create_claim(self):
        self.client.get(self.url)

        self.assertEqual(Claim.objects.count(), 0)


class ClaimStatusTests(TestCase):

    def setUp(self):
        self.claim = Claim.objects.create(
            claimant_name='Bushra Fatima',
            item_name='Lost Laptop',
            claim_message='This laptop belongs to me.'
        )

    def test_claim_can_be_approved(self):
        self.claim.status = 'Approved'
        self.claim.save()

        self.claim.refresh_from_db()

        self.assertEqual(self.claim.status, 'Approved')

    def test_claim_can_be_rejected(self):
        self.claim.status = 'Rejected'
        self.claim.save()

        self.claim.refresh_from_db()

        self.assertEqual(self.claim.status, 'Rejected')

    def test_claim_status_can_be_changed_back_to_pending(self):
        self.claim.status = 'Approved'
        self.claim.save()

        self.claim.status = 'Pending'
        self.claim.save()

        self.claim.refresh_from_db()

        self.assertEqual(self.claim.status, 'Pending')

    def test_claim_status_choices(self):
        expected_choices = [
            ('Pending', 'Pending'),
            ('Approved', 'Approved'),
            ('Rejected', 'Rejected')
        ]

        self.assertEqual(
            Claim.STATUS_CHOICES,
            expected_choices
        )


class ClaimDatabaseTests(TestCase):

    def setUp(self):
        Claim.objects.create(
            claimant_name='Bushra Fatima',
            item_name='Lost Laptop',
            claim_message='This laptop belongs to me.'
        )

        Claim.objects.create(
            claimant_name='Aeman',
            item_name='Lost Mobile',
            claim_message='This mobile belongs to me.'
        )

    def test_all_claims_are_saved(self):
        self.assertEqual(Claim.objects.count(), 2)

    def test_claims_can_be_retrieved(self):
        claim = Claim.objects.get(item_name='Lost Laptop')

        self.assertEqual(
            claim.claimant_name,
            'Bushra Fatima'
        )

    def test_claim_can_be_deleted(self):
        claim = Claim.objects.get(item_name='Lost Laptop')

        claim.delete()

        self.assertEqual(Claim.objects.count(), 1)

    def test_claims_have_different_item_names(self):
        item_names = list(
            Claim.objects.values_list('item_name', flat=True)
        )

        self.assertIn('Lost Laptop', item_names)
        self.assertIn('Lost Mobile', item_names)
