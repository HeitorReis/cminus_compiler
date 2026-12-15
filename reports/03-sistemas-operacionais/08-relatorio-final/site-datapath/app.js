"use strict";
const viewport = document.getElementById("viewport");
const status = document.getElementById("status");
let desenho, caixa = [0, 0, 4400, 3060], arraste, redeSelecionada = "";
function aplicar() { if (desenho) desenho.setAttribute("viewBox", caixa.join(" ")); }
function ajustar() { caixa = [0, 0, 4400, 3060]; aplicar(); }
function zoom(fator, x = .5, y = .5) {
  const largura = Math.min(8800, Math.max(280, caixa[2] * fator));
  const altura = largura * 3060 / 4400;
  caixa = [caixa[0] + (caixa[2] - largura) * x, caixa[1] + (caixa[3] - altura) * y, largura, altura];
  aplicar();
}
function selecionar(nome) {
  redeSelecionada = redeSelecionada === nome ? "" : nome;
  desenho.querySelectorAll(".net").forEach(item => {
    item.classList.toggle("selected", item.dataset.net === redeSelecionada);
    item.classList.toggle("dimmed", Boolean(redeSelecionada && item.dataset.net !== redeSelecionada));
  });
  status.textContent = redeSelecionada ? "Rede: " + redeSelecionada : "Todas as redes visíveis";
}
document.getElementById("mais").addEventListener("click", () => zoom(.75));
document.getElementById("menos").addEventListener("click", () => zoom(1 / .75));
document.getElementById("ajustar").addEventListener("click", ajustar);
document.getElementById("tela").addEventListener("click", () => {
  if (document.fullscreenElement) document.exitFullscreen();
  else viewport.requestFullscreen().catch(() => {});
});
viewport.addEventListener("wheel", evento => {
  evento.preventDefault();
  const r = viewport.getBoundingClientRect();
  zoom(evento.deltaY > 0 ? 1.12 : 1 / 1.12, (evento.clientX-r.left)/r.width, (evento.clientY-r.top)/r.height);
}, {passive:false});
viewport.addEventListener("pointerdown", evento => {
  if (!desenho || evento.button !== 0) return;
  arraste = {x:evento.clientX, y:evento.clientY, caixa:caixa.slice(), alvo:evento.target, moveu:false};
  viewport.setPointerCapture(evento.pointerId);
});
viewport.addEventListener("pointermove", evento => {
  if (!arraste) return;
  const dx = evento.clientX-arraste.x, dy = evento.clientY-arraste.y;
  if (Math.abs(dx)+Math.abs(dy)>4) arraste.moveu = true;
  if (!arraste.moveu) return;
  viewport.classList.add("arrastando");
  const r = viewport.getBoundingClientRect();
  const escala = Math.max(arraste.caixa[2]/r.width, arraste.caixa[3]/r.height);
  caixa = [arraste.caixa[0]-dx*escala, arraste.caixa[1]-dy*escala, arraste.caixa[2], arraste.caixa[3]];
  aplicar();
});
viewport.addEventListener("pointerup", () => {
  if (arraste && !arraste.moveu) selecionar(arraste.alvo.closest(".net")?.dataset.net || "");
  arraste = null;
  viewport.classList.remove("arrastando");
});
viewport.addEventListener("pointercancel", () => { arraste=null; viewport.classList.remove("arrastando"); });
viewport.addEventListener("keydown", evento => {
  if (evento.key === "+" || evento.key === "=") zoom(.75);
  else if (evento.key === "-") zoom(1/.75);
  else if (evento.key === "0") ajustar();
  else if (evento.key === "Escape") selecionar("");
  else return;
  evento.preventDefault();
});
fetch("datapath-completo.svg").then(resposta => {
  if (!resposta.ok) throw new Error("SVG indisponível");
  return resposta.text();
}).then(conteudo => {
  const svg = new DOMParser().parseFromString(conteudo, "image/svg+xml").documentElement;
  if (svg.localName !== "svg") throw new Error("SVG inválido");
  desenho = document.importNode(svg, true);
  viewport.replaceChildren(desenho);
  ajustar();
}).catch(() => { status.textContent = "Abra a página por HTTP para ativar o zoom. O SVG completo também está disponível para download."; });
