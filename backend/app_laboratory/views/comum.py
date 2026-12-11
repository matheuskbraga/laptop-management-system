"""Funções auxiliares compartilhadas pelas views."""
from datetime import date, time

from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme


def voltar_para_origem(request, rota_padrao, *args):
    """Volta para a página de onde a ação partiu.

    Os formulários enviam um campo escondido "next" com o endereço da página atual.
    Por segurança só aceitamos endereços do próprio site; senão vamos para `rota_padrao`.
    """
    destino = request.POST.get('next') or request.GET.get('next')
    if destino and url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}):
        return redirect(destino)
    return redirect(rota_padrao, *args)


def ler_data(texto, padrao=None):
    """'2026-12-01' -> date(2026, 12, 1). Se o texto for inválido, devolve `padrao`."""
    try:
        return date.fromisoformat(texto)
    except (TypeError, ValueError):
        return padrao


def ler_hora(texto):
    """'08:30' -> time(8, 30). Se o texto for inválido, devolve None."""
    try:
        return time.fromisoformat(texto)
    except (TypeError, ValueError):
        return None


def ler_inteiro(texto, padrao):
    try:
        return int(texto)
    except (TypeError, ValueError):
        return padrao
