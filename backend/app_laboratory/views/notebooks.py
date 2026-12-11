"""Inventário de notebooks: listar, cadastrar, editar, remover, dar baixa e reparar."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from ..forms import BaixaForm, NotebookForm, NotebookLoteForm
from ..models import Notebook
from ..servicos import notebooks as servico
from ..servicos.emprestimos import registrar_devolucao
from .comum import voltar_para_origem

# Abas de filtro da lista: (valor do ?status=, texto da aba)
ABAS_DE_STATUS = [
    ('', 'Todos'),
    (Notebook.Status.DISPONIVEL, 'Disponíveis'),
    (Notebook.Status.EMPRESTADO, 'Emprestados'),
    (Notebook.Status.QUEBRADO, 'Quebrados'),
]


@login_required
def lista(request):
    """Grade de notebooks com filtro por status (?status=) e busca (?q=)."""
    status = request.GET.get('status', '')
    busca = request.GET.get('q', '').strip()

    notebooks = Notebook.objects.com_estado_atual()
    if status in Notebook.Status.values:
        notebooks = notebooks.filter(status=status)
    if busca:
        # Procura no número, no modelo ou no nome de quem está com o notebook agora
        notebooks = notebooks.filter(
            Q(numero__icontains=busca)
            | Q(modelo__icontains=busca)
            | Q(emprestimos__pessoa__icontains=busca, emprestimos__devolvido_em__isnull=True)
        ).distinct()

    contagem = Notebook.objects.contagem_por_status()
    abas = [
        {'status': valor, 'texto': texto, 'total': contagem[valor or 'total'], 'ativa': valor == status}
        for valor, texto in ABAS_DE_STATUS
    ]
    return render(request, 'notebooks/lista.html', {
        'notebooks': notebooks, 'status': status, 'q': busca, 'abas': abas,
    })


@login_required
def novo(request):
    """Cadastro de notebook. Tem dois modos: 'unico' (um por vez) e 'lote' (vários)."""
    modo = request.POST.get('modo') or request.GET.get('modo') or 'unico'
    form = NotebookForm()
    lote_form = NotebookLoteForm()

    if request.method == 'POST' and modo == 'lote':
        lote_form = NotebookLoteForm(request.POST)
        if lote_form.is_valid():
            criados, ignorados = servico.cadastrar_em_lote(lote_form.numeros(), lote_form.cleaned_data['modelo'])
            mensagem = f'{criados} notebook(s) cadastrado(s).'
            if ignorados:
                mensagem += f' {ignorados} já existiam e foram ignorados.'
            messages.success(request, mensagem)
            return redirect('notebooks')

    elif request.method == 'POST':
        form = NotebookForm(request.POST)
        if form.is_valid():
            notebook = form.save()
            messages.success(request, f'Notebook {notebook} cadastrado.')
            # Botão "Salvar e cadastrar outro" volta para o formulário vazio
            return redirect('notebook_novo' if 'outro' in request.POST else 'notebooks')

    return render(request, 'notebooks/formulario.html', {'form': form, 'lote_form': lote_form, 'modo': modo})


@login_required
def detalhe(request, pk):
    notebook = get_object_or_404(Notebook.objects.com_estado_atual(), pk=pk)
    return render(request, 'notebooks/detalhe.html', {
        'nb': notebook,
        'emprestimos': notebook.emprestimos.select_related('registrado_por', 'recebido_por', 'agendamento')[:50],
        'total_emprestimos': notebook.emprestimos.count(),
        'baixas': notebook.baixas.select_related('registrado_por', 'resolvido_por'),
    })


@login_required
def editar(request, pk):
    notebook = get_object_or_404(Notebook, pk=pk)
    form = NotebookForm(request.POST or None, instance=notebook)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'Notebook {notebook} atualizado.')
        return redirect('notebook_detalhe', notebook.pk)
    return render(request, 'notebooks/formulario.html', {'form': form, 'nb': notebook, 'modo': 'unico'})


@login_required
@require_POST
def remover(request, pk):
    notebook = get_object_or_404(Notebook, pk=pk)
    if notebook.emprestado:
        messages.error(request, f'{notebook} está emprestado. Registre a devolução antes de remover.')
        return voltar_para_origem(request, 'notebooks')
    notebook.delete()
    messages.success(request, f'Notebook {notebook} removido do inventário.')
    return redirect('notebooks')


@login_required
@require_POST
def dar_baixa(request, pk):
    """Marca como quebrado. A senha do gerenciador logado funciona como autorização."""
    notebook = get_object_or_404(Notebook, pk=pk)
    form = BaixaForm(request.POST, usuario=request.user)

    if notebook.quebrado:
        messages.info(request, f'{notebook} já está marcado como quebrado.')
    elif form.is_valid():
        servico.dar_baixa(notebook, form.cleaned_data['motivo'], request.user)
        messages.warning(request, f'{notebook} foi marcado como QUEBRADO e saiu de circulação.')
    else:
        messages.error(request, f'Baixa de {notebook} não realizada. {form.erros_em_texto()}')

    return voltar_para_origem(request, 'notebooks')


@login_required
@require_POST
def reparar(request, pk):
    notebook = get_object_or_404(Notebook, pk=pk)
    if notebook.quebrado:
        servico.marcar_como_reparado(notebook, request.POST.get('solucao', '').strip(), request.user)
        messages.success(request, f'{notebook} reparado e disponível novamente.')
    return voltar_para_origem(request, 'notebooks')


@login_required
@require_POST
def devolver(request, pk):
    """Atalho dos cards: devolve o empréstimo ativo deste notebook."""
    notebook = get_object_or_404(Notebook, pk=pk)
    if registrar_devolucao(notebook.emprestimos.all(), request.user):
        messages.success(request, f'Devolução de {notebook} registrada.')
    return voltar_para_origem(request, 'notebooks')
