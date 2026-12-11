"""
Regras da agenda: quantos notebooks estão livres num horário e o calendário do mês.

Ideia central: a capacidade de um horário é

    notebooks que funcionam  -  maior quantidade reservada AO MESMO TEMPO naquele horário

"Ao mesmo tempo" importa: reservas de 8h-10h e 10h-12h não se somam,
porque uma termina quando a outra começa.
"""
import calendar
from datetime import date, time

from ..models import Agendamento, Notebook

NOMES_DOS_MESES = [
    'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
    'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro',
]
DIAS_DA_SEMANA = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']


# --------------------------------------------------------------- capacidade

def total_operacional():
    """Quantos notebooks podem ser usados (todos menos os quebrados)."""
    return Notebook.objects.operacionais().count()


def pico_reservado(agendamentos, inicio, fim):
    """Maior quantidade de notebooks reservada simultaneamente entre `inicio` e `fim`.

    Como funciona: a ocupação só muda quando alguma reserva começa. Então basta
    olhar o total reservado em cada um desses instantes e pegar o maior.
    """
    sobrepostos = [ag for ag in agendamentos if ag.sobrepoe(inicio, fim)]
    if not sobrepostos:
        return 0

    instantes = {inicio} | {ag.hora_inicio for ag in sobrepostos if ag.hora_inicio > inicio}

    def reservado_em(instante):
        return sum(ag.quantidade for ag in sobrepostos if ag.hora_inicio <= instante < ag.hora_fim)

    return max(reservado_em(t) for t in instantes)


def agendamentos_confirmados_do_dia(dia, ignorar=None):
    """Reservas confirmadas de um dia. `ignorar` serve para não contar a própria reserva ao editar."""
    consulta = Agendamento.objects.confirmados().filter(data=dia)
    if ignorar is not None:
        consulta = consulta.exclude(pk=ignorar.pk)
    return list(consulta)


def capacidade_livre(dia, inicio, fim, ignorar=None):
    """Quantos notebooks ainda podem ser reservados nesse dia e horário."""
    reservado = pico_reservado(agendamentos_confirmados_do_dia(dia, ignorar), inicio, fim)
    return max(total_operacional() - reservado, 0)


def consultar_disponibilidade(dia, inicio, fim, ignorar=None):
    """Dados que o formulário de agendamento mostra ao vivo (respondidos em JSON)."""
    conflitos = [ag for ag in agendamentos_confirmados_do_dia(dia, ignorar) if ag.sobrepoe(inicio, fim)]
    return {
        'frota': total_operacional(),
        'livres': capacidade_livre(dia, inicio, fim, ignorar),
        'conflitos': [
            {
                'titulo': ag.titulo,
                'inicio': ag.hora_inicio.strftime('%H:%M'),
                'fim': ag.hora_fim.strftime('%H:%M'),
                'quantidade': ag.quantidade,
            }
            for ag in conflitos
        ],
    }


# --------------------------------------------------------------- calendário

def montar_calendario(ano, mes, dia_selecionado, hoje):
    """Monta a grade do mês: uma lista de semanas, cada semana com 7 dias.

    Cada dia é um dicionário com os agendamentos e a "carga" (0 a 100%),
    que a tela usa para desenhar a barrinha de ocupação.
    """
    # Semanas começando na segunda; inclui os dias do mês anterior/seguinte que completam a grade
    semanas = calendar.Calendar(firstweekday=0).monthdatescalendar(ano, mes)
    primeiro_dia, ultimo_dia = semanas[0][0], semanas[-1][-1]

    agendamentos_por_dia = {}
    for ag in Agendamento.objects.filter(data__range=(primeiro_dia, ultimo_dia)).com_total_retirado():
        agendamentos_por_dia.setdefault(ag.data, []).append(ag)

    frota = total_operacional()

    def montar_dia(dia):
        agendamentos = agendamentos_por_dia.get(dia, [])
        confirmados = [ag for ag in agendamentos if not ag.cancelado]
        pico = pico_reservado(confirmados, time.min, time.max)
        return {
            'data': dia,
            'agendamentos': agendamentos,
            'pico': pico,
            'carga': _percentual(pico, frota),
            'fora_do_mes': dia.month != mes,
            'fim_de_semana': dia.weekday() >= 5,
            'hoje': dia == hoje,
            'passado': dia < hoje,
            'selecionado': dia == dia_selecionado,
        }

    return [[montar_dia(dia) for dia in semana] for semana in semanas]


def pico_do_dia(dia):
    """Maior quantidade reservada ao mesmo tempo num dia (para a barra "Pico de reserva")."""
    return pico_reservado(agendamentos_confirmados_do_dia(dia), time.min, time.max)


def contagem_por_tipo(ano, mes):
    """Agendamentos confirmados do mês, por tipo: [{'tipo': 'aula', 'nome': 'Aula', 'total': 14}, ...]"""
    rotulos = dict(Agendamento.Tipo.choices)
    contagem = {}
    for tipo in Agendamento.objects.confirmados().filter(data__year=ano, data__month=mes).values_list('tipo', flat=True):
        contagem[tipo] = contagem.get(tipo, 0) + 1
    return [{'tipo': t, 'nome': rotulos.get(t, t), 'total': n}
            for t, n in sorted(contagem.items(), key=lambda par: -par[1])]


def _percentual(parte, total):
    if not total:
        return 100 if parte else 0
    return min(round(100 * parte / total), 100)


def mes_anterior(ano, mes):
    """Dia 1 do mês anterior (usado no botão "<" do calendário)."""
    return date(ano - 1, 12, 1) if mes == 1 else date(ano, mes - 1, 1)


def mes_seguinte(ano, mes):
    """Dia 1 do mês seguinte (usado no botão ">" do calendário)."""
    return date(ano + 1, 1, 1) if mes == 12 else date(ano, mes + 1, 1)


def mes_valido(ano, mes):
    try:
        date(ano, mes, 1)
        return True
    except ValueError:
        return False
