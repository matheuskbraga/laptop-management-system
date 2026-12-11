"""Variáveis disponíveis em TODOS os templates (registrado em settings.TEMPLATES)."""
from django.urls import reverse
from django.utils import timezone

from .models import Agendamento, Emprestimo, Notebook


def contadores_do_menu(request):
    """Monta o menu lateral: itens, item ativo e as "bolinhas" com contagens."""
    if not request.user.is_authenticated:
        return {}

    quebrados = Notebook.objects.quebrados().count()
    atrasados = Emprestimo.objects.atrasados().count()
    agenda_hoje = Agendamento.objects.confirmados().filter(data=timezone.localdate()).count()
    rota = request.resolver_match.url_name if request.resolver_match else ''
    rota = rota or ''

    def item(rota_do_link, icone, texto, ativo_se='', badge=0, cor='', dica=''):
        return {
            'href': reverse(rota_do_link), 'icone': icone, 'texto': texto,
            # "ativo_se" é um pedaço do nome da rota: 'notebook' ativa notebooks, notebook_detalhe...
            'ativo': bool(ativo_se) and (rota == ativo_se or (ativo_se.endswith('*') and rota.startswith(ativo_se[:-1]))),
            'badge': badge, 'cor': cor, 'dica': dica,
        }

    operacao = [
        item('painel', 'layout-grid', 'Painel', 'painel'),
        item('notebooks', 'laptop', 'Notebooks', 'notebook*', quebrados, 'bg-red-500 text-white', 'Quebrados'),
        item('emprestimos', 'arrow-left-right', 'Empréstimos', 'emprestimo*', atrasados, 'bg-amber-400 text-stone-900', 'Atrasados'),
        item('agenda', 'calendar-days', 'Agenda', 'agenda*', agenda_hoje, 'bg-stone-700 text-stone-100', 'Agendamentos hoje'),
        item('relatorio', 'chart-column', 'Relatório de uso', 'relatorio*'),
    ]
    rapidas = [
        item('emprestimo_novo', 'zap', 'Novo empréstimo'),
        item('agenda_novo', 'calendar-plus', 'Novo agendamento'),
    ]
    if request.user.is_staff:
        rapidas.append({'href': reverse('admin:index'), 'icone': 'shield', 'texto': 'Administração',
                        'ativo': False, 'badge': 0})

    return {
        'menu': [('Operação', operacao), ('Ações rápidas', rapidas)],
        'menu_quebrados': quebrados,
        'menu_atrasados': atrasados,
        'menu_agenda_hoje': agenda_hoje,
    }
