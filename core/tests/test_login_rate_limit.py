"""Testes do limite de tentativas de login (django-axes)."""

import pytest
from django.conf import settings
from django.urls import reverse

pytestmark = pytest.mark.django_db


def _post_login(client, username, password):
    return client.post(reverse('login'), {'username': username, 'password': password})


def test_login_bloqueia_apos_limite_de_tentativas(anonymous_client, make_user):
    """Depois do limite de senhas erradas, o login responde bloqueio (429)."""
    make_user('caixa1')
    for _ in range(settings.AXES_FAILURE_LIMIT):
        _post_login(anonymous_client, 'caixa1', 'senha-errada')

    # A proxima tentativa ja esta travada, mesmo com a senha certa.
    bloqueada = _post_login(anonymous_client, 'caixa1', 'senha-de-teste-123')
    assert bloqueada.status_code == settings.AXES_HTTP_RESPONSE_CODE


def test_senha_certa_antes_do_limite_entra_normal(anonymous_client, make_user):
    """Poucas tentativas erradas nao travam: a senha certa ainda entra."""
    make_user('caixa2')
    for _ in range(settings.AXES_FAILURE_LIMIT - 1):
        _post_login(anonymous_client, 'caixa2', 'senha-errada')

    ok = _post_login(anonymous_client, 'caixa2', 'senha-de-teste-123')
    assert ok.status_code == 302
    assert ok.url == reverse('dashboard')


def test_acerto_zera_o_contador(anonymous_client, make_user):
    """Um acerto limpa as tentativas, entao erros antigos nao somam ate travar."""
    make_user('caixa3')
    for _ in range(settings.AXES_FAILURE_LIMIT - 1):
        _post_login(anonymous_client, 'caixa3', 'senha-errada')
    _post_login(anonymous_client, 'caixa3', 'senha-de-teste-123')

    # Logado; sai para repetir o fluxo de login.
    anonymous_client.post(reverse('logout'))

    for _ in range(settings.AXES_FAILURE_LIMIT - 1):
        _post_login(anonymous_client, 'caixa3', 'senha-errada')
    reentrada = _post_login(anonymous_client, 'caixa3', 'senha-de-teste-123')
    assert reentrada.status_code == 302
