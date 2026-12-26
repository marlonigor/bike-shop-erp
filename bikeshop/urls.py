"""
URL configuration for bikeshop project.
"""

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from core.forms import LoginForm
from core.views import dashboard

urlpatterns = [
    path('admin/', admin.site.urls),
    path(
        'entrar/',
        auth_views.LoginView.as_view(
            authentication_form=LoginForm,
            redirect_authenticated_user=True,
        ),
        name='login',
    ),
    path('sair/', auth_views.LogoutView.as_view(), name='logout'),
    path('', dashboard, name='dashboard'),
    path('produtos/', include('catalog.urls')),
    path('pdv/', include('sales.urls')),
    path('oficina/', include('services.urls')),
    path('estoque/', include('stock.urls')),
    path('clientes/', include('customers.urls')),
]
