"""Papeis da loja e acesso por modulo.

Cada app com namespace em MODULE_ROLES so abre para os grupos listados.
O Gerente e o superusuario acessam todos os modulos. Um app fora do mapa
fica aberto a qualquer usuario autenticado (por exemplo, o dashboard).
"""

from collections.abc import Mapping

ROLE_CASHIER = 'Caixa'
ROLE_MECHANIC = 'Mecânico'
ROLE_MANAGER = 'Gerente'

ROLES: tuple[str, ...] = (ROLE_CASHIER, ROLE_MECHANIC, ROLE_MANAGER)

MODULE_ROLES: Mapping[str, frozenset[str]] = {
    'sales': frozenset({ROLE_CASHIER}),
    'services': frozenset({ROLE_CASHIER, ROLE_MECHANIC}),
    'customers': frozenset({ROLE_CASHIER, ROLE_MECHANIC}),
    'catalog': frozenset(),
    'stock': frozenset(),
}


def user_roles(user) -> frozenset[str]:
    """Nomes dos grupos de papel do usuario, lidos uma vez por requisicao."""
    if not getattr(user, 'is_authenticated', False):
        return frozenset()
    cached = getattr(user, '_bikeshop_roles', None)
    if cached is None:
        cached = frozenset(user.groups.filter(name__in=ROLES).values_list('name', flat=True))
        user._bikeshop_roles = cached
    return cached


def can_access_module(user, module: str) -> bool:
    """Diz se o usuario pode abrir as telas do app ``module``."""
    if not getattr(user, 'is_authenticated', False):
        return False
    if user.is_superuser or module not in MODULE_ROLES:
        return True
    roles = user_roles(user)
    return ROLE_MANAGER in roles or bool(roles & MODULE_ROLES[module])


def module_access(user) -> dict[str, bool]:
    """Mapa modulo -> acesso, usado pelo menu lateral."""
    return {module: can_access_module(user, module) for module in MODULE_ROLES}
