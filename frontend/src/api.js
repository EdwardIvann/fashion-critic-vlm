// Comunicação com o backend. Erros viram mensagens legíveis.

export async function buscarStatus() {
  const r = await fetch("/api/status");
  return r.json();
}

export async function analisar(arquivo, modo, codigo) {
  const form = new FormData();
  form.append("imagem", arquivo);
  form.append("modo", modo);

  const headers = codigo ? { "X-Access-Code": codigo } : {};
  const r = await fetch("/api/analisar", { method: "POST", body: form, headers });

  let corpo = null;
  try {
    corpo = await r.json();
  } catch {
    /* resposta sem JSON */
  }

  if (!r.ok) {
    const detalhe = typeof corpo?.detail === "string" ? corpo.detail : `Erro ${r.status}`;
    const erro = new Error(detalhe);
    erro.status = r.status;
    erro.retryAfter = corpo?.retry_after;
    throw erro;
  }
  return corpo;
}
