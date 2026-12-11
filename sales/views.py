import logging
import uuid
from decimal import Decimal

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render

from catalog.models import Product
from core.exceptions import BikeShopException, InsufficientStockError
from customers.forms import CustomerForm
from customers.models import Customer
from stock.models import Warehouse
from stock.services import StockService

from .services import SalesService

logger = logging.getLogger(__name__)


def _plain_error(message: str, status: int = 400) -> HttpResponse:
    """Erro em texto puro: o PDV exibe com x-text, sem interpretar HTML."""
    return HttpResponse(message, status=status, content_type='text/plain; charset=utf-8')


def _to_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def _cart_context(request):
    """Helper: retorna cart e cart_total da sessão."""
    cart = request.session.get('cart', [])
    cart_total = sum(Decimal(str(item['total'])) for item in cart)
    return cart, cart_total


def pdv(request: HttpRequest) -> HttpResponse:
    """Tela principal do PDV."""
    warehouses = Warehouse.objects.all()
    clients = Customer.objects.filter(active=True)

    cart, cart_total = _cart_context(request)

    context = {
        'warehouses': warehouses,
        'clients': clients,
        'customers': clients,
        'cart': cart,
        'cart_total': cart_total,
        'customer_form': CustomerForm(),
    }
    return render(request, 'sales/pdv.html', context)


def product_search(request: HttpRequest) -> HttpResponse:
    """Busca produtos para adicionar ao carrinho (HTMX)."""
    query = request.GET.get('q', '').strip()
    warehouse_id = request.GET.get('warehouse_id') or request.GET.get('warehouse')

    products = Product.objects.filter(active=True)
    if query:
        products = products.filter(name__icontains=query) | products.filter(sku__icontains=query)

    products = products[:10]
    warehouse = Warehouse.objects.filter(id=warehouse_id).first() if warehouse_id else None

    results = [
        {
            'product': product,
            'stock': StockService.get_balance(product, warehouse) if warehouse else 0,
        }
        for product in products
    ]

    return render(request, 'sales/partials/product_search_results.html', {'results': results})


def cart_add(request):
    """Adiciona item ao carrinho (HTMX)."""
    if request.method == 'POST':
        product_id = request.POST.get('product_id')
        try:
            quantity = int(request.POST.get('quantity', 1))
        except (ValueError, TypeError):
            return _plain_error('Quantidade inválida')
        if quantity <= 0:
            return _plain_error('Quantidade deve ser maior que zero')

        product = get_object_or_404(Product, pk=product_id, active=True)

        cart = request.session.get('cart', [])

        # Verifica se já existe no carrinho
        for item in cart:
            if item['product_id'] == str(product.id):
                item['quantity'] += quantity
                item['total'] = str(Decimal(item['unit_price']) * item['quantity'])
                break
        else:
            cart.append(
                {
                    'product_id': str(product.id),
                    'sku': product.sku,
                    'name': product.name,
                    'quantity': quantity,
                    'unit_price': str(product.price),
                    'total': str(product.price * quantity),
                }
            )

        request.session['cart'] = cart
        request.session.modified = True

        cart_total = sum(Decimal(item['total']) for item in cart)

        return render(
            request,
            'sales/partials/cart_items.html',
            {
                'cart': cart,
                'cart_total': cart_total,
            },
        )

    return HttpResponse(status=400)


def cart_remove(request):
    """Remove um item do carrinho por product_id (HTMX)."""
    if request.method == 'POST':
        product_id = request.POST.get('product_id')
        cart = request.session.get('cart', [])

        cart = [item for item in cart if item['product_id'] != str(product_id)]

        request.session['cart'] = cart
        request.session.modified = True

        cart_total = sum(Decimal(item['total']) for item in cart)

        return render(
            request,
            'sales/partials/cart_items.html',
            {
                'cart': cart,
                'cart_total': cart_total,
            },
        )

    return HttpResponse(status=400)


def cart_update(request):
    """Atualiza a quantidade de um item no carrinho (HTMX)."""
    if request.method == 'POST':
        product_id = request.POST.get('product_id')
        try:
            quantity = int(request.POST.get('quantity', 0))
        except (ValueError, TypeError):
            return _plain_error('Quantidade inválida')

        if quantity <= 0:
            return _plain_error('Quantidade deve ser maior que zero')

        cart = request.session.get('cart', [])

        for item in cart:
            if item['product_id'] == str(product_id):
                item['quantity'] = quantity
                item['total'] = str(Decimal(item['unit_price']) * quantity)
                break

        request.session['cart'] = cart
        request.session.modified = True

        cart_total = sum(Decimal(item['total']) for item in cart)

        return render(
            request,
            'sales/partials/cart_items.html',
            {
                'cart': cart,
                'cart_total': cart_total,
            },
        )

    return HttpResponse(status=400)


def cart_clear(request):
    """Limpa todos os itens do carrinho (HTMX)."""
    if request.method == 'POST':
        request.session['cart'] = []
        request.session.modified = True

        return render(
            request,
            'sales/partials/cart_items.html',
            {
                'cart': [],
                'cart_total': Decimal('0.00'),
            },
        )

    return HttpResponse(status=400)


def sale_complete(request: HttpRequest) -> HttpResponse:
    """Finaliza a venda."""
    if request.method != 'POST':
        return HttpResponse(status=400)

    cart = request.session.get('cart', [])
    if not cart:
        return HttpResponse('Carrinho vazio', status=400)

    customer_id = request.POST.get('customer_id') or request.POST.get('client_id')
    warehouse_id = request.POST.get('warehouse_id')

    if not customer_id or not warehouse_id:
        return HttpResponse('Selecione cliente e depósito', status=400)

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
        request.session['cart'] = []
        request.session.modified = True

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
