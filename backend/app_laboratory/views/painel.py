"""Página inicial: resumo do inventário, agenda da semana, empréstimos, uso e atividade."""
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from ..models import Agendamento, Emprestimo, Notebook
from ..servicos.painel import atividade_recente, resumo_do_inventario, semana_da_agenda
from ..servicos.relatorios import uso_recente


@login_required
def painel(request):
    hoje = timezone.localdate()
    agendamentos = Agendamento.objects.confirmados()

    return render(request, 'painel/painel.html', {
        'hoje': hoje,
        'resumo': resumo_do_inventario(),
        'atrasados': list(Emprestimo.objects.atrasados().select_related('notebook')),
        'emprestimos_ativos': (Emprestimo.objects.ativos().select_related('notebook', 'agendamento')
                               .order_by('devolucao_prevista', '-retirado_em')[:8]),
        'total_ativos': Emprestimo.objects.ativos().count(),
        'semana': semana_da_agenda(hoje),
        'agenda_hoje': agendamentos.filter(data=hoje).com_total_retirado(),
        'proximos': agendamentos.filter(data__gt=hoje, data__lte=hoje + timedelta(days=7))[:5],
        'quebrados': Notebook.objects.quebrados().com_estado_atual(),
        'atividade': atividade_recente(limite=8),
        'uso': uso_recente(hoje),
    })
