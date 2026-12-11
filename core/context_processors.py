"""Variaveis de template compartilhadas."""

from django.http import HttpRequest

from core.access import ROLES, module_access, user_roles


def access(request: HttpRequest) -> dict:
    """Expoe ao menu quais modulos o usuario abre e o papel exibido."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {'can_access': {}, 'user_role_label': ''}
    roles = user_roles(user)
    if user.is_superuser:
        label = 'Administrador'
    else:
        label = ', '.join(role for role in ROLES if role in roles) or 'Sem papel'
    return {'can_access': module_access(user), 'user_role_label': label}
