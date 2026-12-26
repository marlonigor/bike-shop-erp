import re

from django.db import models

from core.models import ModelBase

WALK_IN_NAME = 'Consumidor final'


class Customer(ModelBase):
    """
    Modelo de Cliente para gestao cadastral, historico e vinculo com vendas e servicos.

    Exemplo de uso:
        customer = Customer.objects.create(
            name='Carlos Santana',
            email='carlos@exemplo.com',
            phone='11987654321',
            document='12345678901',
            active=True
        )
    """

    name = models.CharField(max_length=255, verbose_name='Nome')
    email = models.EmailField(verbose_name='E-mail', blank=True, null=True)
    phone = models.CharField(max_length=20, verbose_name='Telefone', blank=True, null=True)
    document = models.CharField(
        max_length=20,
        verbose_name='CPF/CNPJ',
        blank=True,
        null=True,
        help_text='Apenas números',
    )
    active = models.BooleanField(default=True, verbose_name='Ativo')

    class Meta:
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'
        ordering = ['name']

    def __str__(self) -> str:
        return self.name

    @classmethod
    def walk_in(cls) -> 'Customer':
        """Cadastro unico que recebe as vendas de balcao sem cliente identificado."""
        customer = cls.objects.filter(name=WALK_IN_NAME).order_by('created_at').first()
        return customer or cls.objects.create(name=WALK_IN_NAME)

    @property
    def whatsapp_number(self) -> str:
        """Telefone com DDI para links wa.me. Vazio quando falta o DDD."""
        digits = re.sub(r'\D', '', self.phone or '')
        if len(digits) in {10, 11}:
            return f'55{digits}'
        return digits if len(digits) in {12, 13} and digits.startswith('55') else ''
