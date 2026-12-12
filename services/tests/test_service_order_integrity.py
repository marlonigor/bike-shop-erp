"""Regressoes de integridade de estoque e valores na Ordem de Servico."""

from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse

from catalog.models import Category, Product
from core.exceptions import BusinessRuleViolationError
from sales.services import SalesService
from services.forms import ServiceOrderItemForm
from services.models import ServiceOrder
from services.services import ServiceOrderService
from stock.services import StockService


@pytest.fixture
def part(db, category):
    return Product.objects.create(
        name='Câmara de Ar 29', sku='CAM-29', category=category, price=Decimal('30.00')
    )


@pytest.fixture
def order_in_progress(customer, warehouse, part):
    StockService.add_stock(part, warehouse, 10)
    order = ServiceOrderService.create_order(customer, warehouse, 'Caloi 29', 'Pneu furado')
    ServiceOrderService.add_item(order, part, 2)
    ServiceOrderService.approve_order(order)
    ServiceOrderService.start_maintenance(order)
    return order


@pytest.mark.django_db
class TestReopenCompletedOrder:
    def test_reopen_and_complete_again_deducts_parts_once(self, order_in_progress, part, warehouse):
        ServiceOrderService.complete_order(order_in_progress)
        assert StockService.get_balance(part, warehouse) == 8

        ServiceOrderService.start_maintenance(order_in_progress)
        assert StockService.get_balance(part, warehouse) == 10

        ServiceOrderService.complete_order(order_in_progress)
        assert StockService.get_balance(part, warehouse) == 8

    def test_cancel_after_reopen_returns_all_parts(self, order_in_progress, part, warehouse):
        ServiceOrderService.complete_order(order_in_progress)
        ServiceOrderService.start_maintenance(order_in_progress)
        ServiceOrderService.cancel_order(order_in_progress)
        assert StockService.get_balance(part, warehouse) == 10


@pytest.mark.django_db
class TestDeliveryRequiresInvoice:
    def test_deliver_without_sale_is_blocked(self, order_in_progress):
        ServiceOrderService.complete_order(order_in_progress)
        with pytest.raises(BusinessRuleViolationError):
            ServiceOrderService.deliver_order(order_in_progress)
        order_in_progress.refresh_from_db()
        assert order_in_progress.status == ServiceOrder.Status.COMPLETED

    def test_deliver_via_status_url_shows_error(self, client, order_in_progress):
        ServiceOrderService.complete_order(order_in_progress)
        url = reverse(
            'services:service_order_change_status', args=[order_in_progress.id, 'DELIVERED']
        )
        response = client.post(url)
        assert response.status_code == 302
        order_in_progress.refresh_from_db()
        assert order_in_progress.status == ServiceOrder.Status.COMPLETED

    def test_invoice_delivers_and_records_sale(self, order_in_progress):
        ServiceOrderService.complete_order(order_in_progress)
        order_in_progress.refresh_from_db()
        sale = SalesService.create_sale_from_service_order(order_in_progress)
        order_in_progress.refresh_from_db()
        assert order_in_progress.status == ServiceOrder.Status.DELIVERED
        assert sale.total_amount == Decimal('60.00')


@pytest.mark.django_db
class TestNonNegativeValues:
    def test_service_rejects_negative_unit_price(self, order_in_progress, part):
        with pytest.raises(ValueError):
            ServiceOrderService.add_item(order_in_progress, part, 1, unit_price=Decimal('-10'))

    def test_item_form_rejects_negative_unit_price(self, part):
        form = ServiceOrderItemForm(
            data={'product': part.id, 'quantity': 1, 'unit_price': '-10.00'}
        )
        assert not form.is_valid()
        assert 'unit_price' in form.errors

    def test_database_rejects_negative_discount(self, order_in_progress):
        order_in_progress.discount = Decimal('-50.00')
        with pytest.raises(IntegrityError), transaction.atomic():
            order_in_progress.save()

    def test_add_item_to_completed_order_returns_400(self, client, order_in_progress, part):
        ServiceOrderService.complete_order(order_in_progress)
        url = reverse('services:service_order_add_item', args=[order_in_progress.id])
        response = client.post(url, {'product': part.id, 'quantity': 1})
        assert response.status_code == 400


@pytest.fixture
def category(db):
    return Category.objects.create(name='Peças')
