"""
Formulários: validam o que o usuário digitou antes de qualquer coisa ir para o banco.

Cada formulário define os campos, os textos (labels/placeholders) e as regras
de validação ("clean_*"). Se algo estiver errado, o erro aparece embaixo do
campo na tela e nada é salvo.
"""
from django import forms
from django.utils import timezone

from .models import Agendamento, Emprestimo, Notebook
from .servicos.agenda import capacidade_livre

FORMATO_DATA_HORA = '%Y-%m-%dT%H:%M'   # formato do <input type="datetime-local">
MAXIMO_POR_LOTE = 200
CLASSE_DOS_CAMPOS = 'campo-input'      # definida em templates/componentes/estilos.html


class VisualDoDesignSystem:
    """Aplica a classe visual do design system a todos os campos do formulário.

    Checkboxes ficam de fora: são desenhados à mão no template (ex.: seletor de notebooks).
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            if not isinstance(campo.widget, (forms.CheckboxInput, forms.CheckboxSelectMultiple)):
                campo.widget.attrs.setdefault('class', CLASSE_DOS_CAMPOS)


class NotebookForm(VisualDoDesignSystem, forms.ModelForm):
    """Cadastro/edição de um notebook."""

    class Meta:
        model = Notebook
        fields = ['numero', 'modelo', 'observacoes']
        labels = {'numero': 'Número / identificação', 'modelo': 'Modelo', 'observacoes': 'Observações'}
        widgets = {
            'numero': forms.TextInput(attrs={'placeholder': 'Ex.: NB-01', 'autofocus': True}),
            'modelo': forms.TextInput(attrs={'placeholder': 'Ex.: Dell Latitude 3420'}),
            'observacoes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Carregador, etiqueta, detalhes...'}),
        }


class NotebookLoteForm(VisualDoDesignSystem, forms.Form):
    """Cadastro de vários notebooks de uma vez: prefixo + intervalo (ex.: NB-01 até NB-30)."""

    prefixo = forms.CharField(max_length=40, initial='NB-', required=False)
    inicio = forms.IntegerField(min_value=0, initial=1, label='De')
    fim = forms.IntegerField(min_value=0, initial=10, label='Até')
    digitos = forms.IntegerField(min_value=1, max_value=6, initial=2, label='Dígitos')
    modelo = forms.CharField(max_length=100, required=False)

    def clean(self):
        dados = super().clean()
        inicio, fim = dados.get('inicio'), dados.get('fim')
        if inicio is None or fim is None:
            return dados
        if fim < inicio:
            raise forms.ValidationError('O número final deve ser maior ou igual ao inicial.')
        if fim - inicio >= MAXIMO_POR_LOTE:
            raise forms.ValidationError(f'Cadastre no máximo {MAXIMO_POR_LOTE} notebooks por vez.')
        return dados

    def numeros(self):
        """Lista de identificações geradas. Ex.: prefixo 'NB-', 1 a 3, 2 dígitos -> NB-01, NB-02, NB-03."""
        d = self.cleaned_data
        return [f"{d['prefixo']}{n:0{d['digitos']}d}" for n in range(d['inicio'], d['fim'] + 1)]


class EmprestimoForm(VisualDoDesignSystem, forms.ModelForm):
    """Saída de um ou mais notebooks para a mesma pessoa."""

    notebooks = forms.ModelMultipleChoiceField(
        queryset=Notebook.objects.disponiveis(),   # só aceita notebooks disponíveis
        widget=forms.CheckboxSelectMultiple,
        error_messages={'required': 'Selecione pelo menos um notebook.'},
    )

    class Meta:
        model = Emprestimo
        fields = ['pessoa', 'contato', 'finalidade', 'devolucao_prevista', 'agendamento', 'observacoes']
        labels = {
            'pessoa': 'Quem está retirando',
            'contato': 'Contato / setor / turma',
            'finalidade': 'Finalidade',
            'devolucao_prevista': 'Devolução prevista',
            'agendamento': 'Vincular a um agendamento',
            'observacoes': 'Observações',
        }
        widgets = {
            'pessoa': forms.TextInput(attrs={'placeholder': 'Nome completo', 'autofocus': True}),
            'contato': forms.TextInput(attrs={'placeholder': 'Opcional'}),
            'finalidade': forms.TextInput(attrs={'placeholder': 'Ex.: aula de robótica'}),
            'devolucao_prevista': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format=FORMATO_DATA_HORA),
            'observacoes': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Opcional'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Só oferece agendamentos confirmados de hoje em diante
        campo = self.fields['agendamento']
        campo.queryset = Agendamento.objects.confirmados().filter(data__gte=timezone.localdate())
        campo.required = False
        campo.empty_label = '— Nenhum —'

    def clean_devolucao_prevista(self):
        valor = self.cleaned_data.get('devolucao_prevista')
        if valor and valor < timezone.now():
            raise forms.ValidationError('A devolução prevista precisa estar no futuro.')
        return valor

    def dados_do_emprestimo(self):
        """Campos que vão para cada Emprestimo (tudo menos a lista de notebooks)."""
        return {campo: valor for campo, valor in self.cleaned_data.items() if campo != 'notebooks'}


class AgendamentoForm(VisualDoDesignSystem, forms.ModelForm):
    """Reserva de notebooks. Bloqueia se não houver notebooks suficientes no horário."""

    class Meta:
        model = Agendamento
        fields = [
            'titulo', 'tipo', 'solicitante', 'contato', 'data',
            'hora_inicio', 'hora_fim', 'quantidade', 'observacoes',
        ]
        labels = {'titulo': 'Título', 'quantidade': 'Quantidade de notebooks'}
        widgets = {
            'titulo': forms.TextInput(attrs={'placeholder': 'Ex.: Formação de professores', 'autofocus': True}),
            'solicitante': forms.TextInput(attrs={'placeholder': 'Quem está pedindo'}),
            'contato': forms.TextInput(attrs={'placeholder': 'Opcional'}),
            'data': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'hora_inicio': forms.TimeInput(attrs={'type': 'time'}, format='%H:%M'),
            'hora_fim': forms.TimeInput(attrs={'type': 'time'}, format='%H:%M'),
            'quantidade': forms.NumberInput(attrs={'min': 1}),
            'observacoes': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Sala, softwares necessários, etc.'}),
        }

    def clean_quantidade(self):
        quantidade = self.cleaned_data['quantidade']
        if quantidade < 1:
            raise forms.ValidationError('Informe pelo menos 1 notebook.')
        return quantidade

    def clean(self):
        dados = super().clean()
        dia = dados.get('data')
        inicio = dados.get('hora_inicio')
        fim = dados.get('hora_fim')
        quantidade = dados.get('quantidade')

        # Se algum campo já deu erro, as regras abaixo não fazem sentido
        if not all([dia, inicio, fim, quantidade]):
            return dados

        editando = self.instance.pk is not None

        if fim <= inicio:
            self.add_error('hora_fim', 'O horário final deve ser depois do inicial.')
        elif not editando and dia < timezone.localdate():
            self.add_error('data', 'Não é possível agendar em uma data que já passou.')
        else:
            livres = capacidade_livre(dia, inicio, fim, ignorar=self.instance if editando else None)
            if quantidade > livres:
                self.add_error(
                    'quantidade',
                    f'Só há {livres} notebook(s) livre(s) nesse horário, considerando os outros agendamentos.',
                )
        return dados


class BaixaForm(VisualDoDesignSystem, forms.Form):
    """Marcar notebook como quebrado. Pede a senha de quem está logado como autorização."""

    motivo = forms.CharField(widget=forms.Textarea(attrs={'rows': 3}), max_length=1000)
    senha = forms.CharField(widget=forms.PasswordInput, label='Sua senha')

    def __init__(self, *args, usuario=None, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)

    def clean_senha(self):
        senha = self.cleaned_data['senha']
        if not self.usuario or not self.usuario.check_password(senha):
            raise forms.ValidationError('Senha incorreta. A baixa não foi autorizada.')
        return senha

    def erros_em_texto(self):
        return ' '.join(erro for lista in self.errors.values() for erro in lista)
