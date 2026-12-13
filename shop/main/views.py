import json
from typing import Callable, cast

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.templatetags.static import static
from django.utils import timezone
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

import jwt

from .cards import cards

from .forms import QuestionnaireForm
from .models import Card, Tag, QuestionnaireResponse
from .jwt_auth import create_tokens, decode_token, jwt_required


class JWTAuthenticatedRequest(HttpRequest):
    jwt_user: User


# Create your views here.


#http://127.0.0.1:8000
def home(request: HttpRequest) -> HttpResponse:
    local_media = FileSystemStorage(
        location=settings.MEDIA_ROOT,
        base_url=settings.MEDIA_URL,
    )
    home_cards = [
        {
            **card,
            'image_url': static(f"main/images/{card['image']}"),
        }
        for card in cards
    ]
    for card in Card.objects.all().order_by('-created_at', '-pk'):
        image_name = card.image.name
        image_url = (
            local_media.url(image_name)
            if local_media.exists(image_name)
            else card.image.url
        )
        home_cards.append({
            'title': card.title,
            'description': card.description,
            'image_url': image_url,
            'database': True,
        })

    login_cookie = request.COOKIES.get('login')
    response = render(
        request,
        'main/index.html',
        {'cards': home_cards, 'user': login_cookie},
    )
    if login_cookie is None:
        response.set_cookie('login','admin', httponly=True, max_age=30)
    else:
        print(login_cookie)
    return response


# параметри url/id   url/title   rozetka.ua/tv
# query params       rozetka.ua?title=tv&start_price=3400&end_price=100000
#

def get_card(request: HttpRequest, id: int) -> HttpResponse:
    title = request.GET.get('title')
    if id>0 and id<=len(cards):
        return render(request, 'main/card.html', {
            'card':cards[id-1],
            'title': title or f'Card {id}',
        })
    else:
        return HttpResponse("Not Found")

def get_card_by_title(request: HttpRequest) -> HttpResponse:
    title = None
    if request.method=='GET' and  request.GET.get('title'):
        title = request.GET.get('title')

    elif request.method=='POST':
        title = request.POST.get('title')
    if title is not None:
        return JsonResponse({'title': title})
    else:
        return HttpResponse("Not Found")

def about(request: HttpRequest) -> HttpResponse:
    #return HttpResponse("Hello World")
    text = 'Це сторінка про Нас. Це точно ця сторінка'
    frameworks = []
    return render(request, 'main/about.html',
                  {'text': text, 'frameworks': frameworks, 'cards':cards,
                   'data':[1,2,105,102,7,10,100]}  )


@login_required(login_url='login')
@user_passes_test(lambda user: user.is_staff, login_url='login')
def jwt_presentation(request: HttpRequest) -> HttpResponse:
    return render(request, 'main/jwt_presentation.html')


def questions(request: HttpRequest) -> HttpResponse:
    form = QuestionnaireForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        # Зберігаємо відповіді лише після успішної перевірки всіх полів.
        QuestionnaireResponse.objects.create(**form.cleaned_data)
        messages.success(request, 'Дякуємо! Ваші відповіді збережено.')
        form = QuestionnaireForm()
    return render(request, 'main/questions.html', {'form': form})


@login_required(login_url='login')
@user_passes_test(lambda user: user.is_staff, login_url='login')
@require_POST
def create_card(request: HttpRequest) -> JsonResponse:
    title = request.POST.get('title')
    description = request.POST.get('description')
    image = request.FILES.get('image')
    if not title or not description or image is None:
        return JsonResponse(
            {'message': 'Title, description, and image are required.'},
            status=400,
        )

    card = Card(
        title=title,
        description=description,
        image=image,
        created_at=timezone.now(),
    )
    card.save()
    return JsonResponse({'message': 'ok', 'image_url': card.image.url})
#TODO: Створити модель User (повинна містити поле avatar)
#Додати можливість при реєстрації користувача завантажити
#його аватар
#Роботу з моделлю винести в окремий сервіс


@login_required(login_url='login')
@user_passes_test(lambda user: user.is_staff, login_url='login')
def test_create(_request: HttpRequest) -> HttpResponse:
    card = Card(
        title='test card',
        description='test description',
        image='test_image.png',
        created_at=timezone.now(),
    )
    card.save()
    tag = Tag.objects.create(
        name='test_tag',
    )
    cast(Callable[[Tag], None], card.tags.add)(tag)

    return HttpResponse("ok")


def register(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        password_confirm = request.POST.get('password_confirm', '')

        if not username or not password:
            messages.error(request, 'Заповніть логін та пароль.')
        elif password != password_confirm:
            messages.error(request, 'Паролі не співпадають.')
        elif len(password) < 8:
            messages.error(request, 'Пароль має містити щонайменше 8 символів.')
        elif User.objects.filter(username=username).exists():
            messages.error(request, 'Користувач із таким логіном вже існує.')
        else:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
            )
            login(request, user)
            messages.success(request, 'Реєстрація успішна.')
            return redirect('home')

    return render(request, 'main/register.html')


def login_view(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'Вітаємо, {user.username}!')
            return redirect(request.GET.get('next') or 'home')
        messages.error(request, 'Неправильний логін або пароль.')

    return render(request, 'main/login.html')


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    logout(request)
    return redirect('home')


def _json_body(request):
    try:
        return json.loads(request.body or b'{}')
    except json.JSONDecodeError:
        return None


@csrf_exempt
@require_POST
def api_register(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    if not isinstance(data, dict):
        return JsonResponse({"detail": "Очікується JSON"}, status=400)

    username = str(data.get('username', '')).strip()
    email = str(data.get('email', '')).strip()
    password = str(data.get('password', ''))

    if not username or not password:
        return JsonResponse({"detail": "Логін і пароль обов'язкові"}, status=400)
    if len(password) < 8:
        return JsonResponse({"detail": "Пароль має містити щонайменше 8 символів"}, status=400)
    if User.objects.filter(username=username).exists():
        return JsonResponse({"detail": "Користувач уже існує"}, status=409)

    user = User.objects.create_user(username=username, email=email, password=password)
    return JsonResponse({"detail": "Користувача створено", "id": user.id}, status=201)


@csrf_exempt
@require_POST
def api_login(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    if not isinstance(data, dict):
        return JsonResponse({"detail": "Очікується JSON"}, status=400)

    user = authenticate(
        request,
        username=str(data.get('username', '')).strip(),
        password=str(data.get('password', '')),
    )
    if user is None:
        return JsonResponse({"detail": "Неправильний логін або пароль"}, status=401)

    return JsonResponse(create_tokens(user))


@csrf_exempt
@require_POST
def api_refresh(request: HttpRequest) -> JsonResponse:
    data = _json_body(request)
    if not isinstance(data, dict):
        return JsonResponse({"detail": "Очікується JSON"}, status=400)

    try:
        payload = decode_token(str(data.get('refresh', '')), 'refresh')
        user = User.objects.get(pk=payload['sub'], is_active=True)
    except jwt.ExpiredSignatureError:
        return JsonResponse({"detail": "Refresh-токен прострочений"}, status=401)
    except jwt.InvalidTokenError:
        return JsonResponse({"detail": "Недійсний refresh-токен"}, status=401)
    except (KeyError, User.DoesNotExist):
        return JsonResponse({"detail": "Користувача не знайдено"}, status=401)

    return JsonResponse(create_tokens(user))


@jwt_required
def api_me(request: JWTAuthenticatedRequest) -> JsonResponse:
    user = request.jwt_user
    return JsonResponse({
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "is_staff": user.is_staff,
    })


@jwt_required
def api_admin_status(request: JWTAuthenticatedRequest) -> JsonResponse:
    if not request.jwt_user.is_staff:
        return JsonResponse({"detail": "Потрібні права адміністратора"}, status=403)
    return JsonResponse({
        "detail": "Доступ дозволено",
        "presentation_url": "/jwt-presentation/",
    })