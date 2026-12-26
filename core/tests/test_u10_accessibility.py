"""Regressoes do pacote U10: rotulos, textos em portugues e reflow no celular."""

from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse
from playwright.sync_api import Page
from pytest_django.live_server_helper import LiveServer

from catalog.models import Product
from customers.models import Customer
from services.models import ServiceOrder, ServiceOrderItem
from stock.models import Stock, Warehouse

MOBILE_VIEWPORT = {'width': 390, 'height': 844}


@pytest.fixture
def in_progress_order(customer: Customer, warehouse: Warehouse, product: Product) -> ServiceOrder:
    """Cria uma OS editavel com um item, para renderizar todos os formularios da tela."""
    order = ServiceOrder.objects.create(
        customer=customer,
        warehouse=warehouse,
        bike_description='MTB 29 azul com nome de modelo bem comprido para testar quebra',
        client_reported_defect='Troca de pneu',
        status=ServiceOrder.Status.IN_PROGRESS,
    )
    ServiceOrderItem.objects.create(
        service_order=order, product=product, quantity=1, unit_price=Decimal('80.00')
    )
    Stock.objects.create(product=product, warehouse=warehouse, quantity=3)
    return order


@pytest.mark.django_db
def test_new_customer_page_is_titled_as_new(client: Client) -> None:
    """O UUID default nao pode fazer o cadastro novo parecer edicao."""
    response = client.get(reverse('customers:customer_create'))

    assert 'Novo Cliente' in response.content.decode()
    assert 'Editar Cliente' not in response.content.decode()


@pytest.mark.django_db
def test_edit_customer_page_is_titled_as_edit(client: Client, customer: Customer) -> None:
    response = client.get(reverse('customers:customer_edit', args=[customer.pk]))

    assert 'Editar Cliente' in response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    'url_name',
    ['services:service_order_create', 'catalog:product_create'],
)
def test_select_placeholders_are_in_portuguese(
    client: Client, url_name: str, warehouse: Warehouse, customer: Customer, category
) -> None:
    """Django 6 trocou o rotulo vazio padrao por texto em ingles."""
    html = client.get(reverse(url_name)).content.decode()

    assert 'Select an option' not in html
    assert '---------' not in html


@pytest.mark.django_db
def test_service_order_detail_fields_have_linked_labels(
    client: Client, in_progress_order: ServiceOrder
) -> None:
    """Cada campo do checklist e do item precisa de label ligado pelo id (WCAG 1.3.1)."""
    html = client.get(
        reverse('services:service_order_detail', args=[in_progress_order.id])
    ).content.decode()

    for field_id in (
        'id_frame_condition',
        'id_tires_condition',
        'id_brakes_condition',
        'id_drivetrain_condition',
        'id_suspension_condition',
        'id_observations',
        'id_product',
        'id_quantity',
        'id_unit_price',
    ):
        assert f'for="{field_id}"' in html, field_id


@pytest.mark.django_db
def test_stock_filter_select_has_label(client: Client) -> None:
    html = client.get(reverse('stock:stock_list')).content.decode()

    assert 'for="stock-warehouse-filter"' in html
    assert 'id="stock-warehouse-filter"' in html


@pytest.mark.django_db
def test_dashboard_links_use_design_system_button(client: Client) -> None:
    """Link sem variante caia no azul padrao do navegador, ilegivel no fundo escuro."""
    html = client.get(reverse('dashboard')).content.decode()

    assert 'class="btn btn-sm">' not in html
    assert 'btn btn-sm btn-secondary">Ver todas' in html


@pytest.mark.django_db
def test_list_tables_scroll_inside_their_container(
    client: Client, product: Product, customer: Customer, in_progress_order: ServiceOrder
) -> None:
    for url in (
        reverse('catalog:product_list'),
        reverse('customers:customer_list'),
        reverse('services:service_order_list'),
        reverse('stock:stock_list'),
    ):
        html = client.get(url).content.decode()
        assert 'class="table-scroll"' in html, url


def _page_width(page: Page, url: str) -> int:
    page.set_viewport_size(MOBILE_VIEWPORT)
    page.goto(url)
    page.wait_for_load_state('networkidle')
    return page.evaluate('() => document.documentElement.scrollWidth')


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    'path_builder',
    [
        lambda order: reverse('services:service_order_detail', args=[order.id]),
        lambda order: reverse('services:service_order_receipt', args=[order.id]),
        lambda order: reverse('services:service_order_list'),
        lambda order: reverse('stock:stock_list'),
        lambda order: reverse('catalog:product_list'),
        lambda order: reverse('customers:customer_list'),
        lambda order: reverse('dashboard'),
    ],
    ids=['os-detalhe', 'recibo', 'os-lista', 'estoque', 'produtos', 'clientes', 'dashboard'],
)
def test_pages_fit_a_390px_phone_without_horizontal_scroll(
    path_builder,
    in_progress_order: ServiceOrder,
    live_server: LiveServer,
    browser_page: Page,
) -> None:
    """WCAG 1.4.10: nada pode ficar alem da borda da tela no celular."""
    width = _page_width(browser_page, f'{live_server.url}{path_builder(in_progress_order)}')

    assert width <= MOBILE_VIEWPORT['width']


@pytest.mark.django_db(transaction=True)
def test_light_theme_header_title_is_readable(
    in_progress_order: ServiceOrder, live_server: LiveServer, browser_page: Page
) -> None:
    """No tema claro o header ficava escuro com titulo escuro (contraste perto de 1,1:1)."""
    browser_page.add_init_script("localStorage.setItem('darkMode', 'false')")
    browser_page.goto(f'{live_server.url}{reverse("dashboard")}')
    browser_page.wait_for_function("document.documentElement.classList.contains('light')")

    header_bg = browser_page.evaluate(
        "() => getComputedStyle(document.querySelector('.header')).backgroundColor"
    )
    sidebar_bg = browser_page.evaluate(
        "() => getComputedStyle(document.querySelector('.sidebar')).backgroundColor"
    )

    assert header_bg.startswith('rgba(255, 255, 255')
    assert sidebar_bg.startswith('rgba(255, 255, 255')
