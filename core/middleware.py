"""Controle de acesso por papel e ajuste de redirecionamento para HTMX."""

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render, resolve_url

from core.access import can_access_module


class RoleAccessMiddleware:
    """Bloqueia com 403 os modulos que o papel do usuario nao cobre.

    Deve vir depois de ``LoginRequiredMiddleware``: aqui o usuario anonimo ja
    foi mandado para a tela de login, exceto nas views publicas.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        return self._redirect_htmx_to_login(request, response)

    def process_view(self, request: HttpRequest, view_func, view_args, view_kwargs):
        match = request.resolver_match
        module = match.namespace if match else ''
        user = request.user
        if not module or not user.is_authenticated:
            return None
        if can_access_module(user, module):
            return None
        return render(request, '403.html', status=403)

    @staticmethod
    def _redirect_htmx_to_login(request: HttpRequest, response: HttpResponse) -> HttpResponse:
        """Sessao expirada numa chamada HTMX recarrega a pagina inteira no login.

        Sem isso o HTMX encaixaria a tela de login dentro de um pedaco da pagina.
        """
        if request.headers.get('HX-Request') != 'true' or response.status_code != 302:
            return response
        login_url = resolve_url(settings.LOGIN_URL)
        location = response.get('Location', '')
        if not location.startswith(login_url):
            return response
        htmx_response = HttpResponse(status=204)
        htmx_response['HX-Redirect'] = location
        return htmx_response
