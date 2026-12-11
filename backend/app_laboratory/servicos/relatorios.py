"""
Relatório de uso dos equipamentos, para apresentações e reuniões.

Tudo é calculado a partir do que o sistema já registra (empréstimos, agendamentos
e baixas); não existe tabela nova. O ponto de partida é um Periodo (data inicial
e final, inclusive) e a função principal é `gerar_relatorio(periodo)`.

Definições usadas nos números (as mesmas aparecem na tela, em "Como calculamos"):

    saída                um Emprestimo cujo `retirado_em` cai dentro do período
    horas de uso         soma, notebook a notebook, do tempo em que ele esteve fora do
                         laboratório DENTRO do período (um empréstimo ainda aberto conta até agora)
    ocupação diária      % da frota em funcionamento que saiu pelo menos uma vez no dia;
                         a média considera só dias úteis (segunda a sexta)
    cobertura da frota   % dos notebooks cadastrados que foram usados ao menos uma vez
    pontualidade         % das devoluções do período feitas até a data prevista
    aproveitamento       notebooks retirados por agendamentos / notebooks reservados

A frota usada nas porcentagens é a de HOJE (notebooks cadastrados que não estão quebrados).
"""
import csv
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from django.db.models import Q
from django.utils import timezone

from ..models import Agendamento, Baixa, Emprestimo, Notebook

DIAS_DA_SEMANA = ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']
NOMES_DIAS_DA_SEMANA = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira',
                        'sexta-feira', 'sábado', 'domingo']
LIMITE_DIAS_POR_DIA = 62      # acima disso, o gráfico de evolução agrupa por semana
MAXIMO_DE_DIAS = 3 * 366      # período personalizado é limitado a ~3 anos
SEM_AGENDAMENTO = 'Avulso (sem agendamento)'


# =============================================================== período

@dataclass(frozen=True)
class Periodo:
    inicio: date
    fim: date   # inclusive

    @property
    def dias(self):
        return (self.fim - self.inicio).days + 1

    @property
    def comeco(self):
        """Primeiro instante do período (00:00 do dia inicial, no fuso local)."""
        return _meia_noite(self.inicio)

    @property
    def termino(self):
        """Instante logo depois do período (00:00 do dia seguinte ao final)."""
        return _meia_noite(self.fim + timedelta(days=1))

    def anterior(self):
        """Período de mesmo tamanho imediatamente antes (usado na comparação)."""
        fim = self.inicio - timedelta(days=1)
        return Periodo(fim - timedelta(days=self.dias - 1), fim)

    def datas(self):
        return [self.inicio + timedelta(days=n) for n in range(self.dias)]

    @property
    def rotulo(self):
        if self.inicio == self.fim:
            return f'{self.inicio:%d/%m/%Y}'
        return f'{self.inicio:%d/%m/%Y} a {self.fim:%d/%m/%Y}'


ATALHOS = [
    ('7d', 'Últimos 7 dias'),
    ('30d', 'Últimos 30 dias'),
    ('mes', 'Este mês'),
    ('mes_anterior', 'Mês passado'),
    ('semestre', 'Este semestre'),
    ('ano', 'Este ano'),
]
ATALHO_PADRAO = '30d'


def periodo_do_atalho(chave, hoje):
    if chave == '7d':
        return Periodo(hoje - timedelta(days=6), hoje)
    if chave == 'mes':
        return Periodo(hoje.replace(day=1), hoje)
    if chave == 'mes_anterior':
        ultimo = hoje.replace(day=1) - timedelta(days=1)
        return Periodo(ultimo.replace(day=1), ultimo)
    if chave == 'semestre':
        return Periodo(date(hoje.year, 1 if hoje.month <= 6 else 7, 1), hoje)
    if chave == 'ano':
        return Periodo(date(hoje.year, 1, 1), hoje)
    return Periodo(hoje - timedelta(days=29), hoje)   # 30d (padrão)


def ler_periodo(parametros, hoje):
    """Lê o período da URL. Devolve (Periodo, chave_do_atalho_ou_'').

    ?inicio=2026-08-01&fim=2026-11-30   período personalizado
    ?atalho=mes                          um dos ATALHOS
    (nada)                               últimos 30 dias
    """
    inicio, fim = _ler_data(parametros.get('inicio')), _ler_data(parametros.get('fim'))
    if inicio and fim:
        if fim < inicio:
            inicio, fim = fim, inicio
        fim = min(fim, hoje)                    # relatório é sobre o que já aconteceu
        inicio = min(inicio, fim)
        inicio = max(inicio, fim - timedelta(days=MAXIMO_DE_DIAS - 1))
        return Periodo(inicio, fim), ''

    chave = parametros.get('atalho')
    if chave not in dict(ATALHOS):
        chave = ATALHO_PADRAO
    return periodo_do_atalho(chave, hoje), chave


# =============================================================== consultas base

def _emprestimos_que_tocam(periodo):
    """Empréstimos que estiveram fora do laboratório em algum momento do período."""
    return (Emprestimo.objects
            .filter(retirado_em__lt=periodo.termino)
            .filter(Q(devolvido_em__isnull=True) | Q(devolvido_em__gt=periodo.comeco))
            .select_related('notebook', 'agendamento'))


def _horas_dentro(emprestimo, comeco, termino, agora):
    """Horas em que o empréstimo esteve aberto entre `comeco` e `termino`."""
    saida = max(emprestimo.retirado_em, comeco)
    volta = min(emprestimo.devolvido_em or agora, termino, agora)
    return max((volta - saida).total_seconds(), 0) / 3600


def _dias_tocados(emprestimo, periodo, agora):
    """Datas (locais) do período em que o empréstimo estava aberto."""
    saida = timezone.localtime(max(emprestimo.retirado_em, periodo.comeco)).date()
    fim_real = min(emprestimo.devolvido_em or agora, periodo.termino - timedelta(microseconds=1), agora)
    volta = timezone.localtime(fim_real).date()
    dia = saida
    while dia <= volta:
        yield dia
        dia += timedelta(days=1)


# =============================================================== relatório

def gerar_relatorio(periodo, agora=None):
    """Monta todos os números, séries e destaques do relatório (um dicionário)."""
    agora = agora or timezone.now()
    frota_total = Notebook.objects.count()
    frota = Notebook.objects.operacionais().count()

    tocam = list(_emprestimos_que_tocam(periodo))
    saidas = [e for e in tocam if periodo.comeco <= e.retirado_em < periodo.termino]

    # ---- horas de uso e notebooks em uso por dia
    horas_por_notebook = defaultdict(float)
    saidas_por_notebook = Counter(e.notebook_id for e in saidas)
    em_uso_por_dia = defaultdict(set)
    for e in tocam:
        horas_por_notebook[e.notebook_id] += _horas_dentro(e, periodo.comeco, periodo.termino, agora)
        for dia in _dias_tocados(e, periodo, agora):
            em_uso_por_dia[dia].add(e.notebook_id)
    horas_total = sum(horas_por_notebook.values())

    devolvidos = [e for e in saidas if e.devolvido_em]
    duracao_media = (sum((e.devolvido_em - e.retirado_em).total_seconds() for e in devolvidos)
                     / len(devolvidos) / 3600) if devolvidos else 0

    # ---- ocupação diária (só dias úteis)
    dias_uteis = [d for d in periodo.datas() if d.weekday() < 5]
    ocupacoes = {d: _pct(len(em_uso_por_dia.get(d, ())), frota) for d in dias_uteis}
    ocupacao_media = round(sum(ocupacoes.values()) / len(ocupacoes)) if ocupacoes else 0
    dia_pico = max(periodo.datas(), key=lambda d: (len(em_uso_por_dia.get(d, ())), d), default=None)
    pico = len(em_uso_por_dia.get(dia_pico, ())) if dia_pico else 0

    # ---- pontualidade (devoluções que aconteceram no período)
    com_prazo = (Emprestimo.objects
                 .filter(devolvido_em__gte=periodo.comeco, devolvido_em__lt=periodo.termino,
                         devolucao_prevista__isnull=False)
                 .values_list('devolvido_em', 'devolucao_prevista'))
    com_prazo = list(com_prazo)
    no_prazo = sum(1 for devolvido, previsto in com_prazo if devolvido <= previsto)

    # ---- agendamentos
    agendamentos = list(Agendamento.objects.filter(data__range=(periodo.inicio, periodo.fim))
                        .com_total_retirado())
    confirmados = [a for a in agendamentos if not a.cancelado]
    reservados = sum(a.quantidade for a in confirmados)
    retirados = sum(min(a.retirados, a.quantidade) for a in confirmados)

    # ---- manutenção
    baixas = list(Baixa.objects.filter(registrado_em__gte=periodo.comeco, registrado_em__lt=periodo.termino)
                  .select_related('notebook').order_by('-registrado_em'))
    reparos = list(Baixa.objects.filter(resolvido_em__gte=periodo.comeco, resolvido_em__lt=periodo.termino))
    tempo_reparo = (sum((b.resolvido_em - b.registrado_em).total_seconds() for b in reparos)
                    / len(reparos) / 86400) if reparos else 0

    # ---- comparação com o período anterior
    anterior = periodo.anterior()
    saidas_antes = Emprestimo.objects.filter(retirado_em__gte=anterior.comeco, retirado_em__lt=anterior.termino).count()
    horas_antes = sum(_horas_dentro(e, anterior.comeco, anterior.termino, agora)
                      for e in _emprestimos_que_tocam(anterior))

    # ---- rankings
    notebooks = {nb.pk: nb for nb in Notebook.objects.all()}
    ranking = sorted(
        ({'notebook': notebooks[pk], 'saidas': saidas_por_notebook.get(pk, 0), 'horas': round(horas, 1)}
         for pk, horas in horas_por_notebook.items() if pk in notebooks),
        key=lambda linha: (-linha['horas'], -linha['saidas'], linha['notebook'].numero),
    )
    usados = set(horas_por_notebook) | set(saidas_por_notebook)
    ociosos = [nb for nb in notebooks.values() if nb.pk not in usados and not nb.quebrado]

    pessoas = Counter(_nome(e.pessoa) for e in saidas)
    tipos = Counter((e.agendamento.get_tipo_display() if e.agendamento else SEM_AGENDAMENTO) for e in saidas)
    finalidades = Counter(_nome(e.finalidade or (e.agendamento.titulo if e.agendamento else '')) or 'Não informada'
                          for e in saidas)

    indicadores = {
        'saidas': len(saidas),
        'saidas_variacao': _variacao(len(saidas), saidas_antes),
        'saidas_antes': saidas_antes,
        'horas': round(horas_total, 1),
        'horas_variacao': _variacao(horas_total, horas_antes),
        'duracao_media': round(duracao_media, 1),
        'pessoas': len(pessoas),
        'frota': frota,
        'frota_total': frota_total,
        'notebooks_usados': len(usados),
        'cobertura': _pct(len(usados), frota_total),
        'ocupacao_media': ocupacao_media,
        'pico': pico,
        'pico_pct': _pct(pico, frota),
        'dia_pico': dia_pico if pico else None,
        'devolucoes_com_prazo': len(com_prazo),
        'pontualidade': _pct(no_prazo, len(com_prazo)) if com_prazo else None,
        'atrasados_agora': Emprestimo.objects.atrasados().count(),
        'agendamentos': len(confirmados),
        'cancelados': len(agendamentos) - len(confirmados),
        'reservados': reservados,
        'retirados_por_agenda': retirados,
        'aproveitamento': _pct(retirados, reservados) if reservados else None,
        'baixas': len(baixas),
        'reparos': len(reparos),
        'tempo_reparo_dias': round(tempo_reparo, 1),
        'quebrados_agora': frota_total - frota,
        'disponibilidade': _pct(frota, frota_total),
    }

    relatorio = {
        'periodo': periodo,
        'anterior': anterior,
        'gerado_em': agora,
        'indicadores': indicadores,
        'evolucao': _serie_evolucao(periodo, saidas, em_uso_por_dia),
        'por_dia_da_semana': _serie_dia_da_semana(saidas),
        'por_hora': _serie_por_hora(saidas),
        'por_tipo': _ranking(tipos, len(saidas)),
        'finalidades': _ranking(finalidades, len(saidas), limite=8),
        'pessoas': _ranking(pessoas, len(saidas), limite=8),
        'mais_usados': ranking[:10],
        'menos_usados': [linha for linha in reversed(ranking)][:5] if len(ranking) > 10 else [],
        'ociosos': sorted(ociosos, key=lambda nb: nb.numero),
        'baixas': baixas[:10],
        'agendamentos_por_tipo': _ranking(Counter(a.get_tipo_display() for a in confirmados), len(confirmados)),
    }
    relatorio['destaques'] = _destaques(relatorio)
    return relatorio


# =============================================================== séries para gráficos

def _serie_evolucao(periodo, saidas, em_uso_por_dia):
    """Saídas e notebooks em uso ao longo do período (por dia ou, se longo, por semana)."""
    saidas_por_dia = Counter(timezone.localtime(e.retirado_em).date() for e in saidas)
    if periodo.dias <= LIMITE_DIAS_POR_DIA:
        return {
            'agrupamento': 'dia',
            'rotulos': [f'{d:%d/%m}' for d in periodo.datas()],
            'saidas': [saidas_por_dia.get(d, 0) for d in periodo.datas()],
            'em_uso': [len(em_uso_por_dia.get(d, ())) for d in periodo.datas()],
        }

    semanas = defaultdict(lambda: {'saidas': 0, 'em_uso': set()})
    for d in periodo.datas():
        segunda = d - timedelta(days=d.weekday())
        semanas[segunda]['saidas'] += saidas_por_dia.get(d, 0)
        semanas[segunda]['em_uso'] |= em_uso_por_dia.get(d, set())
    ordem = sorted(semanas)
    return {
        'agrupamento': 'semana',
        'rotulos': [f'{max(s, periodo.inicio):%d/%m}' for s in ordem],
        'saidas': [semanas[s]['saidas'] for s in ordem],
        'em_uso': [len(semanas[s]['em_uso']) for s in ordem],
    }


def _serie_dia_da_semana(saidas):
    contagem = Counter(timezone.localtime(e.retirado_em).weekday() for e in saidas)
    return {'rotulos': DIAS_DA_SEMANA, 'valores': [contagem.get(i, 0) for i in range(7)]}


def _serie_por_hora(saidas):
    """Saídas por hora do dia. Mostra sempre 7h-18h e estende se houver saídas fora disso."""
    contagem = Counter(timezone.localtime(e.retirado_em).hour for e in saidas)
    primeira = min([7, *contagem])
    ultima = max([18, *contagem])
    horas = range(primeira, ultima + 1)
    return {'rotulos': [f'{h}h' for h in horas], 'valores': [contagem.get(h, 0) for h in horas]}


def _ranking(contagem, total, limite=None):
    itens = sorted(contagem.items(), key=lambda par: (-par[1], par[0]))
    if limite and len(itens) > limite:
        resto = sum(n for _, n in itens[limite - 1:])
        itens = itens[:limite - 1] + [('Outros', resto)]
    return [{'nome': nome, 'total': n, 'pct': _pct(n, total)} for nome, n in itens]


# =============================================================== destaques em texto

def _destaques(r):
    """Frases prontas para levar à reunião (ícone Lucide, texto)."""
    ind = r['indicadores']
    frases = []
    if not ind['saidas'] and not ind['horas']:
        return [('info', 'Nenhum notebook foi emprestado neste período.')]

    texto = f"Os notebooks saíram {ind['saidas']} vez{'es' if ind['saidas'] != 1 else ''}, somando {_horas_texto(ind['horas'])} de uso"
    if ind['saidas_variacao'] is not None:
        sentido = 'a mais' if ind['saidas_variacao'] >= 0 else 'a menos'
        texto += f" ({abs(ind['saidas_variacao'])}% {sentido} que no período anterior)"
    frases.append(('trending-up' if (ind['saidas_variacao'] or 0) >= 0 else 'trending-down', texto + '.'))

    frases.append(('activity', f"Em média, {ind['ocupacao_media']}% da frota foi usada por dia útil; "
                               f"o pico foi de {ind['pico']} notebooks"
                               + (f" em {ind['dia_pico']:%d/%m}." if ind['dia_pico'] else '.')))

    semana = r['por_dia_da_semana']['valores']
    if any(semana):
        i = max(range(7), key=lambda n: semana[n])
        frases.append(('calendar-days', f'{NOMES_DIAS_DA_SEMANA[i].capitalize()} é o dia de maior movimento '
                                        f'({semana[i]} saídas).'))

    horas = r['por_hora']
    if any(horas['valores']):
        i = max(range(len(horas['valores'])), key=lambda n: horas['valores'][n])
        frases.append(('clock', f"O horário de pico de retirada é por volta das {horas['rotulos'][i]}."))

    if r['por_tipo'] and r['por_tipo'][0]['nome'] != SEM_AGENDAMENTO:
        topo = r['por_tipo'][0]
        frases.append(('graduation-cap', f"{topo['nome']} é o principal uso: {topo['pct']}% das saídas."))

    if ind['aproveitamento'] is not None:
        frases.append(('calendar-check', f"{ind['aproveitamento']}% dos notebooks reservados na agenda foram de fato retirados."))

    if r['ociosos']:
        n = len(r['ociosos'])
        frases.append(('laptop', f"{n} notebook{'s' if n > 1 else ''} em funcionamento não "
                                 f"{'foram usados' if n > 1 else 'foi usado'} nenhuma vez: há folga para remanejar."))
    elif ind['frota']:
        frases.append(('laptop', 'Todos os notebooks em funcionamento foram usados pelo menos uma vez.'))

    if ind['pontualidade'] is not None:
        frases.append(('timer', f"{ind['pontualidade']}% das devoluções com prazo foram feitas em dia."))

    if ind['baixas']:
        frases.append(('wrench', f"{ind['baixas']} notebook{'s' if ind['baixas'] > 1 else ''} "
                                 f"{'quebraram' if ind['baixas'] > 1 else 'quebrou'} no período; "
                                 f"{ind['reparos']} reparo{'s' if ind['reparos'] != 1 else ''} concluído{'s' if ind['reparos'] != 1 else ''}."))
    return frases


# =============================================================== exportação CSV

def escrever_csv(destino, periodo, conjunto):
    """Escreve o CSV em `destino` (um HttpResponse ou arquivo).

    conjunto = 'emprestimos'  um registro por empréstimo do período (dados brutos)
               'notebooks'    uma linha por notebook, com saídas e horas de uso
               'resumo'       os indicadores do relatório, em formato chave;valor

    Usa ';' e BOM UTF-8 para abrir direto no Excel em português.
    """
    destino.write('﻿')
    escritor = csv.writer(destino, delimiter=';')

    if conjunto == 'emprestimos':
        escritor.writerow(['Notebook', 'Modelo', 'Pessoa', 'Contato', 'Finalidade', 'Agendamento', 'Tipo',
                           'Retirada', 'Devolução prevista', 'Devolução', 'Duração (h)', 'Situação'])
        agora = timezone.now()
        consulta = (Emprestimo.objects
                    .filter(retirado_em__gte=periodo.comeco, retirado_em__lt=periodo.termino)
                    .select_related('notebook', 'agendamento').order_by('retirado_em'))
        for e in consulta:
            fim = e.devolvido_em or agora
            situacao = 'Em uso' if e.ativo else ('Devolvido com atraso' if e.devolucao_prevista and e.devolvido_em > e.devolucao_prevista else 'Devolvido')
            escritor.writerow([
                e.notebook.numero, e.notebook.modelo, e.pessoa, e.contato, e.finalidade,
                e.agendamento.titulo if e.agendamento else '',
                e.agendamento.get_tipo_display() if e.agendamento else '',
                _data_hora(e.retirado_em), _data_hora(e.devolucao_prevista), _data_hora(e.devolvido_em),
                _numero((fim - e.retirado_em).total_seconds() / 3600), situacao,
            ])

    elif conjunto == 'notebooks':
        agora = timezone.now()
        horas, saidas = defaultdict(float), Counter()
        for e in _emprestimos_que_tocam(periodo):
            horas[e.notebook_id] += _horas_dentro(e, periodo.comeco, periodo.termino, agora)
            if periodo.comeco <= e.retirado_em < periodo.termino:
                saidas[e.notebook_id] += 1
        baixas = Counter(Baixa.objects.filter(registrado_em__gte=periodo.comeco, registrado_em__lt=periodo.termino)
                         .values_list('notebook_id', flat=True))
        escritor.writerow(['Notebook', 'Modelo', 'Status atual', 'Saídas', 'Horas de uso', 'Baixas no período'])
        for nb in Notebook.objects.all():
            escritor.writerow([nb.numero, nb.modelo, nb.get_status_display(), saidas.get(nb.pk, 0),
                               _numero(horas.get(nb.pk, 0)), baixas.get(nb.pk, 0)])

    else:
        r = gerar_relatorio(periodo)
        ind = r['indicadores']
        linhas = [
            ('Período', periodo.rotulo),
            ('Período anterior (comparação)', r['anterior'].rotulo),
            ('Saídas de notebooks', ind['saidas']),
            ('Saídas no período anterior', ind['saidas_antes']),
            ('Variação das saídas (%)', _vazio(ind['saidas_variacao'])),
            ('Horas de uso', _numero(ind['horas'])),
            ('Variação das horas (%)', _vazio(ind['horas_variacao'])),
            ('Duração média de um empréstimo (h)', _numero(ind['duracao_media'])),
            ('Pessoas atendidas', ind['pessoas']),
            ('Notebooks cadastrados', ind['frota_total']),
            ('Notebooks em funcionamento', ind['frota']),
            ('Notebooks usados ao menos uma vez', ind['notebooks_usados']),
            ('Cobertura da frota (%)', ind['cobertura']),
            ('Ocupação média por dia útil (%)', ind['ocupacao_media']),
            ('Pico de notebooks em uso no mesmo dia', ind['pico']),
            ('Dia do pico', ind['dia_pico'].strftime('%d/%m/%Y') if ind['dia_pico'] else ''),
            ('Pontualidade nas devoluções (%)', _vazio(ind['pontualidade'])),
            ('Agendamentos confirmados', ind['agendamentos']),
            ('Agendamentos cancelados', ind['cancelados']),
            ('Notebooks reservados', ind['reservados']),
            ('Notebooks retirados por agendamento', ind['retirados_por_agenda']),
            ('Aproveitamento das reservas (%)', _vazio(ind['aproveitamento'])),
            ('Baixas (quebras) registradas', ind['baixas']),
            ('Reparos concluídos', ind['reparos']),
            ('Tempo médio de reparo (dias)', _numero(ind['tempo_reparo_dias'])),
            ('Disponibilidade da frota hoje (%)', ind['disponibilidade']),
        ]
        escritor.writerow(['Indicador', 'Valor'])
        escritor.writerows(linhas)
        escritor.writerow([])
        escritor.writerow(['Uso por tipo', 'Saídas', '%'])
        escritor.writerows([item['nome'], item['total'], item['pct']] for item in r['por_tipo'])
        escritor.writerow([])
        escritor.writerow(['Destaques'])
        escritor.writerows([texto] for _, texto in r['destaques'])


# =============================================================== uso recente (painel)

def uso_recente(hoje=None, agora=None):
    """Números do card "Taxa de uso" do painel: ontem, média da semana e pico de 30 dias,
    além da série de saídas dos últimos 14 dias."""
    hoje = hoje or timezone.localdate()
    agora = agora or timezone.now()
    frota = Notebook.objects.operacionais().count()

    periodo = Periodo(hoje - timedelta(days=29), hoje)
    tocam = list(_emprestimos_que_tocam(periodo))
    em_uso = defaultdict(set)
    for e in tocam:
        for dia in _dias_tocados(e, periodo, agora):
            em_uso[dia].add(e.notebook_id)

    ontem = hoje - timedelta(days=1)
    ultimos_uteis = [hoje - timedelta(days=n) for n in range(1, 8) if (hoje - timedelta(days=n)).weekday() < 5]
    semana = [_pct(len(em_uso.get(d, ())), frota) for d in ultimos_uteis]

    quatorze = Periodo(hoje - timedelta(days=13), hoje)
    saidas = Counter(timezone.localtime(e.retirado_em).date() for e in tocam if e.retirado_em >= quatorze.comeco)
    return {
        'ontem': _pct(len(em_uso.get(ontem, ())), frota),
        'semana': round(sum(semana) / len(semana)) if semana else 0,
        'pico': max((_pct(len(v), frota) for v in em_uso.values()), default=0),
        'grafico': {
            'rotulos': [f'{d:%d}' for d in quatorze.datas()],
            'valores': [saidas.get(d, 0) for d in quatorze.datas()],
        },
        'saidas_14_dias': sum(saidas.values()),
    }


# =============================================================== auxiliares

def _meia_noite(dia):
    return timezone.make_aware(datetime.combine(dia, time.min))


def _ler_data(texto):
    try:
        return date.fromisoformat(texto)
    except (TypeError, ValueError):
        return None


def _pct(parte, total):
    return min(round(100 * parte / total), 100) if total else 0


def _variacao(atual, anterior):
    """Variação percentual; None quando não há base de comparação."""
    if not anterior:
        return None
    return round(100 * (atual - anterior) / anterior)


def _nome(texto):
    """Normaliza nomes digitados de jeitos diferentes ("ana souza " -> "Ana Souza")."""
    texto = ' '.join((texto or '').split())
    return texto.title() if texto.islower() or texto.isupper() else texto


def _horas_texto(horas):
    if horas < 1:
        return f'{round(horas * 60)} minutos'
    return f"{_numero(horas)} hora{'s' if horas >= 2 else ''}"


def _numero(valor):
    """1234.5 -> '1234,5' (vírgula decimal, como o Excel em português espera)."""
    return f'{valor:.1f}'.replace('.', ',')


def _data_hora(valor):
    return timezone.localtime(valor).strftime('%d/%m/%Y %H:%M') if valor else ''


def _vazio(valor):
    return '' if valor is None else valor
