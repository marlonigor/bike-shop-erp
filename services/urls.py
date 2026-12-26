from django.urls import path

from . import views

app_name = 'services'

urlpatterns = [
    path('', views.service_order_list, name='service_order_list'),
    path('nova/', views.service_order_create, name='service_order_create'),
    path('<uuid:pk>/', views.service_order_detail, name='service_order_detail'),
    path('<uuid:pk>/editar/', views.service_order_edit, name='service_order_edit'),
    path('<uuid:pk>/itens/adicionar/', views.service_order_add_item, name='service_order_add_item'),
    path(
        '<uuid:pk>/itens/<uuid:item_id>/remover/',
        views.service_order_remove_item,
        name='service_order_remove_item',
    ),
    path(
        '<uuid:pk>/status/<str:target_status>/',
        views.service_order_change_status,
        name='service_order_change_status',
    ),
    path('<uuid:pk>/faturar/', views.service_order_invoice, name='service_order_invoice'),
    path('<uuid:pk>/recibo/', views.service_order_receipt, name='service_order_receipt'),
    path(
        '<uuid:pk>/checklist/',
        views.service_order_checklist_update,
        name='service_order_checklist_update',
    ),
]
