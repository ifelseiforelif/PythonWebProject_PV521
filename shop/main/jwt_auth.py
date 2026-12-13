import datetime as dt
from functools import wraps

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import User
from django.http import JsonResponse


ACCESS_TOKEN_MINUTES = 30
REFRESH_TOKEN_DAYS = 7


def create_tokens(user: User) -> dict[str, str]:
    now = dt.datetime.now(dt.UTC)

    access_payload = {
        "sub": str(user.pk),
        "username": user.username,
        "type": "access",
        "iat": now,
        "exp": now + dt.timedelta(minutes=ACCESS_TOKEN_MINUTES),
    }
    refresh_payload = {
        "sub": str(user.pk),
        "type": "refresh",
        "iat": now,
        "exp": now + dt.timedelta(days=REFRESH_TOKEN_DAYS),
    }

    return {
        "access": jwt.encode(access_payload, settings.SECRET_KEY, algorithm="HS256"),
        "refresh": jwt.encode(refresh_payload, settings.SECRET_KEY, algorithm="HS256"),
    }


def decode_token(token, token_type):
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    if payload.get("type") != token_type:
        raise jwt.InvalidTokenError("Неправильний тип токена")
    return payload


def jwt_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        authorization = request.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            return JsonResponse({"detail": "Токен відсутній"}, status=401)

        token = authorization.removeprefix("Bearer ").strip()
        try:
            payload = decode_token(token, "access")
            user = get_user_model().objects.get(pk=payload["sub"], is_active=True)
        except jwt.ExpiredSignatureError:
            return JsonResponse({"detail": "Токен прострочений"}, status=401)
        except jwt.InvalidTokenError:
            return JsonResponse({"detail": "Недійсний токен"}, status=401)
        except (KeyError, get_user_model().DoesNotExist):
            return JsonResponse({"detail": "Користувача не знайдено"}, status=401)

        request.jwt_user = user
        return view(request, *args, **kwargs)

    return wrapper
