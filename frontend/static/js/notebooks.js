/* Telas de notebooks: lista (grade/lista + busca instantânea) e
   seletor de notebooks do formulário de empréstimo. */
import { $, $$, guardar, ler } from './utils.js';

/* ------------------------------------------------ lista de notebooks (notebooks/lista.html)
   O servidor desenha cada notebook duas vezes: como card ([data-vista-conteudo="grade"])
   e como linha ([data-vista-conteudo="lista"]). Aqui só escolhemos qual bloco aparece. */
export function iniciarListaNotebooks() {
    const blocos = $$('[data-vista-conteudo]');
    if (!blocos.length) return;

    const botoes = $$('[data-vista]');
    const ATIVO = ['bg-white', 'text-stone-900', 'shadow-sm'];

    function aplicar(vista) {
        blocos.forEach((b) => b.classList.toggle('hidden', b.dataset.vistaConteudo !== vista));
        botoes.forEach((b) => ATIVO.forEach((c) => b.classList.toggle(c, b.dataset.vista === vista)));
    }
    aplicar(ler('nb-vista') || 'grade');
    botoes.forEach((b) => b.addEventListener('click', () => {
        aplicar(b.dataset.vista);
        guardar('nb-vista', b.dataset.vista);
    }));

    // Filtro instantâneo enquanto digita (Enter ainda faz a busca completa no servidor).
    // Cada item tem data-busca="nb-05 dell latitude ana souza".
    const busca = $('#busca-notebooks');
    const vazio = $('#filtro-vazio');
    busca?.addEventListener('input', () => {
        const termo = busca.value.trim().toLowerCase();
        let visiveis = 0;
        $$('[data-busca]').forEach((item) => {
            const combina = !termo || item.dataset.busca.includes(termo);
            item.classList.toggle('hidden', !combina);
            if (combina) visiveis++;
        });
        vazio?.classList.toggle('hidden', visiveis > 0);
    });
}

/* ------------------------------------------------ seletor de notebooks (emprestimos/formulario.html) */
export function iniciarSeletorDeNotebooks() {
    const seletor = $('#picker');
    if (!seletor) return;

    const caixas = $$('input[type=checkbox]', seletor);
    const meta = parseInt(seletor.dataset.meta, 10) || 0;   // quantidade reservada (agendamento)

    function atualizar() {
        const marcados = caixas.filter((c) => c.checked).map((c) => c.dataset.numero);
        const n = marcados.length;
        $('#contador').textContent = `${n} selecionado${n === 1 ? '' : 's'}`;
        $('#resumo-n').textContent = n;
        $('#resumo-lista').textContent = n ? marcados.join(' · ') : 'Nenhum notebook escolhido.';
        const barra = $('#resumo-barra');
        if (barra) barra.style.width = `${Math.min(100, (n / (meta || caixas.length || 1)) * 100)}%`;
    }
    caixas.forEach((c) => c.addEventListener('change', atualizar));

    // Botões "Todos" e "Limpar" (só afetam os notebooks visíveis no filtro)
    $$('[data-selecionar]').forEach((botao) => botao.addEventListener('click', () => {
        const marcar = botao.dataset.selecionar === 'todos';
        caixas.forEach((c) => { if (!c.closest('label').classList.contains('hidden')) c.checked = marcar; });
        atualizar();
    }));

    // Campo "Filtrar…"
    const filtro = $('#picker-filtro');
    filtro?.addEventListener('input', () => {
        const termo = filtro.value.trim().toLowerCase();
        $$('label', seletor).forEach((chip) => {
            chip.classList.toggle('hidden', !!termo && !chip.textContent.toLowerCase().includes(termo));
        });
    });

    atualizar();
}
