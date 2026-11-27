from django.test import TestCase

from .models import QuestionnaireResponse


# Перевіряємо збереження валідних відповідей і показ помилок для некоректних.
class QuestionnaireViewTests(TestCase):
    def test_valid_submission_is_saved(self):
        response = self.client.post(
            "/questions/",
            {
                "full_name": "Олена Приклад",
                "email": "olena@example.com",
                "age": 25,
                "topic": "delivery",
                "visit_date": "2026-12-01",
                "rating": 8,
                "comment": "Підкажіть час доставки",
                "accepted_terms": "on",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Дякуємо! Ваші відповіді збережено.")
        self.assertEqual(QuestionnaireResponse.objects.count(), 1)
        self.assertEqual(
            QuestionnaireResponse.objects.get().full_name,
            "Олена Приклад",
        )

    def test_invalid_submission_displays_errors_without_saving(self):
        response = self.client.post(
            "/questions/",
            {
                "full_name": "",
                "email": "непошта",
                "age": 0,
                "topic": "invalid",
                "visit_date": "не дата",
                "rating": 11,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required.")
        self.assertContains(response, "Enter a valid email address.")
        self.assertEqual(QuestionnaireResponse.objects.count(), 0)


class JwtPresentationViewTests(TestCase):
    def test_anonymous_user_cannot_open_presentation(self):
        response = self.client.get("/jwt-presentation/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_admin_can_open_presentation(self):
        from django.contrib.auth.models import User
        admin = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(admin)
        response = self.client.get("/jwt-presentation/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "JWT-аутентифікація")


class JwtApiTests(TestCase):
    def test_register_login_and_protected_me(self):
        register_response = self.client.post(
            "/api/auth/register/",
            data={
                "username": "jwt-user",
                "email": "jwt@example.com",
                "password": "strong-password",
            },
            content_type="application/json",
        )
        self.assertEqual(register_response.status_code, 201)

        login_response = self.client.post(
            "/api/auth/login/",
            data={
                "username": "jwt-user",
                "password": "strong-password",
            },
            content_type="application/json",
        )
        self.assertEqual(login_response.status_code, 200)
        access_token = login_response.json()["access"]

        me_response = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
        )
        self.assertEqual(me_response.status_code, 200)
        self.assertEqual(me_response.json()["username"], "jwt-user")

    def test_admin_api_requires_staff_role(self):
        from django.contrib.auth.models import User
        user = User.objects.create_user(
            username="ordinary-user",
            password="strong-password",
        )
        login_response = self.client.post(
            "/api/auth/login/",
            data={
                "username": "ordinary-user",
                "password": "strong-password",
            },
            content_type="application/json",
        )
        access_token = login_response.json()["access"]

        response = self.client.get(
            "/api/admin/status/",
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
        )
        self.assertEqual(response.status_code, 403)
