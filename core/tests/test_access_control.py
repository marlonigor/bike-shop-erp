"""Login obrigatorio e acesso por papel (Caixa, Mecanico, Gerente)."""

import pytest
from django.contrib.auth.models import Group
from django.test import Client
from django.urls import reverse

from core.access import ROLE_CASHIER, ROLE_MANAGER, ROLE_MECHANIC, ROLES

MODULE_URLS = {
    'sales': 'sales:pdv',
    'services': 'services:service_order_list',
    'customers': 'customers:customer_list',
    'catalog': 'catalog:product_list',
    'stock': 'stock:stock_list',
}


def _logged_client(user) -> Client:
    logged_client = Client()
    logged_client.force_login(user)
    return logged_client


@pytest.mark.django_db
class TestLoginRequired:
    @pytest.mark.parametrize('url_name', ['dashboard', *MODULE_URLS.values()])
    def test_anonymous_user_is_sent_to_login(self, anonymous_client, url_name):
        url = reverse(url_name)

        response = anonymous_client.get(url)

        assert response.status_code == 302
        assert response['Location'] == f'{reverse("login")}?next={url}'

    def test_anonymous_post_does_not_reach_the_view(self, anonymous_client):
        response = anonymous_client.post(reverse('sales:cart_clear'))

        assert response.status_code == 302
        assert response['Location'].startswith(reverse('login'))

    def test_htmx_request_without_session_reloads_into_login(self, anonymous_client):
        url = reverse('sales:product_search')

        response = anonymous_client.get(url, HTTP_HX_REQUEST='true')

        assert response.status_code == 204
        assert response['HX-Redirect'] == f'{reverse("login")}?next={url}'

    def test_login_page_is_public(self, anonymous_client):
        response = anonymous_client.get(reverse('login'))

        assert response.status_code == 200
        assert 'Entrar' in response.content.decode()

    def test_valid_credentials_open_the_dashboard(self, anonymous_client, make_user):
        make_user('caixa1', ROLE_CASHIER)

        response = anonymous_client.post(
            reverse('login'), {'username': 'caixa1', 'password': 'senha-de-teste-123'}
        )

        assert response.status_code == 302
        assert response['Location'] == reverse('dashboard')

    def test_login_keeps_the_requested_page(self, anonymous_client, make_user):
        make_user('caixa1', ROLE_CASHIER)

        response = anonymous_client.post(
            reverse('login'),
            {
                'username': 'caixa1',
                'password': 'senha-de-teste-123',
                'next': reverse('sales:pdv'),
            },
        )

        assert response['Location'] == reverse('sales:pdv')

    def test_wrong_password_shows_error_and_keeps_user_out(self, anonymous_client, make_user):
        make_user('caixa1', ROLE_CASHIER)

        response = anonymous_client.post(
            reverse('login'), {'username': 'caixa1', 'password': 'errada'}
        )

        assert response.status_code == 200
        assert 'role="alert"' in response.content.decode()
        assert anonymous_client.get(reverse('dashboard')).status_code == 302

    def test_logout_ends_the_session(self, client):
        response = client.post(reverse('logout'))

        assert response.status_code == 302
        assert response['Location'] == reverse('login')
        assert client.get(reverse('dashboard')).status_code == 302

    def test_admin_keeps_its_own_login(self, anonymous_client):
        response = anonymous_client.get(reverse('admin:index'))

        assert response.status_code == 302
        assert response['Location'].startswith(reverse('admin:login'))


@pytest.mark.django_db
class TestRoleAccess:
    def test_role_groups_exist_after_migrations(self):
        assert set(Group.objects.filter(name__in=ROLES).values_list('name', flat=True)) == set(
            ROLES
        )

    @pytest.mark.parametrize(
        ('role', 'allowed'),
        [
            (ROLE_CASHIER, {'sales', 'services', 'customers'}),
            (ROLE_MECHANIC, {'services', 'customers'}),
            (ROLE_MANAGER, set(MODULE_URLS)),
        ],
    )
    def test_each_role_opens_only_its_modules(self, make_user, role, allowed):
        logged_client = _logged_client(make_user('usuario', role))

        for module, url_name in MODULE_URLS.items():
            response = logged_client.get(reverse(url_name))
            expected = 200 if module in allowed else 403
            assert response.status_code == expected, (role, module)

    def test_user_without_role_sees_only_the_dashboard(self, make_user):
        logged_client = _logged_client(make_user('novato'))

        assert logged_client.get(reverse('dashboard')).status_code == 200
        for url_name in MODULE_URLS.values():
            assert logged_client.get(reverse(url_name)).status_code == 403

    def test_superuser_opens_every_module(self, make_user):
        logged_client = _logged_client(make_user('admin', is_superuser=True, is_staff=True))

        for url_name in MODULE_URLS.values():
            assert logged_client.get(reverse(url_name)).status_code == 200

    def test_blocked_post_does_not_change_stock(self, make_user, product, warehouse):
        from stock.models import Stock

        logged_client = _logged_client(make_user('mecanico', ROLE_MECHANIC))

        response = logged_client.post(
            reverse('stock:stock_adjust'),
            {
                'product': product.id,
                'warehouse': warehouse.id,
                'new_quantity': 50,
                'reason': 'Contagem',
            },
        )

        assert response.status_code == 403
        assert not Stock.objects.filter(product=product, quantity=50).exists()

    def test_forbidden_page_explains_the_block(self, make_user):
        logged_client = _logged_client(make_user('caixa1', ROLE_CASHIER))

        response = logged_client.get(reverse('stock:stock_list'))

        assert 'Acesso restrito' in response.content.decode()

    def test_menu_shows_only_allowed_modules(self, make_user):
        logged_client = _logged_client(make_user('caixa1', ROLE_CASHIER))

        html = logged_client.get(reverse('dashboard')).content.decode()

        assert reverse('sales:pdv') in html
        assert reverse('services:service_order_list') in html
        assert reverse('stock:stock_list') not in html
        assert reverse('catalog:product_list') not in html
        assert 'Caixa' in html

    def test_menu_shows_logout_button(self, client):
        html = client.get(reverse('dashboard')).content.decode()

        assert f'action="{reverse("logout")}"' in html
        assert 'Gerente' in html
