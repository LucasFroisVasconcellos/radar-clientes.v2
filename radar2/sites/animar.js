/* Unico script do site: movimento, demonstracoes e nada mais. Sem ele, todo o conteudo aparece. */
(function () {
  "use strict";
  var raiz = document.documentElement, foto = location.search.indexOf("foto") >= 0;
  var parado = foto || !window.IntersectionObserver || document.body.dataset.movimento === "nenhum";
  if (foto) raiz.style.scrollbarWidth = "none";
  if (!parado) {
    raiz.classList.add("anima");
    var olho = new IntersectionObserver(function (vistos) {
      vistos.forEach(function (v) { if (v.isIntersecting) { v.target.classList.add("visto"); olho.unobserve(v.target); } });
    }, { rootMargin: "0px 0px -8% 0px" });
    document.querySelectorAll("[data-a]").forEach(function (no) { olho.observe(no); });
  }
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-demo]");
    if (!b) return;
    var caixa = b.closest(".demo"), aviso = caixa.querySelector("[role=status]"), tipo = b.dataset.demo;
    if (tipo === "dia" || tipo === "hora") {
      caixa.querySelectorAll("[data-demo=" + tipo + "]").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
      var dia = caixa.querySelector("[data-demo=dia][aria-pressed=true]"), hora = caixa.querySelector("[data-demo=hora][aria-pressed=true]");
      aviso.textContent = dia && hora ? "Escolhido: " + dia.textContent.trim() + ", " + hora.textContent.trim() + ". É só uma demonstração." : "Escolha o dia e a hora.";
    } else {
      var linha = b.closest("li"), conta = linha.querySelector("output"), n = Math.max(0, Math.min(20, Number(conta.textContent) + (tipo === "mais" ? 1 : -1))), total = 0;
      conta.textContent = n;
      caixa.querySelectorAll("output").forEach(function (o) { total += Number(o.textContent); });
      aviso.textContent = total ? total + (total === 1 ? " item no pedido." : " itens no pedido.") + " É só uma demonstração." : "Toque em + para montar o pedido.";
    }
  });
})();
