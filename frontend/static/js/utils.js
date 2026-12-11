/* Funções pequenas usadas pelos outros módulos. */

/** true se o usuário pediu ao sistema operacional para reduzir animações. */
export const reduzirMovimento = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Atalho para querySelector: $('.classe') ou $('.classe', elementoPai). */
export const $ = (seletor, pai = document) => pai.querySelector(seletor);

/** Atalho para querySelectorAll, já devolvendo um Array. */
export const $$ = (seletor, pai = document) => Array.from(pai.querySelectorAll(seletor));

/** Salva uma preferência no navegador (ignora se o navegador bloquear). */
export function guardar(chave, valor) {
    try { localStorage.setItem(chave, valor); } catch (e) { /* sem armazenamento */ }
}

/** Lê uma preferência salva com guardar(). */
export function ler(chave) {
    try { return localStorage.getItem(chave); } catch (e) { return null; }
}
