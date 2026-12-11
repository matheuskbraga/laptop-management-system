"""
Tabelas do banco de dados.

São 4 tabelas:

    Notebook      um equipamento do laboratório (tem um status)
    Emprestimo    uma saída de UM notebook para uma pessoa (ativo enquanto não devolvido)
    Baixa         o registro de um notebook quebrado (ativa enquanto não reparado)
    Agendamento   uma reserva de N notebooks para um dia/horário

Cada model tem um QuerySet próprio com consultas prontas e com nome, por exemplo
`Emprestimo.objects.ativos()`, para não repetir filtros pelo código.
"""
from django.conf import settings
from django.db import models
from django.db.models import Count, Prefetch, Q
from django.utils import timezone

USUARIO = settings.AUTH_USER_MODEL


def _usuario_opcional():
    """Chave estrangeira para o gerenciador que fez a ação (pode ficar vazia)."""
    return models.ForeignKey(USUARIO, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')


# =============================================================== Notebook

class NotebookQuerySet(models.QuerySet):
    def disponiveis(self):
        return self.filter(status=Notebook.Status.DISPONIVEL)

    def quebrados(self):
        return self.filter(status=Notebook.Status.QUEBRADO)

    def operacionais(self):
        """Todos que funcionam (disponíveis + emprestados)."""
        return self.exclude(status=Notebook.Status.QUEBRADO)

    def contagem_por_status(self):
        """Devolve {'total': 30, 'disponivel': 20, 'emprestado': 8, 'quebrado': 2}."""
        S = Notebook.Status
        return self.aggregate(
            total=Count('id'),
            disponivel=Count('id', filter=Q(status=S.DISPONIVEL)),
            emprestado=Count('id', filter=Q(status=S.EMPRESTADO)),
            quebrado=Count('id', filter=Q(status=S.QUEBRADO)),
        )

    def com_estado_atual(self):
        """Já carrega o empréstimo e a baixa ativos de cada notebook.

        Sem isso, cada card da tela faria 2 consultas extras ao banco.
        Os resultados ficam em `_emprestimos_ativos` e `_baixas_ativas`, que são
        lidos pelas propriedades `emprestimo_ativo` e `baixa_ativa`.
        """
        return self.prefetch_related(
            Prefetch('emprestimos', queryset=Emprestimo.objects.ativos(), to_attr='_emprestimos_ativos'),
            Prefetch('baixas', queryset=Baixa.objects.ativas(), to_attr='_baixas_ativas'),
        )


class Notebook(models.Model):
    class Status(models.TextChoices):
        DISPONIVEL = 'disponivel', 'Disponível'
        EMPRESTADO = 'emprestado', 'Emprestado'
        QUEBRADO = 'quebrado', 'Quebrado'

    numero = models.CharField(max_length=50, unique=True)
    modelo = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DISPONIVEL)
    observacoes = models.TextField(blank=True)
    criado_em = models.DateTimeField(default=timezone.now)

    objects = NotebookQuerySet.as_manager()

    class Meta:
        ordering = ['numero']

    def __str__(self):
        return self.numero

    @property
    def disponivel(self):
        return self.status == self.Status.DISPONIVEL

    @property
    def emprestado(self):
        return self.status == self.Status.EMPRESTADO

    @property
    def quebrado(self):
        return self.status == self.Status.QUEBRADO

    @property
    def emprestimo_ativo(self):
        """O empréstimo em andamento deste notebook (ou None)."""
        if hasattr(self, '_emprestimos_ativos'):  # veio de com_estado_atual()
            return self._emprestimos_ativos[0] if self._emprestimos_ativos else None
        return self.emprestimos.ativos().first()

    @property
    def baixa_ativa(self):
        """A baixa (quebra) ainda não reparada deste notebook (ou None)."""
        if hasattr(self, '_baixas_ativas'):  # veio de com_estado_atual()
            return self._baixas_ativas[0] if self._baixas_ativas else None
        return self.baixas.ativas().first()

    def mudar_status(self, novo_status):
        self.status = novo_status
        self.save(update_fields=['status'])


# =============================================================== Agendamento

class AgendamentoQuerySet(models.QuerySet):
    def confirmados(self):
        return self.filter(status=Agendamento.Status.CONFIRMADO)

    def com_total_retirado(self):
        """Adiciona o campo `retirados` (quantos empréstimos saíram por este agendamento)."""
        return self.annotate(retirados=Count('emprestimos'))


class Agendamento(models.Model):
    class Tipo(models.TextChoices):
        AULA = 'aula', 'Aula'
        TAREFA = 'tarefa', 'Tarefa'
        PROJETO = 'projeto', 'Projeto'
        FORMACAO = 'formacao', 'Formação'
        EVENTO = 'evento', 'Evento'
        OUTRO = 'outro', 'Outro'

    class Status(models.TextChoices):
        CONFIRMADO = 'confirmado', 'Confirmado'
        CANCELADO = 'cancelado', 'Cancelado'

    titulo = models.CharField('título', max_length=150)
    solicitante = models.CharField(max_length=150)
    contato = models.CharField(max_length=150, blank=True, help_text='E-mail, telefone, setor ou turma')
    tipo = models.CharField(max_length=20, choices=Tipo.choices, default=Tipo.AULA)
    data = models.DateField()
    hora_inicio = models.TimeField('início')
    hora_fim = models.TimeField('fim')
    quantidade = models.PositiveIntegerField()
    observacoes = models.TextField('observações', blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CONFIRMADO)
    criado_por = _usuario_opcional()
    criado_em = models.DateTimeField(auto_now_add=True)

    objects = AgendamentoQuerySet.as_manager()

    class Meta:
        ordering = ['data', 'hora_inicio']

    def __str__(self):
        return f'{self.titulo} ({self.data:%d/%m/%Y})'

    @property
    def cancelado(self):
        return self.status == self.Status.CANCELADO

    @property
    def passado(self):
        """True se o horário de fim já passou."""
        agora = timezone.localtime()
        return (self.data, self.hora_fim) < (agora.date(), agora.time())

    @property
    def em_andamento(self):
        agora = timezone.localtime()
        return self.data == agora.date() and self.hora_inicio <= agora.time() < self.hora_fim

    def sobrepoe(self, inicio, fim):
        """True se este agendamento ocupa algum instante entre `inicio` e `fim`."""
        return self.hora_inicio < fim and self.hora_fim > inicio


# =============================================================== Empréstimo

class EmprestimoQuerySet(models.QuerySet):
    def ativos(self):
        """Ainda não devolvidos."""
        return self.filter(devolvido_em__isnull=True)

    def devolvidos(self):
        return self.filter(devolvido_em__isnull=False)

    def atrasados(self):
        return self.ativos().filter(devolucao_prevista__lt=timezone.now())


class Emprestimo(models.Model):
    notebook = models.ForeignKey(Notebook, on_delete=models.CASCADE, related_name='emprestimos')
    pessoa = models.CharField(max_length=150)
    contato = models.CharField(max_length=150, blank=True)
    finalidade = models.CharField(max_length=200, blank=True)
    agendamento = models.ForeignKey(
        Agendamento, on_delete=models.SET_NULL, null=True, blank=True, related_name='emprestimos'
    )
    retirado_em = models.DateTimeField(default=timezone.now)
    devolucao_prevista = models.DateTimeField('devolução prevista', null=True, blank=True)
    devolvido_em = models.DateTimeField(null=True, blank=True)
    observacoes = models.TextField(blank=True)
    registrado_por = _usuario_opcional()   # quem entregou o notebook
    recebido_por = _usuario_opcional()     # quem recebeu de volta

    objects = EmprestimoQuerySet.as_manager()

    class Meta:
        ordering = ['-retirado_em']
        verbose_name = 'empréstimo'

    def __str__(self):
        return f'{self.notebook} → {self.pessoa}'

    @property
    def ativo(self):
        return self.devolvido_em is None

    @property
    def atrasado(self):
        return self.ativo and self.devolucao_prevista is not None and self.devolucao_prevista < timezone.now()


# =============================================================== Baixa

class BaixaQuerySet(models.QuerySet):
    def ativas(self):
        """Ainda não reparadas."""
        return self.filter(resolvido_em__isnull=True)

    def resolvidas(self):
        return self.filter(resolvido_em__isnull=False)


class Baixa(models.Model):
    """Registro de um notebook dado como quebrado (e, depois, do seu reparo)."""

    notebook = models.ForeignKey(Notebook, on_delete=models.CASCADE, related_name='baixas')
    motivo = models.TextField()
    registrado_em = models.DateTimeField(default=timezone.now)
    registrado_por = _usuario_opcional()
    resolvido_em = models.DateTimeField(null=True, blank=True)
    resolvido_por = _usuario_opcional()
    solucao = models.TextField('solução', blank=True)

    objects = BaixaQuerySet.as_manager()

    class Meta:
        ordering = ['-registrado_em']

    def __str__(self):
        return f'Baixa {self.notebook} em {self.registrado_em:%d/%m/%Y}'

    @property
    def ativa(self):
        return self.resolvido_em is None
