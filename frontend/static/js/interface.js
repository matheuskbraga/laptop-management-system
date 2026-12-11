/* Comportamentos presentes em todas as páginas:
   ícones, menu do celular, relógio, avisos (toasts), janelas (modais) e confirmações. */
import { $, $$ } from './utils.js';

/* ------------------------------------------------ ícones Lucide
   Os templates escrevem <i data-lucide="laptop">; aqui viram <svg>.
   Chame de novo depois de inserir HTML com ícones via JavaScript. */
export function desenharIcones() {
    if (window.lucide) window.lucide.createIcons();
}

/* ------------------------------------------------ menu lateral no celular */
export function iniciarMenu() {
    const menu = $('#sidebar');
    const fundo = $('#sidebar-fundo');
    if (!menu) return;

    // a animação só liga depois do carregamento, para o menu não "deslizar" ao abrir a página
    setTimeout(() => menu.classList.add('transition-transform', 'duration-300'), 300);

    function abrir(sim) {
        menu.classList.toggle('-translate-x-[120%]', !sim);
        fundo?.classList.toggle('hidden', !sim);
    }
    $$('[data-menu]').forEach((b) => b.addEventListener('click', () => abrir(true)));
    fundo?.addEventListener('click', () => abrir(false));
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') abrir(false); });
}

/* ------------------------------------------------ relógio do cabeçalho */
export function iniciarRelogio() {
    const relogio = $('#relogio');
    if (!relogio) return;

    const hora = $('[data-hora]', relogio);
    const data = $('[data-data]', relogio);
    const formato = new Intl.DateTimeFormat('pt-BR', { weekday: 'short', day: '2-digit', month: 'short' });

    function atualizar() {
        const agora = new Date();
        hora.textContent = agora.toLocaleTimeString('pt-BR');
        data.textContent = formato.format(agora).replace(/\./g, '');
    }
    atualizar();
    setInterval(atualizar, 1000);
}

/* ------------------------------------------------ avisos no canto da tela (mensagens do Django) */
export function iniciarToasts() {
    const TEMPO_NA_TELA = 6000;

    $$('.toast').forEach((toast, i) => {
        toast.style.animationDelay = `${i * 120}ms`;
        const fechar = () => {
            toast.classList.add('saindo');
            setTimeout(() => toast.remove(), 350);
        };
        $('[data-fechar]', toast)?.addEventListener('click', fechar);
        setTimeout(fechar, TEMPO_NA_TELA + i * 120);
    });
}

/* ------------------------------------------------ janelas (modais) de baixa e reparo
   Um botão assim:
       <button data-modal="#modal-baixa" data-action="/notebooks/5/baixa/" data-numero="NB-05">
   abre o <dialog id="modal-baixa">, troca o endereço do formulário para data-action
   e escreve "NB-05" em todo elemento com data-fill="numero" dentro da janela.
   Usa delegação de eventos, então funciona também em botões criados depois. */
export function iniciarModais() {
    document.addEventListener('click', (e) => {
        const botao = e.target.closest('[data-modal]');
        if (!botao) return;
        e.preventDefault();

        const janela = $(botao.dataset.modal);
        if (!janela) return;
        const form = $('form', janela);
        form?.reset();
        if (form && botao.dataset.action) form.action = botao.dataset.action;

        $$('[data-fill]', janela).forEach((alvo) => {
            const valor = botao.dataset[alvo.dataset.fill];
            if (valor !== undefined) alvo.textContent = valor;
        });

        janela.showModal();
        $('textarea, input:not([type=hidden])', janela)?.focus();
    });

    $$('dialog').forEach((janela) => {
        // clicar no fundo (fora da caixa) fecha
        janela.addEventListener('click', (e) => { if (e.target === janela) janela.close(); });
        $$('[data-fechar]', janela).forEach((b) => b.addEventListener('click', () => janela.close()));
    });
}

/* ------------------------------------------------ "Tem certeza?" antes de enviar
   <form data-confirmar="Remover NB-05?"> só é enviado depois de confirmar na janela #modal-confirmar. */
export function iniciarConfirmacoes() {
    const janela = $('#modal-confirmar');
    if (!janela) return;

    let pendente = null;
    document.addEventListener('submit', (e) => {
        const form = e.target.closest('form[data-confirmar]');
        if (!form || form.dataset.confirmado) return;
        e.preventDefault();
        pendente = form;
        $('[data-fill="texto"]', janela).textContent = form.dataset.confirmar;
        janela.showModal();
    });

    $('[data-ok]', janela).addEventListener('click', () => {
        if (!pendente) return;
        pendente.dataset.confirmado = '1';
        janela.close();
        pendente.requestSubmit ? pendente.requestSubmit() : pendente.submit();
    });
}

/* ------------------------------------------------ mostrar/ocultar senha (login e modal de baixa) */
export function iniciarVerSenha() {
    $$('[data-ver-senha]').forEach((botao) => {
        const campo = $(botao.dataset.verSenha);
        botao.addEventListener('click', () => {
            campo.type = campo.type === 'password' ? 'text' : 'password';
        });
    });
}
