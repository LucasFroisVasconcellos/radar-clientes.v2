// Radar do Cliente 2.0: mostra a amostra por 1 dia. So le e conta. Quem grava e apaga e o app, pela API do KV.
// Chaves: a:<codigo> = HTML; i:<codigo> = imagem JPEG da previa; c:<codigo> = numero de aberturas (aproximado).
// O nome da loja no caminho e so para quem le: vale qualquer um, inclusive o /a/ dos links antigos. Quem abre e o codigo.
const CODIGO = /^\/[a-z0-9-]{1,60}\/([A-Za-z0-9_-]{22})(\/previa\.jpg)?$/;
const ROBOS = /bot|crawler|spider|whatsapp|facebookexternalhit|preview|telegram|slack/i;
const LIMITE_CONTAGEM = 99;
const COMUNS = {
  "X-Robots-Tag": "noindex, nofollow, noarchive", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
  "Cache-Control": "no-store", "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Strict-Transport-Security": "max-age=31536000",
};
const FORA = "<!doctype html><html lang=pt-BR><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>" +
  "<title>Amostra encerrada</title><h1>Esta amostra saiu do ar</h1><p>Peça um novo link para quem enviou.</p></html>";

export default {
  async fetch(pedido, env, ctx) {
    const url = new URL(pedido.url);
    if (url.pathname === "/robots.txt") return new Response("User-agent: *\nDisallow: /\n", { headers: COMUNS });
    if (pedido.method !== "GET" && pedido.method !== "HEAD") return new Response("", { status: 405, headers: { ...COMUNS, Allow: "GET, HEAD" } });
    const achado = CODIGO.exec(url.pathname);
    if (!achado) return fora();
    const [, codigo, previa] = achado;
    if (previa) {
      const { value: img, metadata: prazo } = await env.AMOSTRAS.getWithMetadata("i:" + codigo, "arrayBuffer");
      return img && prazo && prazo.expira > Date.now() / 1000 ? new Response(img, { headers: { ...COMUNS, "Content-Type": "image/jpeg" } }) : fora();
    }
    const { value: html, metadata } = await env.AMOSTRAS.getWithMetadata("a:" + codigo, "text");
    // O KV pode servir uma copia por ate ~1 minuto depois do prazo; aqui o prazo vale na hora.
    if (!html || !metadata || !(metadata.expira > Date.now() / 1000)) return fora();
    const humano = pedido.method === "GET" && url.searchParams.get("eu") !== "1" && !ROBOS.test(pedido.headers.get("User-Agent") || "bot");
    if (humano) ctx.waitUntil(contar(env, codigo, metadata.expira));
    const script = /^[A-Za-z0-9+/=]{44}$/.test(metadata.script || "") ? "'sha256-" + metadata.script + "'" : "'none'";
    const csp = "default-src 'none'; img-src 'self' data:; font-src data:; style-src 'unsafe-inline'; script-src " + script +
      "; base-uri 'none'; form-action 'none'; frame-ancestors 'none'";
    return new Response(pedido.method === "HEAD" ? null : html, { headers: { ...COMUNS, "Content-Type": "text/html; charset=utf-8", "Content-Security-Policy": csp } });
  },
};
async function contar(env, codigo, expira) {
  try {
    const n = parseInt(await env.AMOSTRAS.get("c:" + codigo), 10) || 0;
    if (n < LIMITE_CONTAGEM) await env.AMOSTRAS.put("c:" + codigo, String(n + 1), { expiration: Math.floor(expira) + 172800 });
  } catch { /* contagem nunca derruba a pagina */ }
}
function fora() {
  return new Response(FORA, { status: 404, headers: { ...COMUNS, "Content-Type": "text/html; charset=utf-8", "Content-Security-Policy": "default-src 'none'" } });
}
