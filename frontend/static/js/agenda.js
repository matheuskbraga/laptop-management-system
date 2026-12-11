/* Formulário de agendamento: mostra ao vivo quantos notebooks estão livres
   no dia/horário escolhido, consultando o backend em /agenda/disponibilidade/. */
import { $ } from './utils.js';

const CORES = {
    neutro: 'bg-stone-50 ring-stone-200',
    ok: 'bg-emerald-50 ring-emerald-200',
    ruim: 'bg-red-50 ring-red-200',
};

export function iniciarDisponibilidade() {
    // <div id="disp-box" data-url="/agenda/disponibilidade/" data-excluir="ID ao editar">
    const caixa = $('#disp-box');
    if (!caixa) return;

    const form = caixa.closest('form');
    const campo = (nome) => $(`[name=${nome}]`, form);
    const numero = $('[data-numero]', caixa);
    const texto = $('[data-texto]', caixa);
    const conflitos = $('[data-conflitos]', caixa);
    const barra = $('[data-barra]', caixa);
    let espera;

    function pintar(estado) {
        caixa.className = caixa.className.replace(/bg-\w+-50 ring-\w+-200/g, '').trim() + ' ' + CORES[estado];
    }

    function mostrarErro() {
        pintar('neutro');
        numero.textContent = '—';
        texto.textContent = 'Confira o horário (o fim precisa ser depois do início).';
        conflitos.textContent = '';
        barra.style.width = '0%';
    }

    function mostrarResultado(r) {
        // r = { frota: 30, livres: 12, conflitos: [{titulo, inicio, fim, quantidade}, ...] }
        const pedido = parseInt(campo('quantidade').value, 10) || 0;
        const falta = pedido > r.livres;

        pintar(falta ? 'ruim' : 'ok');
        numero.textContent = r.livres;
        texto.textContent = falta
            ? `Faltam ${pedido - r.livres} notebook(s) para esse horário.`
            : `livre(s) de ${r.frota} em funcionamento nesse horário.`;
        conflitos.textContent = r.conflitos.length
            ? 'Já reservado: ' + r.conflitos.map((c) => `${c.titulo} (${c.inicio}–${c.fim}, ${c.quantidade} un.)`).join(' · ')
            : 'Nenhuma outra reserva nesse horário.';
        barra.className = 'block h-full rounded-full bg-gradient-to-r ' + (falta ? 'from-rose-400 to-red-500' : 'from-emerald-400 to-green-500');
        barra.style.width = r.frota ? `${Math.min(100, (pedido / r.frota) * 100)}%` : '0%';
    }

    async function consultar() {
        const parametros = new URLSearchParams({
            data: campo('data').value,
            inicio: campo('hora_inicio').value,
            fim: campo('hora_fim').value,
            excluir: caixa.dataset.excluir || '',
        });
        if (!parametros.get('data') || !parametros.get('inicio') || !parametros.get('fim')) return;

        try {
            const resposta = await fetch(`${caixa.dataset.url}?${parametros}`);
            if (resposta.ok) mostrarResultado(await resposta.json());
            else mostrarErro();
        } catch (e) { /* sem conexão: mantém o texto atual */ }
    }

    // Espera o usuário parar de digitar por 250 ms antes de consultar
    ['data', 'hora_inicio', 'hora_fim', 'quantidade'].forEach((nome) => {
        campo(nome)?.addEventListener('input', () => {
            clearTimeout(espera);
            espera = setTimeout(consultar, 250);
        });
    });
    consultar();
}
