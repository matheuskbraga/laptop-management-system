"""
Views: recebem o pedido HTTP e devolvem a página (ou um redirecionamento).

Um arquivo por área do sistema:

    painel.py        página inicial
    notebooks.py     inventário (lista, cadastro, detalhe, baixa, reparo)
    emprestimos.py   saída e devolução
    agenda.py        calendário e reservas
    relatorios.py    relatório de uso (tela, impressão e CSV)
    comum.py         funções auxiliares usadas pelas outras

Todas as views exigem login (@login_required). As que alteram dados aceitam
apenas POST (@require_POST), para que um simples link não apague nada.
"""
