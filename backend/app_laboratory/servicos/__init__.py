"""
Regras de negócio do sistema.

As views (pasta views/) só cuidam de HTTP: ler o pedido, chamar uma função
daqui e decidir qual página mostrar. Tudo o que altera dados ou faz cálculo
fica nestes módulos:

    notebooks.py     cadastro em lote, baixa (quebra) e reparo
    emprestimos.py   registrar saída e devolução
    agenda.py        capacidade/disponibilidade e montagem do calendário
    painel.py        números e feed de atividade da página inicial
    relatorios.py    relatório de uso dos equipamentos (indicadores, séries, CSV)
"""
