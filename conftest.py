"""
Fixtures compartilhadas para testes do Bike Shop ERP.
"""

from collections.abc import Generator
from decimal import Decimal

import pytest
from django.conf import settings
from django.test import Client
from playwright.sync_api import Browser, Page, sync_playwright


@pytest.fixture
def chromium_browser() -> Generator[Browser, None, None]:
    """Inicia Chromium isolado para os testes E2E em modo headless."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            yield browser
        finally:
            browser.close()


@pytest.fixture
def manager_session_cookie(live_server, manager_user) -> dict[str, str]:
    """Cookie de sessao do gerente para o navegador dos testes E2E.

    Cria a sessao antes de o Playwright abrir o loop assincrono, porque o Django
    recusa acesso ao banco dentro dele.
    """
    session_client = Client()
    session_client.force_login(manager_user)
    return {
        'name': settings.SESSION_COOKIE_NAME,
        'value': session_client.cookies[settings.SESSION_COOKIE_NAME].value,
        'url': live_server.url,
    }


@pytest.fixture
def browser_page(
    manager_session_cookie: dict[str, str], chromium_browser: Browser
) -> Generator[Page, None, None]:
    """Entrega uma pagina ja logada como gerente e a encerra ao fim do teste E2E."""
    browser_context = chromium_browser.new_context()
    browser_context.add_cookies([manager_session_cookie])
    browser_page = browser_context.new_page()
    try:
        yield browser_page
    finally:
        browser_context.close()


@pytest.fixture
def make_user(db, django_user_model):
    """Cria um usuario com os papeis informados (Caixa, Mecânico, Gerente)."""
    from django.contrib.auth.models import Group

    def _make_user(username: str, *roles: str, **extra):
        user = django_user_model.objects.create_user(
            username=username, password='senha-de-teste-123', **extra
        )
        for role in roles:
            group, _ = Group.objects.get_or_create(name=role)
            user.groups.add(group)
        return user

    return _make_user


@pytest.fixture
def manager_user(make_user):
    """Usuario do grupo Gerente, que abre todos os modulos."""
    from core.access import ROLE_MANAGER

    return make_user('gerente', ROLE_MANAGER)


@pytest.fixture
def client(manager_user) -> Client:
    """Cliente HTTP logado como gerente.

    Toda tela exige login. Os testes de acesso anonimo usam ``anonymous_client``.
    """
    logged_client = Client()
    logged_client.force_login(manager_user)
    return logged_client


@pytest.fixture
def anonymous_client() -> Client:
    """Cliente HTTP sem sessao."""
    return Client()


@pytest.fixture
def warehouse(db):
    """Cria um depósito para testes."""
    from stock.models import Warehouse

    return Warehouse.objects.create(name='Depósito Principal', location='Galpão A')


@pytest.fixture
def warehouse_secondary(db):
    """Cria um segundo depósito para testes de múltiplos depósitos."""
    from stock.models import Warehouse

    return Warehouse.objects.create(name='Depósito Secundário', location='Galpão B')


@pytest.fixture
def category(db):
    """Cria uma categoria para testes."""
    from catalog.models import Category

    return Category.objects.create(name='Peças')


@pytest.fixture
def product(db, category):
    """Cria um produto para testes."""
    from catalog.models import Product

    return Product.objects.create(
        sku='PNEU-001',
        name='Pneu Aro 29',
        category=category,
        cost=Decimal('50.00'),
        price=Decimal('80.00'),
    )


@pytest.fixture
def product_secondary(db, category):
    """Cria um segundo produto para testes."""
    from catalog.models import Product

    return Product.objects.create(
        sku='CAMARA-001',
        name='Câmara de Ar 29',
        category=category,
        cost=Decimal('15.00'),
        price=Decimal('25.00'),
    )


@pytest.fixture
def customer(db):
    """Cria um cliente ativo para testes."""
    from customers.models import Customer

    return Customer.objects.create(
        name='Cliente Padrão Teste',
        email='cliente@exemplo.com',
        phone='11987654321',
        document='12345678901',
        active=True,
    )


@pytest.fixture
def client_db(customer):
    """Alias retrocompativel para testes legados que usavam client_db."""
    return customer
