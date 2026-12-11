/* Ponto de entrada do JavaScript (carregado em base.html com type="module").

   Tailwind, Lucide e Chart.js são scripts comuns carregados antes (pasta vendor/)
   e ficam disponíveis como window.tailwind, window.lucide e window.Chart.

   Cada função abaixo procura os elementos dela na página; se não encontrar,
   simplesmente não faz nada. Por isso dá para chamar todas em todas as páginas. */
import { iniciarDisponibilidade } from './agenda.js';
import { iniciarGraficos, iniciarImpressao } from './graficos.js';
import {
    desenharIcones, iniciarConfirmacoes, iniciarMenu, iniciarModais,
    iniciarRelogio, iniciarToasts, iniciarVerSenha,
} from './interface.js';
import { iniciarListaNotebooks, iniciarSeletorDeNotebooks } from './notebooks.js';

// Todas as páginas
desenharIcones();
iniciarMenu();
iniciarRelogio();
iniciarToasts();
iniciarModais();
iniciarConfirmacoes();
iniciarVerSenha();

// Páginas específicas
iniciarListaNotebooks();      // notebooks
iniciarSeletorDeNotebooks();  // novo empréstimo
iniciarDisponibilidade();     // formulário da agenda
iniciarGraficos();            // painel e relatório
iniciarImpressao();           // relatório
