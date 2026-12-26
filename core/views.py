from datetime import date
from decimal import Decimal

from django.db.models import Sum, functions
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.formats import date_format

from catalog.models import Product
from core.access import can_access_module
from sales.models import Sale
from services.models import ServiceOrder
from stock.models import LOW_STOCK_LIMIT, Stock

CHART_MONTHS = 6


def _last_months(today: date, count: int) -> list[date]:
    """Primeiro dia dos ultimos ``count`` meses, do mais antigo ao atual."""
    index = today.year * 12 + today.month - 1
    return [date(month // 12, month % 12 + 1, 1) for month in range(index - count + 1, index + 1)]


def _sales_summary(today: date) -> dict[str, object]:
    """Faturamento, vendas do dia e serie mensal, com zero nos meses sem venda."""
    completed = Sale.objects.filter(status=Sale.Status.COMPLETED)
    months = _last_months(today, CHART_MONTHS)
    totals = {
        row['month'].date(): row['total']
        for row in completed.filter(created_at__date__gte=months[0])
        .annotate(month=functions.TruncMonth('created_at'))
        .values('month')
        .annotate(total=Sum('total_amount'))
        .order_by('month')
    }
    return {
        'total_vendas': completed.aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00'),
        'vendas_mes': totals.get(months[-1], Decimal('0.00')),
        'vendas_hoje': completed.filter(created_at__date=today).count(),
        'ultimas_vendas': completed.select_related('customer', 'service_order').order_by(
            '-created_at'
        )[:5],
        'chart_labels': [date_format(month, 'M/Y') for month in months],
        'chart_data': [float(totals.get(month, 0)) for month in months],
    }


def _workshop_summary() -> dict[str, object]:
    """Fila da oficina: o que esta aberto, atrasado e pronto para retirada."""
    orders = ServiceOrder.objects.all()
    pending = orders.filter(status__in=ServiceOrder.EDITABLE_STATUSES)
    return {
        'os_abertas': orders.filter(status__in=ServiceOrder.OPEN_STATUSES).count(),
        'os_atrasadas': pending.filter(estimated_delivery__lt=timezone.now()).count(),
        'os_prontas': orders.filter(status=ServiceOrder.Status.COMPLETED).count(),
        'proximas_entregas': pending.filter(estimated_delivery__isnull=False)
        .select_related('customer')
        .order_by('estimated_delivery')[:5],
    }


def dashboard(request: HttpRequest) -> HttpResponse:
    """Resumo do dia. Cada bloco so aparece para quem abre o modulo correspondente."""
    low_stock = Stock.objects.filter(quantity__lt=LOW_STOCK_LIMIT, product__active=True)
    context = {
        'produtos_ativos': Product.objects.filter(active=True).count(),
        'produtos_baixo_estoque': low_stock.count(),
        'alertas_estoque': low_stock.select_related('product', 'warehouse').order_by(
            'quantity', 'product__name'
        )[:5],
    }
    if can_access_module(request.user, 'sales'):
        context |= _sales_summary(timezone.localdate())
    if can_access_module(request.user, 'services'):
        context |= _workshop_summary()
    return render(request, 'core/dashboard.html', context)
