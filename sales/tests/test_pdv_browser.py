"""Venda completa no navegador: o PDV depende de eventos entre HTMX e Alpine."""

import pytest
from django.urls import reverse
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from catalog.models import Product
from customers.models import WALK_IN_NAME, Customer
from sales.models import Sale
from stock.models import Warehouse
from stock.services import StockService


@pytest.fixture
def stocked_product(transactional_db: None, warehouse: Warehouse, product: Product) -> None:
    StockService.add_stock(product, warehouse, 10)


@pytest.fixture
def pdv_page(
    stocked_product: None,
    customer: Customer,
    live_server: LiveServer,
    browser_page: Page,
) -> Page:
    """PDV aberto com um deposito e 10 unidades do produto."""
    browser_page.goto(f'{live_server.url}{reverse("sales:pdv")}')
    return browser_page


def _scan(page: Page, code: str) -> None:
    page.locator('#search-input').fill(code)
    page.keyboard.press('Enter')


@pytest.mark.django_db(transaction=True)
def test_barcode_sale_to_walk_in_customer_without_reload(pdv_page: Page) -> None:
    """Le o codigo, finaliza e vende para Consumidor final sem recarregar a pagina."""
    expect(pdv_page.locator('#search-input')).to_be_focused()
    _scan(pdv_page, 'pneu-001')
    expect(pdv_page.locator('#cart-total')).to_have_text('R$ 80,00')
    expect(pdv_page.locator('#search-input')).to_have_value('')

    pdv_page.get_by_role('button', name='Finalizar Venda').click()
    pdv_page.get_by_role('button', name='Confirmar venda').click()

    expect(pdv_page.get_by_role('heading', name='Venda registrada')).to_be_visible()
    expect(pdv_page.locator('.success-details')).to_contain_text(WALK_IN_NAME)


@pytest.mark.django_db(transaction=True)
def test_quick_customer_is_selected_and_modal_closes(pdv_page: Page) -> None:
    pdv_page.get_by_role('button', name='Cadastrar novo cliente').click()
    pdv_page.locator('#id_name').fill('Zé <b>Balcão</b>')
    pdv_page.get_by_role('button', name='Salvar e selecionar').click()

    expect(pdv_page.locator('#new-customer-title')).to_be_hidden()
    expect(pdv_page.get_by_role('combobox', name='Cliente')).to_have_value('Zé <b>Balcão</b>')


@pytest.mark.django_db(transaction=True)
def test_customer_combobox_ignores_accents(pdv_page: Page) -> None:
    field = pdv_page.get_by_role('combobox', name='Cliente')
    field.click()
    field.fill('padrao')
    pdv_page.keyboard.press('Enter')

    expect(field).to_have_value('Cliente Padrão Teste · 11987654321')


@pytest.mark.django_db(transaction=True)
def test_scan_error_shows_a_toast(pdv_page: Page) -> None:
    _scan(pdv_page, 'NAO-EXISTE')

    expect(pdv_page.locator('#toast-container')).to_contain_text('Nenhum produto encontrado')


@pytest.mark.django_db
@pytest.mark.usefixtures('stocked_product')
class TestScanAndStock:
    def test_ambiguous_term_asks_to_choose(self, client, product, product_secondary):
        response = client.post(reverse('sales:cart_scan'), {'q': '29'})

        assert response.status_code == 409
        assert client.session.get('cart', []) == []

    def test_exact_sku_wins_over_partial_matches(self, client, product, category):
        Product.objects.create(sku='PNEU-0010', name='Outro', category=category, price=1)

        response = client.post(reverse('sales:cart_scan'), {'q': 'PNEU-001'})

        assert response.status_code == 200
        assert client.session['cart'][0]['product_id'] == str(product.id)

    def test_add_above_balance_is_refused(self, client, product, warehouse):
        response = client.post(
            reverse('sales:cart_add'),
            {'product_id': product.id, 'quantity': 11, 'warehouse_id': warehouse.id},
        )

        assert response.status_code == 400
        assert 'disponível 10' in response.content.decode()

    def test_update_above_balance_keeps_saved_quantity(self, client, product, warehouse):
        client.post(reverse('sales:cart_add'), {'product_id': product.id, 'quantity': 2})

        response = client.post(
            reverse('sales:cart_update'),
            {'product_id': product.id, 'quantity': 99, 'warehouse_id': warehouse.id},
        )

        assert response.status_code == 200
        assert 'showToast' in response.headers['HX-Trigger']
        assert client.session['cart'][0]['quantity'] == 2

    def test_walk_in_sales_share_one_customer(self, client, product, warehouse):
        for _ in range(2):
            client.post(reverse('sales:cart_add'), {'product_id': product.id, 'quantity': 1})
            client.post(
                reverse('sales:sale_complete'),
                {'client_id': 'balcao', 'warehouse_id': warehouse.id},
            )

        assert Sale.objects.count() == 2
        assert Customer.objects.filter(name=WALK_IN_NAME).count() == 1
