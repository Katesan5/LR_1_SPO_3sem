from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from booking.models import Equipment, Reservation


class BookingAccessTests(TestCase):

    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user("owner", password="pass-12345")
        self.other = User.objects.create_user("other", password="pass-12345")

        eq = Equipment.objects.create(
            name="Проектор", inventory_number="PR-001"
        )
        start = timezone.make_aware(timezone.datetime(2026, 12, 20, 9, 0))

        self.item = Reservation.objects.create(
            equipment=eq, user=self.owner,
            start=start, end=start + timedelta(hours=1),
            purpose="Лекция", confirmed=True
        )

    def test_other_user_cannot_open_edit_form(self):
        self.client.force_login(self.other)
        url = reverse("reservation_edit", args=[self.item.pk])
        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

    def test_owner_can_open_edit_form(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("reservation_edit", args=[self.item.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Лекция")


class FilteringAndIsolationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user1 = User.objects.create_user("user1", "pass")
        self.user2 = User.objects.create_user("user2", "pass")

        eq1 = Equipment.objects.create(name="Ноутбук", inventory_number="NB-01")
        eq2 = Equipment.objects.create(name="Проектор", inventory_number="PR-01")

        start = timezone.make_aware(timezone.datetime(2026, 12, 25, 10, 0))

        Reservation.objects.create(equipment=eq1, user=self.user1,
                                   start=start, end=start + timedelta(hours=1),
                                   purpose="Тест1", confirmed=True)
        Reservation.objects.create(equipment=eq2, user=self.user1,
                                   start=start + timedelta(hours=2), end=start + timedelta(hours=3),
                                   purpose="Тест2", confirmed=True)

        Reservation.objects.create(equipment=eq1, user=self.user2,
                                   start=start, end=start + timedelta(hours=1),
                                   purpose="Чужой тест", confirmed=True)

    def test_filter_by_equipment_shows_only_matching(self):
        self.client.force_login(self.user1)
        response = self.client.get(reverse("reservation_list"), {"equipment": Equipment.objects.get(name="Ноутбук").pk})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Тест1")
        self.assertNotContains(response, "Тест2")
        self.assertNotContains(response, "Чужой тест")

    def test_isolation_prevents_seeing_others_data(self):
        self.client.force_login(self.user1)
        response = self.client.get(reverse("reservation_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Тест1")
        self.assertContains(response, "Тест2")
        self.assertNotContains(response, "Чужой тест")

    def test_invalid_interval_rejected_with_error_message(self):
        """Некорректный интервал (start >= end) возвращает ошибку формы и не сохраняется"""
        self.client.force_login(self.user1)
        invalid_data = {
            "equipment": Equipment.objects.first().pk,
            "start": "2026-12-25T12:00",
            "end": "2026-12-25T11:00",  # Конец раньше начала
            "purpose": "Ошибка"
        }

        # Создаем экземпляр формы с невалидными данными
        from booking.forms import ReservationForm
        form = ReservationForm(data=invalid_data)

        # Проверяем, что форма НЕ валидна
        self.assertFalse(form.is_valid())

        # Проверяем, что ошибка именно в поле 'end'
        self.assertIn("end", form.errors)

        # Теперь эмулируем POST-запрос через клиент
        response = self.client.post(reverse("reservation_create"), invalid_data)

        # Форма должна перерисоваться с ошибкой (статус 200, а не редирект 302)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Конец должен быть позже начала")

        # Убеждаемся, что запись НЕ создана (должно остаться 2, как в setUp)
        self.assertEqual(Reservation.objects.count(), 2)


    def test_delete_via_get_not_allowed(self):
        self.client.force_login(self.user1)
        res = Reservation.objects.filter(user=self.user1).first()

        response = self.client.get(reverse("reservation_delete", args=[res.pk]))

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Reservation.objects.filter(pk=res.pk).exists())