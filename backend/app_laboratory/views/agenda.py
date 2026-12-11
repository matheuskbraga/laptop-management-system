"""Agenda: calendário do mês, criar/editar/cancelar reservas e consulta de disponibilidade."""
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..forms import AgendamentoForm
from ..models import Agendamento, Notebook
from ..servicos import agenda as servico
from ..servicos.emprestimos import registrar_devolucao
from .comum import ler_data, ler_hora, ler_inteiro


@login_required
def calendario(request):
    """Calendário mensal. Parâmetros opcionais: ?ano=2026&mes=12&dia=2026-12-01"""
    hoje = timezone.localdate()
    ano = ler_inteiro(request.GET.get('ano'), hoje.year)
    mes = ler_inteiro(request.GET.get('mes'), hoje.month)
    if not servico.mes_valido(ano, mes):
        ano, mes = hoje.year, hoje.month

    # Dia em destaque no painel lateral: o pedido na URL, senão hoje (ou o dia 1 de outro mês)
    e_mes_atual = (ano, mes) == (hoje.year, hoje.month)
    dia_selecionado = ler_data(request.GET.get('dia'), hoje if e_mes_atual else date(ano, mes, 1))

    return render(request, 'agenda/calendario.html', {
        'semanas': servico.montar_calendario(ano, mes, dia_selecionado, hoje),
        'dias_da_semana': servico.DIAS_DA_SEMANA,
        'ano': ano,
        'mes': mes,
        'nome_do_mes': servico.NOMES_DOS_MESES[mes - 1],
        'anterior': servico.mes_anterior(ano, mes),
        'seguinte': servico.mes_seguinte(ano, mes),
        'e_mes_atual': e_mes_atual,
        'hoje': hoje,
        'dia_selecionado': dia_selecionado,
        'agendamentos_do_dia': Agendamento.objects.filter(data=dia_selecionado).com_total_retirado(),
        'frota': servico.total_operacional(),
        'pico_do_dia': servico.pico_do_dia(dia_selecionado),
        'por_tipo': servico.contagem_por_tipo(ano, mes),
        'proximos': Agendamento.objects.confirmados().filter(data__gte=hoje)[:5],
    })


@login_required
def novo(request):
    valores_iniciais = {'hora_inicio': '08:00', 'hora_fim': '10:00', 'quantidade': 1}
    if dia := ler_data(request.GET.get('data')):
        valores_iniciais['data'] = dia

    form = AgendamentoForm(request.POST or None, initial=valores_iniciais)
    if request.method == 'POST' and form.is_valid():
        agendamento = form.save(commit=False)
        agendamento.criado_por = request.user
        agendamento.save()
        messages.success(request, f'Agendamento "{agendamento.titulo}" criado para {agendamento.data:%d/%m/%Y}.')
        return redirect(_link_do_dia_no_calendario(agendamento.data))

    return render(request, 'agenda/formulario.html', {'form': form, 'frota': servico.total_operacional()})


@login_required
def editar(request, pk):
    agendamento = get_object_or_404(Agendamento, pk=pk)
    form = AgendamentoForm(request.POST or None, instance=agendamento)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Agendamento atualizado.')
        return redirect('agenda_detalhe', agendamento.pk)
    return render(request, 'agenda/formulario.html', {
        'form': form, 'ag': agendamento, 'frota': servico.total_operacional(),
    })


@login_required
def detalhe(request, pk):
    agendamento = get_object_or_404(Agendamento.objects.select_related('criado_por'), pk=pk)
    emprestimos = agendamento.emprestimos.select_related('notebook').order_by('devolvido_em', 'notebook__numero')
    em_uso = [e for e in emprestimos if e.ativo]

    # Quantos ainda faltam retirar (só faz sentido enquanto o horário não passou)
    faltam = 0 if agendamento.passado else max(agendamento.quantidade - len(em_uso), 0)

    return render(request, 'agenda/detalhe.html', {
        'ag': agendamento,
        'emprestimos': emprestimos,
        'em_uso': em_uso,
        'faltam': faltam,
        'disponiveis_agora': Notebook.objects.disponiveis().count(),
    })


@login_required
@require_POST
def cancelar(request, pk):
    agendamento = get_object_or_404(Agendamento, pk=pk)
    agendamento.status = Agendamento.Status.CANCELADO
    agendamento.save(update_fields=['status'])
    messages.warning(request, f'Agendamento "{agendamento.titulo}" cancelado.')
    return redirect('agenda_detalhe', agendamento.pk)


@login_required
@require_POST
def reativar(request, pk):
    """Volta a confirmar um agendamento cancelado, se ainda houver notebooks livres."""
    agendamento = get_object_or_404(Agendamento, pk=pk)
    livres = servico.capacidade_livre(
        agendamento.data, agendamento.hora_inicio, agendamento.hora_fim, ignorar=agendamento
    )
    if agendamento.quantidade > livres:
        messages.error(request, f'Não há notebooks suficientes nesse horário (livres: {livres}).')
    else:
        agendamento.status = Agendamento.Status.CONFIRMADO
        agendamento.save(update_fields=['status'])
        messages.success(request, 'Agendamento reativado.')
    return redirect('agenda_detalhe', agendamento.pk)


@login_required
@require_POST
def devolver_todos(request, pk):
    agendamento = get_object_or_404(Agendamento, pk=pk)
    devolvidos = registrar_devolucao(agendamento.emprestimos.all(), request.user)
    messages.success(request, f'{len(devolvidos)} notebook(s) devolvido(s).')
    return redirect('agenda_detalhe', agendamento.pk)


@login_required
def disponibilidade(request):
    """Responde em JSON. Usado pelo formulário de agendamento enquanto o usuário digita.

    Exemplo: /agenda/disponibilidade/?data=2026-12-01&inicio=08:00&fim=10:00&excluir=5
    """
    dia = ler_data(request.GET.get('data'))
    inicio = ler_hora(request.GET.get('inicio'))
    fim = ler_hora(request.GET.get('fim'))
    if not (dia and inicio and fim) or fim <= inicio:
        return JsonResponse({'erro': 'parâmetros inválidos'}, status=400)

    # Ao editar, a própria reserva não deve contar como conflito
    ignorar = Agendamento.objects.filter(pk=ler_inteiro(request.GET.get('excluir'), 0)).first()
    return JsonResponse(servico.consultar_disponibilidade(dia, inicio, fim, ignorar))


def _link_do_dia_no_calendario(dia):
    return f"{reverse('agenda')}?ano={dia.year}&mes={dia.month}&dia={dia.isoformat()}"
