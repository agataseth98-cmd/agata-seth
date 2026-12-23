// Quem responde agora (16/12/2026): lê /api/uso a cada 15 s e mostra um modelo por linha e os últimos pedidos.
// Só leitura: nenhum POST. Tudo é montado com createElement e textContent, sem HTML por texto.
(() => {
const INTERVALO_MS = 15000;
const ONDE = {gpu: ["GPU", "ok"], cpu: ["CPU · lento", "erro"], nuvem: ["nuvem", "neutro"], desconhecido: ["desconhecido", "neutro"]};
const OPCOES_GET = {headers: {Accept: "application/json"}, cache: "no-store", credentials: "same-origin"};
const byIdU = (id) => document.getElementById(id);
const no = (tag, classe, texto) => {
  const e = document.createElement(tag);
  if (classe) e.className = classe;
  if (texto !== undefined) e.textContent = texto;
  return e;
};
const seloOnde = (onde) => {
  const [rotulo, tom] = ONDE[onde] || ONDE.desconhecido;
  return no("span", "nv-selo " + tom, rotulo);
};
const segundos = (v) => (v === null || v === undefined ? "—" : String(v));
const hora = (ts) => new Date(ts).toLocaleTimeString("pt-BR", {hour: "2-digit", minute: "2-digit", second: "2-digit"});

function desenhar(d) {
  const vazio = d.state !== "ok";
  byIdU("uso-resumo").textContent = vazio ? "sem pedidos registrados" : `${d.por_modelo.length} modelo(s) em 24 h`;
  const aviso = byIdU("uso-aviso");
  aviso.hidden = !vazio;
  aviso.textContent = vazio ? "Nenhum pedido registrado ainda." : "";
  const linhas = d.por_modelo.map((m) => {
    const tr = no("tr", m.onde === "cpu" ? "uso-alerta" : "");
    const modelo = no("td", "", m.modelo_real);
    const onde = no("td");
    onde.append(seloOnde(m.onde));
    tr.append(modelo, onde, no("td", "num", segundos(m.latencia_p50_s)), no("td", "num", segundos(m.latencia_ultima_s)),
      no("td", "num", String(m.n)), no("td", "num", String(m.n_erro)));
    return tr;
  });
  byIdU("uso-modelos").replaceChildren(...linhas);
  const pedidos = d.ultimos.map((u) => {
    const li = no("li", u.status === "ok" ? "" : "uso-falha");
    li.append(no("span", "num", hora(u.ts) + " "), no("span", "", u.modelo_real + " · "), seloOnde(u.onde),
      no("span", "num", ` · ${segundos(u.latencia_s)} s · ${u.status}`));
    return li;
  });
  byIdU("uso-ultimos").replaceChildren(...pedidos);
}

async function atualizar() {
  try {
    const r = await fetch("/api/uso", OPCOES_GET);
    if (!r.ok) throw new Error(String(r.status));
    desenhar(await r.json());
  } catch (_erro) {
    byIdU("uso-resumo").textContent = "Não medido";
    const aviso = byIdU("uso-aviso");
    aviso.hidden = false;
    aviso.textContent = "Não medido: não foi possível ler agora.";
  }
}

if (byIdU("uso-quem-responde")) {
  atualizar();
  setInterval(atualizar, INTERVALO_MS);
}
})();
