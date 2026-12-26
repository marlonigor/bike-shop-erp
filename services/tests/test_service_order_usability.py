"""Numero da OS, edicao, prazo e checklist."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import Page, expect
from pytest_django.live_server_helper import LiveServer

from services.models import ServiceOrder, ServiceOrderItem


@pytest.fixture
def make_order(customer, warehouse):
    def _make_order(**fields) -> ServiceOrder:
        defaults = {
            'customer': customer,
            'warehouse': warehouse,
            'bike_description': 'Caloi Elite 29',
            'client_reported_defect': 'Marcha pulando',
        }
        return ServiceOrder.objects.create(**defaults | fields)

    return _make_order


def _edit_payload(order: ServiceOrder, **changes) -> dict:
    return {
        'customer': order.customer_id,
        'warehouse': order.warehouse_id,
        'bike_description': order.bike_description,
        'client_reported_defect': order.client_reported_defect,
        'discount': '0',
        **changes,
    }


@pytest.mark.django_db
def test_orders_get_sequential_numbers(make_order) -> None:
    first, second = make_order(), make_order()

    assert second.number == first.number + 1
    assert first.code == f'OS {first.number:04d}'


@pytest.mark.django_db
@pytest.mark.parametrize('template', ['{}', 'OS {}', 'os-{:04d}'])
def test_list_finds_order_by_number(client: Client, make_order, template: str) -> None:
    wanted = make_order()
    make_order()

    response = client.get(
        reverse('services:service_order_list'), {'q': template.format(wanted.number)}
    )

    assert wanted in response.context['orders']


@pytest.mark.django_db
def test_huge_number_in_search_does_not_break(client: Client) -> None:
    response = client.get(reverse('services:service_order_list'), {'q': '9' * 30})

    assert response.status_code == 200


@pytest.mark.django_db
def test_late_filter_ignores_finished_orders(client: Client, make_order) -> None:
    yesterday = timezone.now() - timedelta(days=1)
    late = make_order(estimated_delivery=yesterday)
    make_order(estimated_delivery=yesterday, status='COMPLETED')
    make_order(estimated_delivery=timezone.now() + timedelta(days=1))

    response = client.get(reverse('services:service_order_list'), {'status': 'LATE'})

    assert list(response.context['orders']) == [late]


@pytest.mark.django_db
def test_edit_saves_diagnosis_and_recalculates_discount(
    client: Client, make_order, product
) -> None:
    order = make_order(status='IN_PROGRESS')
    ServiceOrderItem.objects.create(
        service_order=order, product=product, quantity=1, unit_price=Decimal('80.00')
    )

    client.post(
        reverse('services:service_order_edit', args=[order.pk]),
        _edit_payload(order, technical_diagnosis='Corrente gasta', discount='30'),
    )

    order.refresh_from_db()
    assert order.technical_diagnosis == 'Corrente gasta'
    assert order.total_amount == Decimal('50.00')
    assert order.status == 'IN_PROGRESS'


@pytest.mark.django_db
def test_finished_order_refuses_edit(client: Client, make_order) -> None:
    order = make_order(status='COMPLETED')

    client.post(
        reverse('services:service_order_edit', args=[order.pk]),
        _edit_payload(order, bike_description='Outra bike'),
    )

    order.refresh_from_db()
    assert order.bike_description == 'Caloi Elite 29'


@pytest.mark.django_db
def test_new_checklist_does_not_assume_good_condition(client: Client, make_order) -> None:
    order = make_order()
    url = reverse('services:service_order_checklist_update', args=[order.pk])

    client.post(url, {'frame_condition': 'OK'})
    assert not hasattr(ServiceOrder.objects.get(pk=order.pk), 'checklist')

    fields = ('frame', 'tires', 'brakes', 'drivetrain', 'suspension')
    client.post(url, {f'{name}_condition': 'OK' for name in fields})
    assert ServiceOrder.objects.get(pk=order.pk).checklist.brakes_condition == 'OK'


@pytest.mark.django_db
def test_customer_created_from_order_returns_selected(client: Client) -> None:
    url = f'{reverse("customers:customer_create")}?source=os'

    response = client.post(url, {'name': 'Cliente Novo', 'active': 'on'}, follow=True)

    assert response.resolver_match.url_name == 'service_order_create'
    assert 'selected>Cliente Novo</option>' in response.content.decode()


@pytest.fixture
def order_url(transactional_db: None, make_order, live_server: LiveServer) -> str:
    order = make_order(status='IN_PROGRESS')
    return f'{live_server.url}{reverse("services:service_order_detail", args=[order.pk])}'


@pytest.mark.django_db(transaction=True)
def test_cancel_asks_before_changing_status(order_url: str, browser_page: Page) -> None:
    """Voltar mantem a OS. Confirmar cancela."""
    browser_page.goto(order_url)
    dialog = browser_page.locator('#confirm-dialog')

    browser_page.get_by_role('button', name='Cancelar OS').click()
    dialog.get_by_role('button', name='Voltar').click()
    expect(browser_page.locator('.os-status')).to_contain_text('Em manutenção')

    browser_page.get_by_role('button', name='Cancelar OS').click()
    dialog.get_by_role('button', name='Cancelar OS').click()
    expect(browser_page.locator('.os-status')).to_contain_text('Cancelada')


@pytest.mark.django_db(transaction=True)
def test_invalid_item_shows_error(order_url: str, browser_page: Page) -> None:
    browser_page.goto(order_url)
    browser_page.eval_on_selector('.os-add-item-form', '(form) => { form.noValidate = true }')

    browser_page.locator('#btn-add-item').click()

    expect(browser_page.locator('#toast-container')).to_contain_text('Confira o item')
