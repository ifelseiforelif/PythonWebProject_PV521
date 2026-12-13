import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Card, QuestionnaireResponse


class AuthPageRoutingTests(TestCase):
    def test_homepage_renders_auth_links(self):
        response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("register"))
        self.assertContains(response, reverse("login"))

    def test_registration_and_login_pages_are_available(self):
        self.assertEqual(self.client.get(reverse("register")).status_code, 200)
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)


class CardPageTests(TestCase):
    def test_card_without_title_uses_number_as_fallback(self):
        response = self.client.get(reverse("card", args=[1]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Card 1")


class HomeCardDisplayTests(TestCase):
    def test_home_shows_static_cards_and_local_and_cloud_uploads(self):
        with TemporaryDirectory() as media_root:
            local_image = Path(media_root) / "cards" / "local.png"
            local_image.parent.mkdir()
            local_image.write_bytes(b"local-image")

            with override_settings(MEDIA_ROOT=media_root):
                Card.objects.create(
                    title="Local card",
                    description="Stored on disk",
                    image="cards/local.png",
                    created_at=timezone.now(),
                )
                Card.objects.create(
                    title="Cloud card",
                    description="Stored in Azure",
                    image="cards/cloud.png",
                    created_at=timezone.now(),
                )

                with patch(
                    "django.core.files.storage.default_storage.url",
                    return_value="https://storage.example/cards/cloud.png",
                ) as cloud_url:
                    response = self.client.get(reverse("home"))

            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Local card")
            self.assertContains(response, "Cloud card")
            self.assertContains(response, "/media/cards/local.png")
            self.assertContains(
                response,
                "https://storage.example/cards/cloud.png",
            )
            cloud_url.assert_called_once_with("cards/cloud.png")
            self.assertContains(response, "/static/main/images/react.png")


class CardUploadTests(TestCase):
    def test_staff_upload_saves_image_to_configured_storage(self):
        admin = User.objects.create_superuser(
            username="card-admin",
            email="card-admin@example.com",
            password="test-password",
        )
        self.client.force_login(admin)

        with TemporaryDirectory() as media_root:
            with override_settings(
                MEDIA_ROOT=media_root,
                STORAGES={
                    "default": {
                        "BACKEND": "django.core.files.storage.FileSystemStorage",
                    },
                    "staticfiles": {
                        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
                    },
                },
            ):
                response = self.client.post(
                    reverse("create"),
                    {
                        "title": "Uploaded card",
                        "description": "Image uploaded by an admin",
                        "image": SimpleUploadedFile(
                            "card.png",
                            b"test-image-content",
                            content_type="image/png",
                        ),
                    },
                )

                self.assertEqual(response.status_code, 200)
                self.assertIn("image_url", response.json())
                card = Card.objects.get(title="Uploaded card")
                self.assertTrue(os.path.isfile(card.image.path))

    def test_upload_requires_an_image(self):
        admin = User.objects.create_superuser(
            username="card-admin",
            email="card-admin@example.com",
            password="test-password",
        )
        self.client.force_login(admin)

        response = self.client.post(
            reverse("create"),
            {"title": "Uploaded card", "description": "Missing image"},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Card.objects.count(), 0)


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
