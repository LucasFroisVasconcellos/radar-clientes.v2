// So existe na previa local; nunca vai para o cliente. Troca o que mudou sem recarregar e avisa o app do que foi clicado.
(function () {
  "use strict";
  var base = location.pathname.replace(/[^/]*$/, ""), versao = document.currentScript.dataset.versao, falhas = 0, marcado = "";
  function marcar(ver) {
    document.querySelectorAll("[data-marcado]").forEach(function (no) { no.style.outline = ""; no.style.outlineOffset = ""; delete no.dataset.marcado; });
    var no = marcado && document.querySelector('[data-id="' + marcado + '"]');
    if (!no) return;
    no.dataset.marcado = ""; no.style.outline = "3px solid #2f6bff"; no.style.outlineOffset = "-3px";
    var r = no.getBoundingClientRect();
    if (ver && (r.bottom < 40 || r.top > innerHeight - 40)) no.scrollIntoView({ block: r.height > innerHeight ? "start" : "center" });
  }
  window.mostrarParte = function (id) { marcado = id; marcar(true); };
  document.addEventListener("click", function (ev) {
    ev.preventDefault(); ev.stopPropagation();
    var alvo = ev.target.closest("[data-id]");
    if (!alvo) return;
    marcado = alvo.dataset.id; marcar(false);
    fetch(base + "clique", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: marcado }) }).catch(function () {});
  }, true);
  function trocar(texto) {
    var novo = new DOMParser().parseFromString(texto, "text/html"), y = scrollY;
    document.documentElement.classList.remove("anima");
    ["fontes", "estilo"].forEach(function (id) {
      var velho = document.getElementById(id), chegou = novo.getElementById(id);
      if (velho && chegou && velho.textContent !== chegou.textContent) velho.textContent = chegou.textContent;
    });
    novo.querySelectorAll("script").forEach(function (s) { s.remove(); });
    document.title = novo.title;
    document.body.replaceWith(document.adoptNode(novo.body));
    scrollTo({ top: y, behavior: "instant" });
    marcar(false);
  }
  function esperar() {
    fetch(base + "versao?tenho=" + versao).then(function (r) { if (!r.ok) throw 0; return r.text(); }).then(function (nova) {
      falhas = 0;
      if (nova === versao) return esperar();
      return fetch(base).then(function (r) { if (!r.ok) throw 0; return r.text(); }).then(function (texto) { versao = nova; trocar(texto); esperar(); });
    }).catch(function () { falhas += 1; if (falhas < 20) setTimeout(esperar, 1500); else document.title = "Previa encerrada"; });
  }
  addEventListener("load", function () { if (!location.search.includes("foto")) esperar(); });
})();
