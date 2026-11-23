// Comunicação com o backend. Erros viram mensagens legíveis.

// Uma análise faz até 4 chamadas ao modelo; acima disso consideramos travado
const TIMEOUT_MS = 150_000;

export async function buscarStatus() {
  const r = await fetch("/api/status");
  if (!r.ok) throw new Error(`Erro ${r.status}`);
  return r.json();
}

export async function analisar(arquivo, modo, codigo) {
  const form = new FormData();
  form.append("imagem", arquivo);
  form.append("modo", modo);

  const headers = codigo ? { "X-Access-Code": codigo } : {};
  const controle = new AbortController();
  const timer = setTimeout(() => controle.abort(), TIMEOUT_MS);

  let r;
  try {
    r = await fetch("/api/analisar", { method: "POST", body: form, headers, signal: controle.signal });
  } catch (e) {
    const erro = new Error(
      e.name === "AbortError"
        ? "O crítico demorou demais para responder. Tente de novo."
        : "Não foi possível falar com o servidor. Verifique sua conexão."
    );
    erro.status = 0;
    throw erro;
  } finally {
    clearTimeout(timer);
  }

  let corpo = null;
  try {
    corpo = await r.json();
  } catch {
    /* resposta sem JSON (ex.: página de erro do proxy) */
  }

  if (!r.ok) {
    const detalhe = typeof corpo?.detail === "string" ? corpo.detail : `Erro ${r.status}`;
    const erro = new Error(detalhe);
    erro.status = r.status;
    erro.retryAfter = Number(corpo?.retry_after || r.headers.get("Retry-After")) || 0;
    throw erro;
  }
  return corpo;
}
