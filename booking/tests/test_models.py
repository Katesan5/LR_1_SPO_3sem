from datetime import timedelta
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.exceptions import ValidationError
from booking.models import Equipment, Reservation


class ReservationModelTests(TestCase):

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="tester", password="Test-pass-123"
        )
        self.eq = Equipment.objects.create(
            name="Ноутбук", inventory_number="NB-001"
        )
        self.start = timezone.make_aware(timezone.datetime(2026, 12, 20, 10, 0))
        self.end = self.start + timedelta(hours=2)

    def _create_reservation(self, start, end, equipment=None):
        item = Reservation(
            equipment=equipment or self.eq,
            user=self.user,
            start=start,
            end=end,
            purpose="Учебное занятие",
            confirmed=True,
        )

        item.full_clean()
        item.save()
        return item

    def test_valid_reservation_is_saved(self):
        self._create_reservation(self.start, self.end)
        self.assertEqual(Reservation.objects.count(), 1)

    def test_overlapping_reservation_is_rejected(self):
        self._create_reservation(self.start, self.end)

        with self.assertRaises(ValidationError):
            self._create_reservation(
                self.start + timedelta(minutes=30),
                self.end + timedelta(minutes=30),
            )
        self.assertEqual(Reservation.objects.count(), 1)

    def test_touching_intervals_are_allowed(self):
        self._create_reservation(self.start, self.end)
        self._create_reservation(self.end, self.end + timedelta(hours=1))
        self.assertEqual(Reservation.objects.count(), 2)





    def test_cancelled_reservation_frees_slot(self):
        res = self._create_reservation(self.start, self.end)
        res.cancelled = True
        res.confirmed = False
        res.save()

        new_res = self._create_reservation(self.start, self.end)
        self.assertEqual(Reservation.objects.filter(confirmed=True).count(), 1)

    def test_cannot_cancel_other_user_reservation(self):
        other_user = get_user_model().objects.create_user("other", "pass")
        other_eq = Equipment.objects.create(name="Камера", inventory_number="CAM-001")

        other_res = Reservation.objects.create(
            equipment=other_eq, user=other_user,
            start=self.start, end=self.end,
            purpose="Чужая лекция", confirmed=True
        )

        try:
            Reservation.objects.get(pk=other_res.pk, user=self.user)
            self.fail("Должна была возникнуть ошибка DoesNotExist")
        except Reservation.DoesNotExist:
            pass