// Presença visual da Seth na Conversa: um só <video> que troca de clipe conforme o estado.
// O estado vem da máquina que já existe em prototipo.js (sethStatus, chamadoIr); aqui só se escolhe o clipe.
(function () {
  "use strict";
  const BASE = "/assets/seth/";
  // Estado -> clipe. Estado desconhecido cai em repouso.
  const CLIPE = {
    ocioso: "repouso", pronta: "repouso", ouvindo: "repouso", desligado: "repouso", repouso: "repouso",
    abrindo: "acordando",
    pensando: "trabalhando", consultando: "trabalhando", transcrevendo: "trabalhando", criando: "trabalhando",
    falando: "falando",
    interrompida: "atenta", parando: "atenta",
    celebrar: "inteira",
    acordando: "acordando", trabalhando: "trabalhando", atenta: "atenta", inteira: "inteira", // nome do clipe tambem vale
  };
  const UMA_VEZ = {acordando: true, inteira: true}; // tocam uma vez e voltam ao repouso
  const registro = [];
  let atual = "";

  function elementos() {
    return {moldura: document.getElementById("seth-avatar"), video: document.getElementById("seth-avatar-video")};
  }
  function reduzido() {
    return typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }
  function tocar(clipe, nome) {
    const {moldura, video} = elementos();
    if (!video || video.hidden) return;
    atual = clipe;
    video.loop = !UMA_VEZ[clipe];
    video.src = BASE + clipe + ".mp4";
    if (moldura) moldura.setAttribute("aria-label", "Seth: " + nome);
    if (reduzido()) { video.pause(); return; } // quadro parado, sem tocar
    const p = video.play();
    if (p && p.catch) p.catch(() => {});
  }
  function estado(nome) {
    const chave = String(nome || "").toLowerCase();
    const clipe = CLIPE[chave] || "repouso";
    registro.push({estado: chave, t: Date.now()});
    if (registro.length > 200) registro.shift();
    // Mesmo clipe em loop não reinicia; clipe de uma vez toca de novo a cada pedido.
    if (clipe === atual && !UMA_VEZ[clipe]) return;
    tocar(clipe, chave || "repouso");
  }
  function celebrar() { estado("celebrar"); }

  function iniciar() {
    const {video} = elementos();
    if (!video) return;
    video.addEventListener("ended", () => { if (UMA_VEZ[atual]) tocar("repouso", "repouso"); });
    video.addEventListener("error", () => { video.hidden = true; }); // falha do vídeo não quebra a conversa
    tocar("repouso", "repouso");
  }
  window.sethAvatar = {estado, celebrar, registro};
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar); else iniciar();
})();
