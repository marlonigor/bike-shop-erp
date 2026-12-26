import json
import logging
import uuid
from decimal import Decimal

from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from catalog.models import Product
from core.exceptions import BikeShopException, InsufficientStockError
from customers.forms import CustomerForm
from customers.models import WALK_IN_NAME, Customer
from stock.models import Warehouse
from stock.services import StockService

from .services import SalesService

# Valor do select de cliente do PDV para venda sem cliente identificado.
WALK_IN_ID = 'balcao'

logger = logging.getLogger(__name__)


def _plain_error(message: str, status: int = 400) -> HttpResponse:
    """Erro em texto puro: o PDV exibe com x-text, sem interpretar HTML."""
    return HttpResponse(message, status=status, content_type='text/plain; charset=utf-8')


def _to_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def _cart_context(request: HttpRequest) -> dict[str, object]:
    """Itens e total do carrinho da sessao, para as telas do PDV."""
    cart = request.session.get('cart', [])
    return {'cart': cart, 'cart_total': sum(Decimal(str(item['total'])) for item in cart)}


def _save_cart(request: HttpRequest, cart: list[dict]) -> None:
    request.session['cart'] = cart
    request.session.modified = True


def _render_cart(request: HttpRequest, error: str = '') -> HttpResponse:
    """Desenha o carrinho. Com ``error``, avisa num toast e devolve a tela ao valor salvo."""
    response = render(request, 'sales/partials/cart_items.html', _cart_context(request))
    if error:
        payload = {'showToast': {'message': error, 'type': 'error'}}
        response['HX-Trigger'] = json.dumps(payload)
    return response


def _selected_warehouse(request: HttpRequest) -> Warehouse | None:
    warehouse_id = _to_uuid(request.POST.get('warehouse_id', ''))
    return Warehouse.objects.filter(pk=warehouse_id).first() if warehouse_id else None


def _stock_error(product: Product, warehouse: Warehouse | None, quantity: int) -> str:
    """Avisa cedo que o saldo nao cobre o pedido. A trava definitiva e a da venda."""
    if warehouse is None or product.is_service:
        return ''
    available = StockService.get_balance(product, warehouse)
    if quantity <= available:
        return ''
    return f"Estoque insuficiente para '{product.name}': disponível {available}, pedido {quantity}."


def _add_to_cart(request: HttpRequest, product: Product, quantity: int) -> HttpResponse:
    """Soma o produto ao carrinho da sessao."""
    cart = request.session.get('cart', [])
    item = next((item for item in cart if item['product_id'] == str(product.id)), None)
    new_quantity = quantity + (item['quantity'] if item else 0)

    error = _stock_error(product, _selected_warehouse(request), new_quantity)
    if error:
        return _plain_error(error)

    if item is None:
        item = {
            'product_id': str(product.id),
            'sku': product.sku,
            'name': product.name,
            'unit_price': str(product.price),
        }
        cart.append(item)
    item['quantity'] = new_quantity
    item['total'] = str(Decimal(item['unit_price']) * new_quantity)
    _save_cart(request, cart)
    return _render_cart(request)


def pdv(request: HttpRequest) -> HttpResponse:
    """Tela principal do PDV."""
    clients = Customer.objects.filter(active=True).exclude(name=WALK_IN_NAME)
    context = {
        'warehouses': Warehouse.objects.all(),
        'clients': clients,
        'customers': clients,
        'walk_in_id': WALK_IN_ID,
        'walk_in_name': WALK_IN_NAME,
        'customer_form': CustomerForm(),
        **_cart_context(request),
    }
    return render(request, 'sales/pdv.html', context)


def _search_products(query: str) -> QuerySet[Product]:
    return Product.objects.filter(active=True).filter(
        Q(name__icontains=query) | Q(sku__icontains=query)
    )


def product_search(request: HttpRequest) -> HttpResponse:
    """Busca produtos para adicionar ao carrinho (HTMX)."""
    query = request.GET.get('q', '').strip()
    if not query:
        return HttpResponse('')
    warehouse_id = request.GET.get('warehouse_id') or request.GET.get('warehouse')

    products = _search_products(query)[:10]
    warehouse = Warehouse.objects.filter(id=warehouse_id).first() if warehouse_id else None

    results = [
        {
            'product': product,
            'stock': StockService.get_balance(product, warehouse) if warehouse else 0,
        }
        for product in products
    ]

    return render(request, 'sales/partials/product_search_results.html', {'results': results})


@require_POST
def cart_scan(request: HttpRequest) -> HttpResponse:
    """Adiciona pelo Enter da busca, que e como o leitor de codigo de barras termina a leitura.

    SKU exato ganha. Sem SKU exato, um unico resultado tambem entra direto.
    """
    query = request.POST.get('q', '').strip()
    if not query:
        return _plain_error('Digite ou leia o código do produto.')

    product = Product.objects.filter(active=True, sku__iexact=query).first()
    if product is None:
        matches = list(_search_products(query)[:2])
        if not matches:
            return _plain_error(f"Nenhum produto encontrado para '{query}'.", status=404)
        if len(matches) > 1:
            return _plain_error('Mais de um produto encontrado. Escolha na lista.', status=409)
        product = matches[0]
    return _add_to_cart(request, product, 1)


@require_POST
def cart_add(request: HttpRequest) -> HttpResponse:
    """Adiciona item ao carrinho (HTMX)."""
    try:
        quantity = int(request.POST.get('quantity', 1))
    except (ValueError, TypeError):
        return _plain_error('Quantidade inválida')
    if quantity <= 0:
        return _plain_error('Quantidade deve ser maior que zero')

    product = get_object_or_404(Product, pk=request.POST.get('product_id'), active=True)
    return _add_to_cart(request, product, quantity)


@require_POST
def cart_remove(request: HttpRequest) -> HttpResponse:
    """Remove um item do carrinho por product_id (HTMX)."""
    product_id = request.POST.get('product_id')
    cart = request.session.get('cart', [])
    _save_cart(request, [item for item in cart if item['product_id'] != str(product_id)])
    return _render_cart(request)


@require_POST
def cart_update(request: HttpRequest) -> HttpResponse:
    """Atualiza a quantidade de um item no carrinho (HTMX)."""
    try:
        quantity = int(request.POST.get('quantity', 0))
    except (ValueError, TypeError):
        return _plain_error('Quantidade inválida')
    if quantity <= 0:
        return _plain_error('Quantidade deve ser maior que zero')

    product_id = _to_uuid(request.POST.get('product_id', ''))
    cart = request.session.get('cart', [])
    item = next((item for item in cart if item['product_id'] == str(product_id)), None)
    if item is None:
        return _render_cart(request)

    product = Product.objects.filter(pk=product_id).first()
    error = _stock_error(product, _selected_warehouse(request), quantity) if product else ''
    if error:
        return _render_cart(request, error)

    item['quantity'] = quantity
    item['total'] = str(Decimal(item['unit_price']) * quantity)
    _save_cart(request, cart)
    return _render_cart(request)


@require_POST
def cart_clear(request: HttpRequest) -> HttpResponse:
    """Limpa todos os itens do carrinho (HTMX)."""
    _save_cart(request, [])
    return _render_cart(request)


@require_POST
def sale_complete(request: HttpRequest) -> HttpResponse:
    """Finaliza a venda."""
    cart = request.session.get('cart', [])
    if not cart:
        return _plain_error('Carrinho vazio')

    customer_id = request.POST.get('customer_id') or request.POST.get('client_id')
    warehouse_id = request.POST.get('warehouse_id')

    if not customer_id or not warehouse_id:
        return _plain_error('Selecione cliente e depósito')

    if customer_id == WALK_IN_ID:
        customer = Customer.walk_in()
    else:
        customer = get_object_or_404(Customer, pk=customer_id)
    warehouse = get_object_or_404(Warehouse, pk=warehouse_id)

    # Montar items_data com o preco atual do cadastro (o carrinho guarda so a referencia)
    products = Product.objects.filter(
        pk__in=[item['product_id'] for item in cart], active=True
    ).in_bulk()
    items_data = []
    for item in cart:
        product = products.get(_to_uuid(item['product_id']))
        if product is None:
            return _plain_error(f"O produto '{item['name']}' não está mais disponível para venda.")
        if item['quantity'] <= 0:
            return _plain_error(f"Quantidade inválida para '{product.name}'.")
        items_data.append(
            {
                'product': product,
                'quantity': item['quantity'],
                'unit_price': product.price,
            }
        )

    try:
        sale = SalesService.create_sale(
            customer=customer, warehouse=warehouse, items_data=items_data
        )

        # Limpar carrinho
        _save_cart(request, [])

        return render(request, 'sales/partials/sale_success.html', {'sale': sale})
    except InsufficientStockError as e:
        return _plain_error(
            f"Estoque insuficiente para '{e.product.name}': disponível {e.available}, "
            f'pedido {e.requested}.'
        )
    except (BikeShopException, ValueError) as e:
        return _plain_error(str(e))
    except Exception:
        logger.exception('Falha inesperada ao finalizar venda')
        return _plain_error('Não foi possível finalizar a venda. Tente de novo.', status=500)
