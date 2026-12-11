"""Dados da página inicial (painel): números gerais, semana da agenda e feed de atividade."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from ..models import Agendamento, Baixa, Emprestimo, Notebook


def resumo_do_inventario():
    """Números dos cartões do topo do painel.

    `uso_pct` = % dos notebooks que funcionam e estão emprestados agora.
    """
    contagem = Notebook.objects.contagem_por_status()
    funcionando = contagem['total'] - contagem['quebrado']
    contagem['funcionando'] = funcionando
    contagem['uso_pct'] = round(100 * contagem['emprestado'] / funcionando) if funcionando else 0
    return contagem


def semana_da_agenda(hoje):
    """Os 7 dias da semana atual (segunda a domingo), marcando os que têm reserva."""
    segunda = hoje - timedelta(days=hoje.weekday())
    dias = [segunda + timedelta(days=n) for n in range(7)]
    com_reserva = set(Agendamento.objects.confirmados().filter(data__range=(dias[0], dias[-1]))
                      .values_list('data', flat=True))
    return [{'data': d, 'hoje': d == hoje, 'tem_reserva': d in com_reserva, 'fim_de_semana': d.weekday() >= 5}
            for d in dias]


# --------------------------------------------------------------- feed de atividade

@dataclass
class Evento:
    """Uma linha do feed "Atividade recente"."""
    quando: datetime
    tipo: str     # saida | entrada | baixa | reparo | agenda  (escolhe a cor no template)
    icone: str    # nome do ícone Lucide
    texto: str
    usuario: object = None

    CORES = {
        'saida': 'bg-blue-100 text-blue-600',
        'entrada': 'bg-emerald-100 text-emerald-600',
        'baixa': 'bg-red-100 text-red-600',
        'reparo': 'bg-amber-100 text-amber-700',
        'agenda': 'bg-stone-200 text-stone-700',
    }

    @property
    def cor(self):
        """Classes do círculo do ícone (mesmos tons do design system)."""
        return self.CORES.get(self.tipo, self.CORES['agenda'])


def atividade_recente(limite=12):
    """Junta os últimos acontecimentos de várias tabelas, do mais novo para o mais antigo.

    Pegamos os `limite` mais recentes de cada tipo, juntamos tudo, ordenamos
    por data e cortamos de novo em `limite`.
    """
    eventos = []

    for e in Emprestimo.objects.select_related('notebook', 'registrado_por').order_by('-retirado_em')[:limite]:
        eventos.append(Evento(e.retirado_em, 'saida', 'arrow-up-right',
                              f'{e.notebook} retirado por {e.pessoa}', e.registrado_por))

    for e in Emprestimo.objects.devolvidos().select_related('notebook', 'recebido_por').order_by('-devolvido_em')[:limite]:
        eventos.append(Evento(e.devolvido_em, 'entrada', 'undo-2',
                              f'{e.notebook} devolvido por {e.pessoa}', e.recebido_por))

    for b in Baixa.objects.select_related('notebook', 'registrado_por').order_by('-registrado_em')[:limite]:
        eventos.append(Evento(b.registrado_em, 'baixa', 'triangle-alert',
                              f'{b.notebook} marcado como quebrado', b.registrado_por))

    for b in Baixa.objects.resolvidas().select_related('notebook', 'resolvido_por').order_by('-resolvido_em')[:limite]:
        eventos.append(Evento(b.resolvido_em, 'reparo', 'wrench',
                              f'{b.notebook} voltou a funcionar', b.resolvido_por))

    for a in Agendamento.objects.select_related('criado_por').order_by('-criado_em')[:limite]:
        eventos.append(Evento(a.criado_em, 'agenda', 'calendar-plus',
                              f'Agendado: {a.titulo} ({a.quantidade} un. em {a.data:%d/%m})', a.criado_por))

    eventos.sort(key=lambda ev: ev.quando, reverse=True)
    return eventos[:limite]
