"""Regras de empréstimo: saída de notebooks e devolução."""
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from ..models import Emprestimo, Notebook


class NotebookIndisponivel(Exception):
    """Algum notebook escolhido deixou de estar disponível antes de salvar."""


@transaction.atomic
def registrar_emprestimo(notebooks, usuario, **dados):
    """Cria um Emprestimo para cada notebook e marca todos como EMPRESTADO.

    `dados` são os campos do formulário (pessoa, contato, finalidade...).

    Por que o select_for_update? Dois gerenciadores podem escolher o mesmo
    notebook ao mesmo tempo. Aqui relemos os notebooks travando as linhas
    e conferimos de novo que todos continuam disponíveis.
    """
    ids = [nb.pk for nb in notebooks]
    livres = list(Notebook.objects.select_for_update().disponiveis().filter(pk__in=ids))
    if len(livres) != len(ids):
        raise NotebookIndisponivel()

    for notebook in livres:
        Emprestimo.objects.create(notebook=notebook, registrado_por=usuario, **dados)
        notebook.mudar_status(Notebook.Status.EMPRESTADO)
    return livres


@transaction.atomic
def registrar_devolucao(emprestimos, usuario):
    """Encerra os empréstimos recebidos e devolve os notebooks para DISPONÍVEL.

    `emprestimos` é uma consulta (QuerySet). Devolve a lista dos que foram encerrados.
    """
    agora = timezone.now()
    devolvidos = []
    for emprestimo in emprestimos.ativos().select_related('notebook'):
        emprestimo.devolvido_em = agora
        emprestimo.recebido_por = usuario
        emprestimo.save(update_fields=['devolvido_em', 'recebido_por'])

        # Só volta para disponível se ainda estava emprestado (um quebrado continua quebrado)
        if emprestimo.notebook.emprestado:
            emprestimo.notebook.mudar_status(Notebook.Status.DISPONIVEL)
        devolvidos.append(emprestimo)
    return devolvidos


def preenchimento_pelo_agendamento(agendamento):
    """Valores iniciais do formulário quando a retirada vem de um agendamento.

    Devolve (campos_iniciais, ids_dos_notebooks_pre_selecionados).
    """
    fim = timezone.make_aware(datetime.combine(agendamento.data, agendamento.hora_fim))
    campos = {
        'pessoa': agendamento.solicitante,
        'contato': agendamento.contato,
        'finalidade': agendamento.titulo,
        'agendamento': agendamento,
        'devolucao_prevista': fim if fim > timezone.now() else None,
    }
    ja_retirados = agendamento.emprestimos.ativos().count()
    faltam = max(agendamento.quantidade - ja_retirados, 0)
    pre_selecionados = list(Notebook.objects.disponiveis().values_list('pk', flat=True)[:faltam])
    return campos, pre_selecionados
