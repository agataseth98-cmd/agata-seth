// Correio (16/12/2026): a conversa inteira entre Seth e Claude, literal e em ordem. Lê GET /api/correio em páginas
// (depois=N, do mais antigo ao mais novo) e envia POST /api/correio. Só createElement e textContent: o texto é dado.
// O contador "novos desde a sua última visita" guarda só o último n visto, no navegador (localStorage); o servidor não grava nada.
(function () {
  "use strict";
  const lista = document.getElementById("correio-lista");
  const resumo = document.getElementById("correio-resumo");
  const novos = document.getElementById("correio-novos");
  const aviso = document.getElementById("correio-aviso");
  const form = document.getElementById("correio-form");
  const recibo = document.getElementById("correio-recibo");
  if (!lista || !form) return;

  const CHAVE_VISTO = "agata.correio.ultimo_n";
  const PAGINA = 50;
  const LIMITE_PAGINAS = 200; // shortcut: até 10 000 recados por carga; upgrade quando o cache passar disso
  let novosNaVisita = null; // fixado na primeira carga desta visita

  function mostrarAviso(texto) {
    aviso.textContent = texto;
    aviso.hidden = !texto;
  }

  function lerVisto() {
    try { return Number(localStorage.getItem(CHAVE_VISTO)) || 0; } catch (erro) { return 0; }
  }

  function gravarVisto(n) {
    try { localStorage.setItem(CHAVE_VISTO, String(n)); } catch (erro) { /* sem armazenamento: o contador só não lembra */ }
  }

  function linhaRecado(r) {
    const item = document.createElement("li");
    const cabeca = document.createElement("strong");
    cabeca.textContent = "(" + r.n + ") " + r.autor + " · " + r.designacao;
    const dados = document.createElement("small");
    dados.textContent = " " + r.ts + " · h " + r.h;
    item.append(cabeca, dados);
    if (r.em_resposta_a !== null && r.em_resposta_a !== undefined) {
      const re = document.createElement("small");
      re.textContent = " · resposta ao recado (" + r.em_resposta_a + ")";
      item.append(re);
    }
    const corpo = document.createElement("p");
    r.texto.split("\n").forEach((linha, i) => {
      if (i > 0) corpo.append(document.createElement("br"));
      corpo.append(document.createTextNode(linha));
    });
    item.append(corpo);
    return item;
  }

  // Todas as páginas, do começo: depois=0 e depois = último n de cada página, até a página vir incompleta.
  async function buscarTudo() {
    const todos = [];
    let depois = 0;
    for (let p = 0; p < LIMITE_PAGINAS; p++) {
      const r = await fetch("/api/correio?n=" + PAGINA + "&depois=" + depois, { cache: "no-store" });
      if (!r.ok) throw new Error("status " + r.status);
      const pagina = (await r.json()).recados;
      todos.push(...pagina);
      if (pagina.length < PAGINA) return { recados: todos, completo: true };
      depois = pagina[pagina.length - 1].n;
    }
    return { recados: todos, completo: false };
  }

  async function carregar() {
    try {
      const visto = lerVisto();
      const { recados, completo } = await buscarTudo();
      lista.replaceChildren(...recados.map(linhaRecado));
      resumo.textContent = recados.length + " recados";
      if (novosNaVisita === null) {
        novosNaVisita = recados.filter((r) => r.n > visto).length;
        novos.textContent = visto === 0
          ? "primeira visita: " + novosNaVisita + " recados"
          : novosNaVisita + " novos desde a sua última visita";
      }
      if (recados.length) gravarVisto(recados[recados.length - 1].n);
      mostrarAviso(completo ? "" : "Lista cortada: há mais recados do que a tela carrega de uma vez.");
    } catch (erro) {
      resumo.textContent = "sem leitura";
      mostrarAviso("Não medido: o correio não respondeu agora.");
    }
  }

  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const corpo = {
      autor: document.getElementById("correio-autor").value.trim(),
      designacao: document.getElementById("correio-designacao").value.trim(),
      texto: document.getElementById("correio-texto").value.trim(),
    };
    const em = document.getElementById("correio-em").value;
    if (em) corpo.em_resposta_a = Number(em);
    recibo.hidden = true;
    try {
      const r = await fetch("/api/correio", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Agata-Correio": "1" },
        body: JSON.stringify(corpo),
      });
      if (!r.ok) {
        recibo.textContent = "Recusado (" + r.status + "): " + (await r.text());
      } else {
        const dados = await r.json();
        recibo.textContent = "Gravado (recado " + dados.n + " · h " + dados.h + "): " + dados.texto;
        document.getElementById("correio-texto").value = "";
        carregar();
      }
    } catch (erro) {
      recibo.textContent = "Não gravado: o correio não respondeu.";
    }
    recibo.hidden = false;
  });

  carregar();
  setInterval(carregar, 15000);
})();
