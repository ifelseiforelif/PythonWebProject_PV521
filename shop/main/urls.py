from django.urls import path, include
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('about', views.about, name='about'),
    path('jwt-presentation/', views.jwt_presentation, name='jwt_presentation'),
    path('questions/', views.questions, name='questions'),
    path('card/<int:id>', views.get_card, name='card'),
    path('search', views.get_card_by_title, name='search'),
    path('create', views.create_card, name='create'),
    path('test_create', views.test_create, name='test_create'),
    path('accounts', include('django.contrib.auth.urls')),
    # path('register/', views.register, name='register'),
    # path('login/', views.login_view, name='login'),
    # path('logout/', views.logout_view, name='logout'),
    # path('api/auth/register/', views.api_register, name='api_register'),
    # path('api/auth/login/', views.api_login, name='api_login'),
    # path('api/auth/refresh/', views.api_refresh, name='api_refresh'),
    # path('api/auth/me/', views.api_me, name='api_me'),
    # path('api/admin/status/', views.api_admin_status, name='api_admin_status'),
]