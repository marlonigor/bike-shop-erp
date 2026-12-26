"""Controladores web para gestao cadastral de clientes."""

import json
import uuid

from django.contrib import messages
from django.db.models import Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.html import format_html

from core.pagination import paginate

from .forms import CustomerForm
from .models import Customer


def customer_list(request: HttpRequest) -> HttpResponse:
    """Lista todos os clientes com busca por nome, telefone ou documento e suporte a HTMX."""
    customers = Customer.objects.all()
    search = request.GET.get('q', '').strip()
    if search:
        customers = customers.filter(
            Q(name__icontains=search) | Q(phone__icontains=search) | Q(document__icontains=search)
        )

    page_obj = paginate(request, customers)
    context = {'customers': page_obj.object_list, 'page_obj': page_obj, 'search': search}
    template = (
        'customers/partials/customer_table.html'
        if request.headers.get('HX-Request')
        else 'customers/customer_list.html'
    )
    return render(request, template, context)


def _pdv_customer_response(customer: Customer) -> HttpResponse:
    """Gera tag option selecionada e triggers HTMX para insercao imediata no PDV."""
    payload = {
        'customerCreated': {'id': str(customer.id), 'name': customer.name},
        'showToast': {'message': f'Cliente {customer.name} cadastrado com sucesso!'},
    }
    return HttpResponse(
        format_html('<option value="{}" selected>{}</option>', customer.id, customer.name),
        headers={
            'HX-Reswap': 'beforeend',
            'HX-Retarget': '#client-select',
            # Depois do swap: o PDV precisa da option ja inserida para seleciona-la.
            'HX-Trigger-After-Swap': json.dumps(payload),
        },
    )


def _invalid_customer_create_response(request: HttpRequest, form: CustomerForm) -> HttpResponse:
    """Preserva os dados do cadastro rápido quando a validação falhar.

    Example:
        response = _invalid_customer_create_response(request, form)
    """
    is_quick_registration = request.headers.get('HX-Request') and request.GET.get('source') == 'pdv'
    template = (
        'customers/partials/pdv_customer_form.html'
        if is_quick_registration
        else 'customers/customer_form.html'
    )
    response = render(request, template, {'form': form})
    if is_quick_registration:
        response['HX-Trigger'] = 'customerFormInvalid'
    return response


def customer_create(request: HttpRequest) -> HttpResponse:
    """Cadastra um novo cliente com suporte a inclusao rapida via PDV."""
    if request.method != 'POST':
        return render(request, 'customers/customer_form.html', {'form': CustomerForm()})

    form = CustomerForm(request.POST)
    if not form.is_valid():
        return _invalid_customer_create_response(request, form)

    customer = form.save()
    if not request.headers.get('HX-Request'):
        messages.success(request, f"Cliente '{customer.name}' cadastrado com sucesso.")
        if request.GET.get('source') == 'os':
            return redirect(f'{reverse("services:service_order_create")}?customer={customer.id}')
        return redirect('customers:customer_list')

    if request.GET.get('source') == 'pdv':
        return _pdv_customer_response(customer)

    return HttpResponse(status=204, headers={'HX-Trigger': 'customerListChanged'})


def customer_edit(request: HttpRequest, pk: uuid.UUID) -> HttpResponse:
    """Edita dados cadastrais de um cliente."""
    customer = get_object_or_404(Customer, pk=pk)
    if request.method != 'POST':
        form = CustomerForm(instance=customer)
        return render(request, 'customers/customer_form.html', {'form': form, 'customer': customer})

    form = CustomerForm(request.POST, instance=customer)
    if not form.is_valid():
        return render(request, 'customers/customer_form.html', {'form': form, 'customer': customer})

    form.save()
    if request.headers.get('HX-Request'):
        payload = {
            'customerListChanged': True,
            'showToast': {
                'message': f"Cliente '{customer.name}' atualizado com sucesso.",
                'type': 'success',
            },
        }
        return HttpResponse(status=204, headers={'HX-Trigger': json.dumps(payload)})
    messages.success(request, f"Cliente '{customer.name}' atualizado com sucesso.")
    return redirect('customers:customer_list')


def customer_delete(request: HttpRequest, pk: uuid.UUID) -> HttpResponse:
    """Desativa logicamente um cliente do sistema."""
    customer = get_object_or_404(Customer, pk=pk)
    if request.method != 'POST':
        return redirect('customers:customer_list')

    customer.active = False
    customer.save()
    if request.headers.get('HX-Request'):
        payload = {
            'customerListChanged': True,
            'showToast': {
                'message': f"Cliente '{customer.name}' desativado com sucesso.",
                'type': 'success',
            },
        }
        return HttpResponse(status=204, headers={'HX-Trigger': json.dumps(payload)})
    messages.success(request, f"Cliente '{customer.name}' desativado com sucesso.")
    return redirect('customers:customer_list')
