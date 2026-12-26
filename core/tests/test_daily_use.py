"""Dashboard por papel, listas paginadas, cadastro e layout no celular."""

import pytest
from django.test import Client
from django.urls import reverse
from playwright.sync_api import Page
from pytest_django.live_server_helper import LiveServer

from catalog.models import Product
from core.access import ROLE_MECHANIC
from core.views import CHART_MONTHS
from customers.models import Customer


@pytest.mark.django_db
def test_mechanic_dashboard_hides_sales_values(make_user) -> None:
    client = Client()
    client.force_login(make_user('mecanico', ROLE_MECHANIC))

    response = client.get(reverse('dashboard'))

    assert 'os_abertas' in response.context
    assert 'vendas_mes' not in response.context
    assert 'Vendas no mês' not in response.content.decode()


@pytest.mark.django_db
def test_chart_fills_months_without_sales(client: Client) -> None:
    response = client.get(reverse('dashboard'))

    assert response.context['chart_data'] == [0.0] * CHART_MONTHS


@pytest.mark.django_db
def test_customer_list_is_paginated_and_keeps_search(client: Client) -> None:
    Customer.objects.bulk_create(Customer(name=f'Ana {i:02d}') for i in range(30))

    response = client.get(reverse('customers:customer_list'), {'q': 'ana', 'page': 2})

    assert len(response.context['customers']) == 5
    assert '?q=ana&amp;page=1' in response.content.decode()


@pytest.mark.django_db
def test_deactivated_product_can_be_restored(client: Client, product: Product) -> None:
    client.post(reverse('catalog:product_delete', args=[product.pk]))
    assert 'Reativar' in client.get(reverse('catalog:product_list')).content.decode()

    client.post(reverse('catalog:product_restore', args=[product.pk]))

    product.refresh_from_db()
    assert product.active


@pytest.mark.django_db(transaction=True)
def test_saving_customer_leaves_the_form(live_server: LiveServer, browser_page: Page) -> None:
    """Antes o Salvar nao dava retorno, e um segundo clique duplicava o cadastro."""
    browser_page.goto(f'{live_server.url}{reverse("customers:customer_create")}')
    browser_page.locator('#id_name').fill('Cliente Novo')
    browser_page.get_by_role('button', name='Salvar').click()

    browser_page.wait_for_url(f'**{reverse("customers:customer_list")}')
    assert 'cadastrado com sucesso' in browser_page.locator('#toast-container').inner_text()


@pytest.mark.django_db(transaction=True)
def test_mobile_content_uses_full_width(live_server: LiveServer, browser_page: Page) -> None:
    """O menu recolhido reservava 80px vazios no celular."""
    browser_page.set_viewport_size({'width': 390, 'height': 844})
    browser_page.goto(f'{live_server.url}{reverse("sales:pdv")}')
    browser_page.wait_for_function("document.body.classList.contains('sidebar-collapsed')")
    browser_page.wait_for_function(
        "document.getElementById('main-content').getBoundingClientRect().left === 0"
    )
