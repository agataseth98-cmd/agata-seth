// Pendências (16/12/2026): faixa fixa com as perguntas abertas ao Humano e a contagem do resto. Só leitura: lê GET /api/pendencias
// a cada 30 s e nunca envia nada (a resposta do Humano vale só no chat do Claude Code). Só createElement e textContent: o texto é dado.
(function () {
  "use strict";
  const INTERVALO_MS = 30000;
  let dispensadoAte = 0;
  const faixa = document.createElement("aside");
  faixa.className = "pendencias-faixa";
  faixa.hidden = true;
  faixa.setAttribute("role", "status");
  faixa.setAttribute("aria-live", "polite");
  document.body.appendChild(faixa);

  let rastro = [];

  function desenhar(itens) {
    const perguntas = itens.filter((x) => x.tipo === "pergunta" || x.tipo === "decisao" || x.tipo === "assinatura"); // o que so o Humano decide
    const resto = itens.length - perguntas.length;
    if (!itens.length || Date.now() < dispensadoAte) { faixa.hidden = true; return; }
    faixa.replaceChildren();
    const titulo = document.createElement("strong");
    titulo.textContent = perguntas.length
      ? perguntas.length + " assinatura(s), decisao(oes) ou pergunta(s) para o Humano"
      : resto + " pendência(s) do sistema";
    faixa.appendChild(titulo);
    if (perguntas.length) {
      const ul = document.createElement("ul");
      perguntas.slice(0, 3).forEach((p) => { const li = document.createElement("li"); li.textContent = p.texto; ul.appendChild(li); });
      faixa.appendChild(ul);
      const nota = document.createElement("div");
      nota.textContent = "Responda no chat do Claude Code. " + (resto ? "Mais " + resto + " pendência(s) do sistema." : "");
      faixa.appendChild(nota);
    }
    if (rastro.length) {
      const det = document.createElement("details");
      const sum = document.createElement("summary");
      sum.textContent = "Rastro: " + rastro.length + " registros recentes (decisões, falhas, votos, acordares, assinaturas)";
      det.appendChild(sum);
      const lista = document.createElement("ul");
      rastro.slice(0, 12).forEach((x) => { const li = document.createElement("li"); li.textContent = "(" + x.n + ") " + x.autor + ": " + x.texto; lista.appendChild(li); });
      det.appendChild(lista);
      faixa.appendChild(det);
    }
    const fechar = document.createElement("button");
    fechar.type = "button";
    fechar.textContent = "Dispensar por 10 min";
    fechar.addEventListener("click", () => { dispensadoAte = Date.now() + 600000; faixa.hidden = true; });
    faixa.appendChild(fechar);
    faixa.hidden = false;
  }

  async function atualizar() {
    try {
      const r = await fetch("/api/pendencias", { cache: "no-store" });
      if (!r.ok) throw new Error("status " + r.status);
      try { const q = await fetch("/api/rastro", { cache: "no-store" }); rastro = q.ok ? (await q.json()).itens || [] : []; } catch (e) { rastro = []; }
      desenhar((await r.json()).itens || []);
    } catch (erro) {
      faixa.hidden = true; // sem dado não mostra nada: faixa antiga seria pior que nenhuma
    }
  }
  atualizar();
  setInterval(atualizar, INTERVALO_MS);
})();
