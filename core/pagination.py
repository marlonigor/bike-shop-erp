"""Paginacao compartilhada das listagens."""

from django.core.paginator import Page, Paginator
from django.db.models import QuerySet
from django.http import HttpRequest

LIST_PAGE_SIZE = 25


def paginate(request: HttpRequest, queryset: QuerySet, per_page: int = LIST_PAGE_SIZE) -> Page:
    """Devolve a pagina pedida em ``?page=``. Numero invalido cai na pagina mais proxima."""
    return Paginator(queryset, per_page).get_page(request.GET.get('page', '1'))
