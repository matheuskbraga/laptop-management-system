"""Relatório de uso dos equipamentos: tela (com versão para imprimir/PDF) e exportação CSV."""
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from ..servicos import relatorios as servico

CONJUNTOS_CSV = {
    'resumo': 'resumo',
    'emprestimos': 'emprestimos',
    'notebooks': 'uso-por-notebook',
}


@login_required
def relatorio(request):
    """Parâmetros: ?atalho=30d | mes | ... ou ?inicio=AAAA-MM-DD&fim=AAAA-MM-DD"""
    hoje = timezone.localdate()
    periodo, atalho = servico.ler_periodo(request.GET, hoje)
    dados = servico.gerar_relatorio(periodo)

    graficos = {
        'evolucao': dados['evolucao'],
        'semana': dados['por_dia_da_semana'],
        'hora': dados['por_hora'],
    }
    return render(request, 'relatorios/relatorio.html', {
        **dados,
        'ind': dados['indicadores'],
        'graficos': graficos,
        'atalhos': servico.ATALHOS,
        'atalho': atalho,
        'hoje': hoje,
        'consulta': request.GET.urlencode(),
    })


@login_required
def exportar(request, conjunto):
    """CSV para abrir no Excel / Planilhas e montar gráficos na apresentação."""
    if conjunto not in CONJUNTOS_CSV:
        conjunto = 'resumo'
    periodo, _ = servico.ler_periodo(request.GET, timezone.localdate())
    nome = f'notelab-{CONJUNTOS_CSV[conjunto]}-{periodo.inicio:%Y%m%d}-{periodo.fim:%Y%m%d}.csv'

    resposta = HttpResponse(content_type='text/csv; charset=utf-8')
    resposta['Content-Disposition'] = f'attachment; filename="{nome}"'
    servico.escrever_csv(resposta, periodo, conjunto)
    return resposta
