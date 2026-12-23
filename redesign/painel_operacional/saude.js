// Página Início (B4-B7 de redesign/inovacao/BOOT-HOME-SAUDE-SPEC.md): lê /api/inicio, só leitura. Só createElement e textContent: o texto é dado.
(function () {
  "use strict";
  const ROTULO = {funciona: "funciona", responde: "só responde", quebrado: "quebrado", "nao medido": "não medido"};
  const TITULO = {saudavel: "Saudável", atencao: "Atenção", quebrado: "Quebrado"};
  const byId = (id) => document.getElementById(id);
  const mk = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
  const velho = (hora) => (Date.now() - Date.parse(hora)) > 86400000;
  async function carregarSaude() {
    const v = byId("saude-veredito"); if (!v) return;
    let d;
    try { const r = await fetch("/api/inicio", {headers: {Accept: "application/json"}}); d = await r.json(); }
    catch (e) { d = {state: "erro"}; }
    if (d.state !== "ok") {
      v.dataset.v = "sem_leitura"; byId("saude-titulo").textContent = "Não medido";
      byId("saude-contagem").textContent = d.motivo || "Não foi possível ler agora."; byId("saude-hora").textContent = ""; return;
    }
    const c = d.contagem;
    v.dataset.v = d.veredito; byId("saude-titulo").textContent = TITULO[d.veredito];
    byId("saude-contagem").textContent = `${c.funciona} funcionam · ${c.responde} só respondem · ${c.quebrado} quebrados · ${c["nao medido"]} não medidos`;
    byId("saude-hora").textContent = `medida às ${d.hora.slice(11, 16)}${velho(d.hora) ? " · VELHA (mais de 24 h)" : ""} · fonte: ${d.source}`;
    byId("saude-grade").replaceChildren(...d.recursos.map((r) => {
      const li = mk("li", "saude-card"); li.dataset.e = r.estado;
      const topo = mk("div", "saude-topo"); topo.append(mk("h3", null, r.recurso), mk("span", "saude-pilula", ROTULO[r.estado]));
      li.append(topo, mk("p", "saude-prova", r.prova), mk("p", "saude-hora", `medido ${r.hora.slice(11, 16)}${velho(r.hora) ? " · VELHO" : ""}`));
      return li;
    }));
    byId("saude-fila-titulo").textContent = `Próximos da fila de correção (${d.fila.length} de ${d.fila_total == null ? "?" : d.fila_total} abertos)`;
    byId("saude-fila").replaceChildren(...d.fila.map((f) => { const li = mk("li"); li.append(mk("span", "saude-origem", f.origem + " "), document.createTextNode(f.erro + "…")); return li; }));
  }
  window.AgataPainel = window.AgataPainel || {};
  window.AgataPainel.carregarSaude = carregarSaude;
  document.addEventListener("DOMContentLoaded", carregarSaude);
})();
