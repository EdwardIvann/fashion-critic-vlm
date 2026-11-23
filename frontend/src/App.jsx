import { useEffect, useState } from "react";
import { analisar, buscarStatus } from "./api.js";

const MAX_MB = 5;

function lerCodigoSalvo() {
  try {
    return localStorage.getItem("codigo") || "";
  } catch {
    return "";
  }
}

export default function App() {
  const [status, setStatus] = useState(null);
  const [arquivo, setArquivo] = useState(null);
  const [preview, setPreview] = useState("");
  const [modo, setModo] = useState("acido");
  const [codigo, setCodigo] = useState(lerCodigoSalvo);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState("");
  const [resultado, setResultado] = useState(null);
  const [verJson, setVerJson] = useState(false);

  useEffect(() => {
    buscarStatus().then(setStatus).catch(() => setStatus({ ok: false }));
  }, []);

  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview]);

  function escolher(e) {
    const f = e.target.files?.[0];
    setErro("");
    setResultado(null);
    if (!f) return;
    if (f.size > MAX_MB * 1024 * 1024) {
      setErro(`Imagem maior que ${MAX_MB} MB.`);
      return;
    }
    setArquivo(f);
    setPreview(URL.createObjectURL(f));
  }

  async function enviar() {
    if (!arquivo || carregando) return; // evita clique duplo
    setCarregando(true);
    setErro("");
    setResultado(null);
    try {
      try {
        localStorage.setItem("codigo", codigo);
      } catch {
        /* sem storage */
      }
      setResultado(await analisar(arquivo, modo, codigo));
    } catch (e) {
      const espera = e.retryAfter ? ` (tente em ${e.retryAfter}s)` : "";
      setErro(e.message + espera);
    } finally {
      setCarregando(false);
    }
  }

  const v = resultado?.veredito;

  return (
    <main>
      <h1>Fashion Critic VLM</h1>
      <p className="sub">Envie uma foto de corpo inteiro e receba o veredito do seu look.</p>

      {status && !status.ok && <p className="erro">Servidor sem configuração: {status.problemas_config?.join(", ")}</p>}
      {status?.mock && <p className="aviso">Modo de teste (mock): respostas fixas, sem chamar o modelo.</p>}

      <section className="painel">
        <input type="file" accept="image/jpeg,image/png,image/webp" capture="environment" onChange={escolher} />

        <div className="linha">
          <label>
            <input type="radio" checked={modo === "acido"} onChange={() => setModo("acido")} /> Ácido
          </label>
          <label>
            <input type="radio" checked={modo === "gentil"} onChange={() => setModo("gentil")} /> Gentil
          </label>
        </div>

        {status?.precisa_codigo && (
          <input type="password" placeholder="Código de acesso" value={codigo} onChange={(e) => setCodigo(e.target.value)} />
        )}

        <button onClick={enviar} disabled={!arquivo || carregando}>
          {carregando ? "Analisando..." : "Analisar look"}
        </button>
        {status && <small>Análises restantes hoje no app: ~{Math.floor(status.chamadas_restantes_hoje / 2)}</small>}
      </section>

      {preview && <img className="preview" src={preview} alt="Foto enviada" />}
      {erro && <p className="erro">{erro}</p>}

      {resultado?.status === "recusado" && <p className="aviso">{resultado.mensagem}</p>}

      {v && (
        <section className="painel">
          <h2>{v.titulo}</h2>
          <p className="nota">Nota: {v.nota}/10</p>
          <p>{v.roast}</p>
          {v.ponto_forte && <p><b>Ponto forte:</b> {v.ponto_forte}</p>}
          {v.dica && <p><b>Dica:</b> {v.dica}</p>}
        </section>
      )}

      {resultado?.deteccao && (
        <section className="painel">
          <h3>O que o VLM detectou</h3>
          <ul>
            {resultado.deteccao.pecas.map((p, i) => (
              <li key={i}>
                {p.item} — {p.cor} {p.padrao} <small>({Math.round(p.confianca * 100)}%)</small>
              </li>
            ))}
          </ul>
          {resultado.meta.pecas_descartadas > 0 && (
            <small>{resultado.meta.pecas_descartadas} peça(s) descartada(s) por baixa confiança.</small>
          )}
          {resultado.avisos?.map((a, i) => <p key={i} className="aviso">{a}</p>)}
          <p>
            <small>
              Modelo: {resultado.meta.modelo_deteccao} · {resultado.meta.tempo_ms} ms · chamadas: {resultado.meta.chamadas_vlm}
              {resultado.meta.cache && " · (cache)"}
            </small>
          </p>
          <button className="link" onClick={() => setVerJson(!verJson)}>
            {verJson ? "Esconder JSON" : "Ver JSON bruto"}
          </button>
          {verJson && <pre>{JSON.stringify(resultado, null, 2)}</pre>}
        </section>
      )}
    </main>
  );
}
