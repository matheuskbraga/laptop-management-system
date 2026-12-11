/* Gráficos (Chart.js, carregado em vendor/) com o visual do design system.

   Os dados vêm do Django pelo filtro json_script:
       {{ graficos|json_script:"dados-relatorio" }}
   e cada <canvas data-grafico="tipo" data-serie="chave"> diz o que desenhar.

   Tipos:
       linha-ink   linha creme com área âmbar sobre card escuro (ponto mais alto destacado)
       barras      barras finas stone-800, a maior em âmbar                                  */
import { $, $$ } from './utils.js';

const graficos = [];

function lerDados(id) {
    const el = document.getElementById(id);
    return el ? JSON.parse(el.textContent) : null;
}

/* Lê "evolucao.em_uso" dentro de { evolucao: { em_uso: [...] } } */
function pegar(objeto, caminho) {
    return caminho.split('.').reduce((o, chave) => (o ? o[chave] : undefined), objeto);
}

function indiceDoMaior(valores) {
    let maior = 0;
    valores.forEach((v, i) => { if (v > valores[maior]) maior = i; });
    return maior;
}

const TOOLTIP = {
    backgroundColor: '#1c1917', titleColor: '#fff', bodyColor: '#e7e5e4',
    displayColors: false, padding: 10, cornerRadius: 10,
};

function linhaInk(canvas, rotulos, valores, unidade) {
    const maior = indiceDoMaior(valores);
    const poucos = valores.length <= 31;
    return new window.Chart(canvas, {
        type: 'line',
        data: {
            labels: rotulos,
            datasets: [{
                data: valores, tension: 0.38, fill: true, borderWidth: 2,
                borderColor: '#fef3c7', backgroundColor: 'rgba(251,191,36,.15)',
                pointRadius: valores.map((_, i) => (poucos || i === maior ? 4 : 0)),
                pointHoverRadius: 6, pointBorderWidth: 2, pointBorderColor: '#f59e0b',
                pointBackgroundColor: valores.map((_, i) => (i === maior ? '#f59e0b' : '#e7e5e4')),
            }],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            interaction: { mode: 'index', intersect: false },
            scales: {
                x: { ticks: { color: '#e7e5e4', font: { weight: '500' }, maxRotation: 0, autoSkipPadding: 12 }, grid: { color: 'rgba(231,229,228,.08)' } },
                y: { ticks: { color: '#e7e5e4', font: { weight: '500' }, precision: 0 }, grid: { color: 'rgba(231,229,228,.08)' }, beginAtZero: true },
            },
            plugins: {
                legend: { display: false },
                tooltip: { ...TOOLTIP, callbacks: { label: (c) => ` ${c.parsed.y} ${unidade}` } },
            },
        },
    });
}

function barras(canvas, rotulos, valores, unidade) {
    const maior = indiceDoMaior(valores);
    return new window.Chart(canvas, {
        type: 'bar',
        data: {
            labels: rotulos,
            datasets: [{
                data: valores,
                backgroundColor: valores.map((v, i) => (i === maior && v > 0 ? '#f59e0b' : '#44403c')),
                hoverBackgroundColor: valores.map((v, i) => (i === maior && v > 0 ? '#d97706' : '#1c1917')),
                borderRadius: 4, borderSkipped: 'start', maxBarThickness: 28, categoryPercentage: 0.7,
            }],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            scales: {
                x: { ticks: { color: '#57534e', font: { weight: '500' } }, grid: { display: false }, border: { color: '#d6d3d1' } },
                y: { ticks: { color: '#78716c', precision: 0 }, grid: { color: '#f5f5f4' }, border: { display: false }, beginAtZero: true },
            },
            plugins: {
                legend: { display: false },
                tooltip: { ...TOOLTIP, callbacks: { label: (c) => ` ${c.parsed.y} ${unidade}` } },
            },
        },
    });
}

export function iniciarGraficos() {
    const canvases = $$('canvas[data-grafico]');
    if (!canvases.length || !window.Chart) return;

    window.Chart.defaults.font.family = "Inter, ui-sans-serif, system-ui, sans-serif";

    canvases.forEach((canvas) => {
        const dados = lerDados(canvas.dataset.fonte);
        if (!dados) return;
        const rotulos = pegar(dados, canvas.dataset.rotulos) || [];
        const valores = pegar(dados, canvas.dataset.serie) || [];
        const unidade = canvas.dataset.unidade || '';
        const desenhar = canvas.dataset.grafico === 'barras' ? barras : linhaInk;
        graficos.push(desenhar(canvas, rotulos, valores, unidade));
    });

    // Ajusta o tamanho na hora de imprimir / salvar em PDF
    window.addEventListener('beforeprint', () => graficos.forEach((g) => g.resize()));
    window.addEventListener('afterprint', () => graficos.forEach((g) => g.resize()));
}

/* Botões do relatório: "Imprimir / PDF" e "Copiar texto" dos destaques */
export function iniciarImpressao() {
    $$('[data-imprimir]').forEach((b) => b.addEventListener('click', () => window.print()));

    // <button data-copiar="#lista-destaques"> copia o texto (uma frase por linha) para colar no slide
    $$('[data-copiar]').forEach((botao) => botao.addEventListener('click', async () => {
        const alvo = $(botao.dataset.copiar);
        const texto = $$('li', alvo).map((li) => '• ' + li.innerText.trim()).join('\n');
        const rotulo = $('[data-copiar-texto]', botao);
        try {
            await navigator.clipboard.writeText(texto);
            rotulo.textContent = 'Copiado!';
        } catch (e) {
            rotulo.textContent = 'Não foi possível copiar';
        }
        setTimeout(() => { rotulo.textContent = 'Copiar texto'; }, 2000);
    }));
}
