"""Validacoes do carrinho e da finalizacao no PDV."""

from decimal import Decimal

import pytest
from django.urls import reverse

from customers.models import Customer
from sales.models import Sale
from stock.services import StockService


@pytest.fixture
def buyer(db):
    return Customer.objects.create(name='Cliente Balcão')


@pytest.mark.django_db
class TestCartAddValidation:
    @pytest.mark.parametrize('quantity', ['-3', '0', 'abc'])
    def test_rejects_invalid_quantity(self, client, product, quantity):
        response = client.post(
            reverse('sales:cart_add'), {'product_id': str(product.id), 'quantity': quantity}
        )
        assert response.status_code == 400
        assert client.session.get('cart', []) == []

    def test_rejects_inactive_product(self, client, product):
        product.active = False
        product.save()
        response = client.post(
            reverse('sales:cart_add'), {'product_id': str(product.id), 'quantity': 1}
        )
        assert response.status_code == 404


@pytest.mark.django_db
class TestSaleCompleteUsesCurrentCatalog:
    def _add_and_finish(self, client, product, buyer, warehouse):
        client.post(reverse('sales:cart_add'), {'product_id': str(product.id), 'quantity': 2})
        return client.post(
            reverse('sales:sale_complete'),
            {'customer_id': str(buyer.id), 'warehouse_id': str(warehouse.id)},
        )

    def test_uses_current_price(self, client, product, buyer, warehouse):
        StockService.add_stock(product, warehouse, 5)
        client.post(reverse('sales:cart_add'), {'product_id': str(product.id), 'quantity': 2})
        product.price = Decimal('99.00')
        product.save()
        response = client.post(
            reverse('sales:sale_complete'),
            {'customer_id': str(buyer.id), 'warehouse_id': str(warehouse.id)},
        )
        assert response.status_code == 200
        assert Sale.objects.get().total_amount == Decimal('198.00')

    def test_product_deactivated_after_adding_returns_400(self, client, product, buyer, warehouse):
        StockService.add_stock(product, warehouse, 5)
        client.post(reverse('sales:cart_add'), {'product_id': str(product.id), 'quantity': 1})
        product.active = False
        product.save()
        response = client.post(
            reverse('sales:sale_complete'),
            {'customer_id': str(buyer.id), 'warehouse_id': str(warehouse.id)},
        )
        assert response.status_code == 400
        assert 'não está mais disponível' in response.content.decode()
        assert Sale.objects.count() == 0

    def test_insufficient_stock_returns_plain_text(self, client, product, buyer, warehouse):
        response = self._add_and_finish(client, product, buyer, warehouse)
        assert response.status_code == 400
        assert response['Content-Type'].startswith('text/plain')
        assert 'Estoque insuficiente' in response.content.decode()
