/* Pergunta antes de medir visitas. Sem "Aceitar", nada do Google ou da Meta carrega. */
(function () {
  "use strict";
  var eu = document.currentScript, CHAVE = "medir-visitas", barra = null;
  var pixel = /^\d{8,20}$/.test(eu.dataset.pixel || "") ? eu.dataset.pixel : "", ga4 = /^G-[A-Z0-9]{4,14}$/.test(eu.dataset.ga4 || "") ? eu.dataset.ga4 : "";
  if (!pixel && !ga4) return;
  function ler() { try { return localStorage.getItem(CHAVE); } catch (_e) { return null; } }
  function gravar(valor) { try { if (valor) localStorage.setItem(CHAVE, valor); else localStorage.removeItem(CHAVE); } catch (_e) { /* sem memoria: pergunta de novo */ } }
  function carregar(endereco) { var s = document.createElement("script"); s.async = true; s.src = endereco; document.head.appendChild(s); }
  function medir() {
    if (ga4) {
      window.dataLayer = window.dataLayer || [];
      window.gtag = function () { window.dataLayer.push(arguments); };
      window.gtag("js", new Date());
      window.gtag("config", ga4);
      carregar("https://www.googletagmanager.com/gtag/js?id=" + ga4);
    }
    if (pixel) {
      var f = window.fbq = function () { if (f.callMethod) f.callMethod.apply(f, arguments); else f.queue.push(arguments); };
      f.push = f; f.loaded = true; f.version = "2.0"; f.queue = []; window._fbq = f;
      f("init", pixel);
      f("track", "PageView");
      carregar("https://connect.facebook.net/pt_BR/fbevents.js");
    }
  }
  function limpar() {
    var partes = location.hostname.split(".");
    document.cookie.split(";").forEach(function (c) {
      var nome = c.split("=")[0].trim();
      if (!/^(_ga|_fbp)/.test(nome)) return;
      document.cookie = nome + "=; Max-Age=0; path=/";
      for (var n = 0; n < partes.length - 1; n++) document.cookie = nome + "=; Max-Age=0; path=/; domain=." + partes.slice(n).join(".");
    });
  }
  function novo(tag, texto, estilo) { var no = document.createElement(tag); no.textContent = texto; no.style.cssText = estilo; return no; }
  function perguntar() {
    if (barra) { barra.querySelector("button").focus(); return; }
    var quem = ga4 && pixel ? "do Google e da Meta" : ga4 ? "do Google" : "da Meta";
    var botao = "font:inherit;font-weight:700;min-width:120px;min-height:44px;padding:0 18px;border:2px solid currentColor;border-radius:8px;background:transparent;color:inherit;cursor:pointer";
    barra = novo("div", "", "position:fixed;left:0;right:0;bottom:0;z-index:99;padding:16px;background:#17181a;color:#fff;display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:center");
    barra.setAttribute("role", "region");
    barra.setAttribute("aria-label", "Aviso de cookies");
    barra.appendChild(novo("p", "Este site quer contar as visitas com cookies " + quem + ". Você escolhe, e o site funciona igual.", "margin:0;max-width:44rem"));
    [["Recusar", "nao"], ["Aceitar", "sim"]].forEach(function (par) {
      var b = novo("button", par[0], botao);
      b.type = "button";
      b.addEventListener("click", function () { responder(par[1]); });
      barra.appendChild(b);
    });
    document.body.appendChild(barra);
  }
  function responder(valor) {
    var antes = ler();
    gravar(valor);
    barra.remove();
    barra = null;
    if (valor === "nao" && (window.gtag || window.fbq)) { limpar(); location.reload(); return; }
    if (valor === "sim" && antes !== "sim" && !window.gtag && !window.fbq) medir();
  }
  var mudar = novo("button", "Cookies", "font:inherit;font-size:.875rem;display:block;margin:0 auto;min-height:44px;padding:0 16px;border:0;background:transparent;color:inherit;text-decoration:underline;cursor:pointer");
  mudar.type = "button";
  mudar.addEventListener("click", perguntar);
  (document.querySelector("footer .miolo") || document.body).appendChild(mudar);
  if (ler() === "sim") medir();
  else if (ler() !== "nao") perguntar();
})();
