"""Empréstimos: lista (ativos + histórico), novo empréstimo e devolução."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from ..forms import EmprestimoForm
from ..models import Agendamento, Emprestimo, Notebook
from ..servicos.emprestimos import (
    NotebookIndisponivel,
    preenchimento_pelo_agendamento,
    registrar_devolucao,
    registrar_emprestimo,
)
from .comum import ler_inteiro, voltar_para_origem

ITENS_POR_PAGINA = 25


@login_required
def lista(request):
    busca = request.GET.get('q', '').strip()

    ativos = (Emprestimo.objects.ativos()
              .select_related('notebook', 'registrado_por', 'agendamento')
              .order_by('devolucao_prevista', '-retirado_em'))
    historico = (Emprestimo.objects.devolvidos()
                 .select_related('notebook', 'registrado_por', 'recebido_por')
                 .order_by('-devolvido_em'))

    if busca:
        filtro = Q(pessoa__icontains=busca) | Q(notebook__numero__icontains=busca) | Q(finalidade__icontains=busca)
        ativos = ativos.filter(filtro)
        historico = historico.filter(filtro)

    pagina = Paginator(historico, ITENS_POR_PAGINA).get_page(request.GET.get('pagina'))
    return render(request, 'emprestimos/lista.html', {'ativos': ativos, 'pagina': pagina, 'q': busca})


@login_required
def novo(request):
    """Formulário de saída.

    Pode vir pré-preenchido:
      ?agendamento=ID  -> dados do agendamento + notebooks já marcados
      ?notebook=ID     -> só aquele notebook marcado (botão "Emprestar" do card)
    """
    agendamento = Agendamento.objects.filter(pk=ler_inteiro(request.GET.get('agendamento'), 0)).first()
    campos_iniciais, pre_selecionados = {}, []
    if agendamento:
        campos_iniciais, pre_selecionados = preenchimento_pelo_agendamento(agendamento)
    elif (notebook_id := request.GET.get('notebook', '')).isdigit():
        pre_selecionados = [int(notebook_id)]

    form = EmprestimoForm(request.POST or None, initial={**campos_iniciais, 'notebooks': pre_selecionados})

    if request.method == 'POST' and form.is_valid():
        dados = form.dados_do_emprestimo()
        try:
            notebooks = registrar_emprestimo(form.cleaned_data['notebooks'], request.user, **dados)
        except NotebookIndisponivel:
            messages.error(request, 'Algum notebook selecionado acabou de ser emprestado. Revise a seleção.')
            return redirect(request.get_full_path())

        nomes = ', '.join(str(nb) for nb in notebooks)
        messages.success(request, f'Empréstimo registrado para {dados["pessoa"]}: {nomes}.')
        if dados.get('agendamento'):
            return redirect('agenda_detalhe', dados['agendamento'].pk)
        return redirect('emprestimos')

    # Ids marcados como texto, para o template comparar com cada checkbox
    selecionados = {str(valor) for valor in (form['notebooks'].value() or [])}
    return render(request, 'emprestimos/formulario.html', {
        'form': form,
        'disponiveis': Notebook.objects.disponiveis(),
        'selecionados': selecionados,
        'agendamento': agendamento,
    })


@login_required
@require_POST
def devolver(request, pk):
    devolvidos = registrar_devolucao(Emprestimo.objects.filter(pk=pk), request.user)
    if devolvidos:
        messages.success(request, f'Devolução de {devolvidos[0].notebook} registrada.')
    else:
        messages.info(request, 'Esse empréstimo já havia sido encerrado.')
    return voltar_para_origem(request, 'emprestimos')
