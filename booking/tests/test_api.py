from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from booking.models import Equipment, Reservation
from django.utils import timezone

class ReservationAPITests(TestCase):

    def test_authenticated_user_gets_json_array(self):
        user = get_user_model().objects.create_user(
            "api-user", password="pass-12345"
        )
        self.client.force_login(user)
        response = self.client.get(reverse("reservation_api"))

        self.assertEqual(response.status_code, 200)

        self.assertIsInstance(response.json(), list)
        self.assertEqual(response.json(), [])

    def test_unauthenticated_request_returns_403(self):
        response = self.client.get(reverse("reservation_api"))
        self.assertEqual(response.status_code, 403)

    def test_api_returns_only_own_data(self):
        User = get_user_model()
        owner = User.objects.create_user("api-owner", "pass")
        other = User.objects.create_user("api-other", "pass")

        eq = Equipment.objects.create(name="API-Test", inventory_number="API-01")
        start = timezone.make_aware(timezone.datetime(2026, 12, 26, 9, 0))

        Reservation.objects.create(equipment=eq, user=owner,
                                   start=start, end=start + timedelta(hours=1),
                                   purpose="Моя API-бронь", confirmed=True)

        Reservation.objects.create(equipment=eq, user=other,
                                   start=start + timedelta(hours=2), end=start + timedelta(hours=3),
                                   purpose="Чужая API-бронь", confirmed=True)

        self.client.force_login(owner)
        response = self.client.get(reverse("reservation_api"))

        data = response.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["purpose"], "Моя API-бронь")

