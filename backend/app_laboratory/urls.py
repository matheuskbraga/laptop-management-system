"""Mapa de endereços (URL) -> função que atende (view).

O "name" de cada rota é usado nos templates com {% url 'nome' %} e nos redirect().
"""
from django.urls import path

from .views import agenda, emprestimos, notebooks, painel, relatorios

urlpatterns = [
    path('', painel.painel, name='painel'),

    # Inventário
    path('notebooks/', notebooks.lista, name='notebooks'),
    path('notebooks/novo/', notebooks.novo, name='notebook_novo'),
    path('notebooks/<int:pk>/', notebooks.detalhe, name='notebook_detalhe'),
    path('notebooks/<int:pk>/editar/', notebooks.editar, name='notebook_editar'),
    path('notebooks/<int:pk>/remover/', notebooks.remover, name='notebook_remover'),
    path('notebooks/<int:pk>/baixa/', notebooks.dar_baixa, name='notebook_baixa'),
    path('notebooks/<int:pk>/reparar/', notebooks.reparar, name='notebook_reparar'),
    path('notebooks/<int:pk>/devolver/', notebooks.devolver, name='notebook_devolver'),

    # Empréstimos
    path('emprestimos/', emprestimos.lista, name='emprestimos'),
    path('emprestimos/novo/', emprestimos.novo, name='emprestimo_novo'),
    path('emprestimos/<int:pk>/devolver/', emprestimos.devolver, name='emprestimo_devolver'),

    # Agenda
    path('agenda/', agenda.calendario, name='agenda'),
    path('agenda/novo/', agenda.novo, name='agenda_novo'),
    path('agenda/disponibilidade/', agenda.disponibilidade, name='agenda_disponibilidade'),
    path('agenda/<int:pk>/', agenda.detalhe, name='agenda_detalhe'),
    path('agenda/<int:pk>/editar/', agenda.editar, name='agenda_editar'),
    path('agenda/<int:pk>/cancelar/', agenda.cancelar, name='agenda_cancelar'),
    path('agenda/<int:pk>/reativar/', agenda.reativar, name='agenda_reativar'),
    path('agenda/<int:pk>/devolver/', agenda.devolver_todos, name='agenda_devolver'),

    # Relatório de uso
    path('relatorio/', relatorios.relatorio, name='relatorio'),
    path('relatorio/exportar/<slug:conjunto>/', relatorios.exportar, name='relatorio_exportar'),
]
