from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum, functions
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.formats import date_format

from catalog.models import Product
from sales.models import Sale
from stock.models import Stock


def dashboard(request: HttpRequest) -> HttpResponse:
    """Dashboard principal com resumo de vendas e estoque."""
    # Estatísticas
    total_vendas = Sale.objects.filter(status=Sale.Status.COMPLETED).aggregate(
        total=Sum('total_amount')
    )['total'] or Decimal('0.00')

    hoje = timezone.localdate()
    vendas_hoje = Sale.objects.filter(
        status=Sale.Status.COMPLETED,
        created_at__date=hoje,
    ).count()

    produtos_ativos = Product.objects.filter(active=True).count()

    produtos_baixo_estoque = Stock.objects.filter(quantity__lt=5).count()

    # Últimas vendas
    ultimas_vendas = (
        Sale.objects.filter(status=Sale.Status.COMPLETED)
        .select_related('customer')
        .order_by('-created_at')[:5]
    )

    # Alertas de estoque
    alertas_estoque = (
        Stock.objects.filter(quantity__lt=10)
        .select_related('product', 'warehouse')
        .order_by('quantity')[:5]
    )

    # Dados para o gráfico (últimos 6 meses)
    seis_meses_atras = timezone.now().replace(day=1) - timedelta(days=150)
    vendas_mensais = (
        Sale.objects.filter(status=Sale.Status.COMPLETED, created_at__gte=seis_meses_atras)
        .annotate(month=functions.TruncMonth('created_at'))
        .values('month')
        .annotate(total=Sum('total_amount'))
        .order_by('month')
    )

    chart_labels = [date_format(v['month'], 'M/Y') for v in vendas_mensais]
    chart_data = [float(v['total']) for v in vendas_mensais]

    context = {
        'total_vendas': total_vendas,
        'vendas_hoje': vendas_hoje,
        'produtos_ativos': produtos_ativos,
        'produtos_baixo_estoque': produtos_baixo_estoque,
        'ultimas_vendas': ultimas_vendas,
        'alertas_estoque': alertas_estoque,
        'chart_labels': chart_labels,
        'chart_data': chart_data,
    }

    return render(request, 'core/dashboard.html', context)
