"""Tags usadas nos templates: {% load notelab %}

    {% icon 'laptop' %}                    ícone Lucide (h-4 w-4 por padrão)
    {% icon 'laptop' 'h-5 w-5' %}          ícone com outras classes
    {% estilo_notebook nb as e %}          cores/ícone/rótulo do status de um notebook
    {% estilo_tipo ag.tipo as t %}         cores/ícone do tipo de agendamento
    {{ valor|porcento:total }}             42 (inteiro de 0 a 100)

Os ícones são do Lucide (frontend/static/vendor/lucide-*.js): a tag gera
<i data-lucide="nome"> e o JavaScript troca pelo <svg> quando a página carrega.
Nomes disponíveis: https://lucide.dev/icons
"""
from django import template
from django.utils.html import format_html

register = template.Library()


@register.simple_tag
def icon(nome, classe='h-4 w-4'):
    return format_html('<i data-lucide="{}" class="{}" aria-hidden="true"></i>', nome, classe)


# ------------------------------------------------------------------ status do notebook
# Mesma família de tons do design system: tile -100/-600, pill -100/-700, anel -200.
ESTILOS_DE_STATUS = {
    'disponivel': {'rotulo': 'Disponível', 'pill': 'bg-emerald-100 text-emerald-700',
                   'tile': 'bg-emerald-100 text-emerald-600', 'anel': 'ring-stone-200', 'icone': 'laptop'},
    'emprestado': {'rotulo': 'Emprestado', 'pill': 'bg-blue-100 text-blue-700',
                   'tile': 'bg-blue-100 text-blue-600', 'anel': 'ring-stone-200', 'icone': 'arrow-left-right'},
    'atrasado':   {'rotulo': 'Atrasado', 'pill': 'bg-orange-100 text-orange-700',
                   'tile': 'bg-orange-100 text-orange-600', 'anel': 'ring-orange-200', 'icone': 'clock-alert'},
    'quebrado':   {'rotulo': 'Quebrado', 'pill': 'bg-red-100 text-red-700',
                   'tile': 'bg-red-100 text-red-600', 'anel': 'ring-red-200', 'icone': 'triangle-alert'},
}


@register.simple_tag
def estilo_notebook(nb):
    """Escolhe o estilo pelo status; um empréstimo vencido vira 'atrasado'."""
    emprestimo = nb.emprestimo_ativo if nb.emprestado else None
    chave = 'atrasado' if emprestimo and emprestimo.atrasado else nb.status
    return ESTILOS_DE_STATUS.get(chave, ESTILOS_DE_STATUS['disponivel'])


# ------------------------------------------------------------------ tipo de agendamento
ESTILOS_DE_TIPO = {
    'aula':     {'tile': 'bg-blue-100 text-blue-600', 'chip': 'bg-blue-50 text-blue-700', 'icone': 'graduation-cap'},
    'tarefa':   {'tile': 'bg-teal-100 text-teal-600', 'chip': 'bg-teal-50 text-teal-700', 'icone': 'clipboard-list'},
    'projeto':  {'tile': 'bg-purple-100 text-purple-600', 'chip': 'bg-purple-50 text-purple-700', 'icone': 'flask-conical'},
    'formacao': {'tile': 'bg-orange-100 text-orange-600', 'chip': 'bg-orange-50 text-orange-700', 'icone': 'presentation'},
    'evento':   {'tile': 'bg-rose-100 text-rose-600', 'chip': 'bg-rose-50 text-rose-700', 'icone': 'party-popper'},
    'outro':    {'tile': 'bg-stone-200 text-stone-700', 'chip': 'bg-stone-100 text-stone-700', 'icone': 'calendar-days'},
}


@register.simple_tag
def estilo_tipo(tipo):
    return ESTILOS_DE_TIPO.get(tipo, ESTILOS_DE_TIPO['outro'])


# ------------------------------------------------------------------ números
@register.filter
def porcento(parte, total):
    """{{ 3|porcento:12 }} -> 25. Nunca passa de 100 nem quebra com total zero."""
    try:
        parte, total = float(parte), float(total)
    except (TypeError, ValueError):
        return 0
    if total <= 0:
        return 0
    return max(0, min(100, round(100 * parte / total)))
