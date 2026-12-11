"""Regras do inventário: cadastro em lote, baixa (notebook quebrado) e reparo."""
from django.db import transaction
from django.utils import timezone

from ..models import Baixa, Notebook

AVISO_EMPRESTIMO_ENCERRADO = 'Encerrado automaticamente: notebook dado como quebrado.'


def cadastrar_em_lote(numeros, modelo=''):
    """Cria um notebook para cada número da lista, pulando os que já existem.

    Devolve (quantos_foram_criados, quantos_ja_existiam).
    """
    ja_existem = set(Notebook.objects.filter(numero__in=numeros).values_list('numero', flat=True))
    novos = [Notebook(numero=numero, modelo=modelo) for numero in numeros if numero not in ja_existem]
    Notebook.objects.bulk_create(novos)
    return len(novos), len(ja_existem)


@transaction.atomic
def dar_baixa(notebook, motivo, usuario):
    """Marca o notebook como QUEBRADO e registra o motivo.

    Se ele estava emprestado, o empréstimo é encerrado na mesma hora
    (o notebook não pode continuar "com alguém" estando fora de circulação).
    """
    agora = timezone.now()

    for emprestimo in notebook.emprestimos.ativos():
        emprestimo.devolvido_em = agora
        emprestimo.recebido_por = usuario
        emprestimo.observacoes = _acrescentar_linha(emprestimo.observacoes, AVISO_EMPRESTIMO_ENCERRADO)
        emprestimo.save()

    Baixa.objects.create(notebook=notebook, motivo=motivo, registrado_por=usuario, registrado_em=agora)
    notebook.mudar_status(Notebook.Status.QUEBRADO)


@transaction.atomic
def marcar_como_reparado(notebook, solucao, usuario):
    """Encerra a baixa aberta e devolve o notebook para circulação."""
    notebook.baixas.ativas().update(resolvido_em=timezone.now(), resolvido_por=usuario, solucao=solucao)
    notebook.mudar_status(Notebook.Status.DISPONIVEL)


def _acrescentar_linha(texto, linha):
    return f'{texto}\n{linha}' if texto else linha
