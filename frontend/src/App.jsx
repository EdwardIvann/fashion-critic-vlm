import { useEffect, useRef, useState } from "react";
import { analisar, buscarStatus } from "./api.js";

const MAX_MB = 5;
const TIPOS = ["image/jpeg", "image/png", "image/webp"];
const FRASES_CARREGANDO = [
  "O crítico está analisando seu look…",
  "Contando as peças…",
  "Consultando o manual da cafonice…",
  "Afiando a língua…",
];

function lerCodigoSalvo() {
  try {
    return localStorage.getItem("codigo") || "";
  } catch {
    return "";
  }
}

function salvarCodigo(codigo) {
  try {
    localStorage.setItem("codigo", codigo);
  } catch {
    /* sem storage (aba anônima etc.) */
  }
}

export default function App() {
  const [status, setStatus] = useState(null);
  const [arquivo, setArquivo] = useState(null);
  const [preview, setPreview] = useState("");
  const [modo, setModo] = useState("acido");
  const [codigo, setCodigo] = useState(lerCodigoSalvo);
  const [carregando, setCarregando] = useState(false);
  const [frase, setFrase] = useState(0);
  const [erro, setErro] = useState("");
  const [resultado, setResultado] = useState(null);
  const [verJson, setVerJson] = useState(false);
  const [arrastando, setArrastando] = useState(false);
  const [espera, setEspera] = useState(0); // segundos até poder tentar de novo (após 429)

  // Trava síncrona: o estado do React só muda no próximo render, então dois cliques
  // no mesmo instante passariam pela checagem de `carregando`. O ref bloqueia na hora.
  const trava = useRef(false);
  const inputRef = useRef(null);
  const cameraRef = useRef(null);
  const resultadoRef = useRef(null);
  // Tela de toque (celular/tablet): mostra o botão de câmera
  const [toque] = useState(() => window.matchMedia?.("(pointer: coarse)").matches ?? false);

  function atualizarStatus() {
    buscarStatus()
      .then(setStatus)
      .catch(() => setStatus({ ok: false, offline: true }));
  }

  useEffect(atualizarStatus, []);
  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview]);

  // Frases trocando durante a análise
  useEffect(() => {
    if (!carregando) return;
    setFrase(0);
    const id = setInterval(() => setFrase((f) => (f + 1) % FRASES_CARREGANDO.length), 2200);
    return () => clearInterval(id);
  }, [carregando]);

  // No celular o resultado fica abaixo da foto: rola até ele quando chega
  useEffect(() => {
    if ((resultado || erro) && window.matchMedia("(max-width: 899px)").matches) {
      resultadoRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [resultado, erro]);

  // Contagem regressiva após limite (429)
  useEffect(() => {
    if (espera <= 0) return;
    const id = setTimeout(() => setEspera((s) => s - 1), 1000);
    return () => clearTimeout(id);
  }, [espera]);

  function aceitarArquivo(f) {
    if (carregando || !f) return; // não troca a foto no meio da análise
    setErro("");
    setResultado(null);
    setVerJson(false);
    if (!TIPOS.includes(f.type)) {
      setErro("Formato não suportado. Use JPG, PNG ou WEBP.");
      return;
    }
    if (f.size > MAX_MB * 1024 * 1024) {
      setErro(`Imagem maior que ${MAX_MB} MB.`);
      return;
    }
    setArquivo(f);
    setPreview(URL.createObjectURL(f));
  }

  function escolher(e) {
    aceitarArquivo(e.target.files?.[0]);
    e.target.value = ""; // permite escolher o mesmo arquivo de novo
  }

  function soltar(e) {
    e.preventDefault();
    setArrastando(false);
    aceitarArquivo(e.dataTransfer.files?.[0]);
  }

  async function enviar() {
    if (!arquivo || trava.current || espera > 0) return; // evita clique duplo e insistência após 429
    trava.current = true;
    setCarregando(true);
    setErro("");
    setResultado(null);
    setVerJson(false);
    salvarCodigo(codigo);
    try {
      setResultado(await analisar(arquivo, modo, codigo));
    } catch (e) {
      if (e.status === 429 && e.retryAfter) setEspera(Math.ceil(e.retryAfter));
      setErro(e.message);
    } finally {
      trava.current = false;
      setCarregando(false);
      atualizarStatus();
    }
  }

  const v = resultado?.veredito;
  const restantes = status?.chamadas_restantes_hoje;
  const bloqueado = !arquivo || carregando || espera > 0;

  let rotuloBotao = "Analisar look";
  if (carregando) rotuloBotao = "Analisando…";
  else if (espera > 0) rotuloBotao = `Aguarde ${espera}s`;

  return (
    <div className="app">
      <header className="topo">
        <div className="marca">
          <span className="logo" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="26" height="26">
              <path
                d="M8 3 4 6l2 4 2-1v12h8V9l2 1 2-4-4-3c-.5 1.7-2 3-4 3S8.5 4.7 8 3Z"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinejoin="round"
              />
            </svg>
          </span>
          <div>
            <h1>Fashion Critic</h1>
            <p className="sub">Envie uma foto de corpo inteiro e receba o veredito do seu look.</p>
          </div>
        </div>
        {status?.mock && <span className="selo">modo de teste</span>}
      </header>

      {status?.offline && <p className="alerta erro">Servidor fora do ar. Tente de novo em instantes.</p>}
      {status && !status.ok && !status.offline && (
        <p className="alerta erro">Servidor sem configuração: {status.problemas_config?.join(", ")}</p>
      )}
      {status?.mock && <p className="alerta aviso">Modo de teste (mock): respostas fixas, sem chamar o modelo.</p>}

      <div className="grade">
        {/* ---------- coluna da entrada ---------- */}
        <section className="cartao entrada" aria-busy={carregando}>
          <div
            className={`dropzone${arrastando ? " ativa" : ""}${preview ? " com-foto" : ""}${carregando ? " travada" : ""}`}
            role="button"
            tabIndex={carregando ? -1 : 0}
            aria-disabled={carregando}
            aria-label="Escolher foto"
            onClick={() => !carregando && inputRef.current?.click()}
            onKeyDown={(e) => {
              if ((e.key === "Enter" || e.key === " ") && !carregando) {
                e.preventDefault();
                inputRef.current?.click();
              }
            }}
            onDragOver={(e) => {
              e.preventDefault();
              if (!carregando) setArrastando(true);
            }}
            onDragLeave={() => setArrastando(false)}
            onDrop={soltar}
          >
            {preview ? (
              <>
                <img src={preview} alt="Foto enviada" />
                {carregando && (
                  <div className="scanner" aria-hidden="true">
                    <span />
                  </div>
                )}
              </>
            ) : (
              <div className="vazio">
                <span className="icone-upload" aria-hidden="true">
                  <svg viewBox="0 0 24 24" width="30" height="30">
                    <path d="M12 16V4m0 0-5 5m5-5 5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" fill="none"
                      stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </span>
                <strong>Toque para escolher ou arraste a foto</strong>
                <small>JPG, PNG ou WEBP · até {MAX_MB} MB</small>
              </div>
            )}
          </div>
          {/* Galeria: sem `capture`, o celular abre o seletor de fotos (e oferece a câmera). */}
          <input
            ref={inputRef}
            type="file"
            hidden
            accept={TIPOS.join(",")}
            disabled={carregando}
            onChange={escolher}
          />
          {/* Câmera: `capture` abre direto a câmera traseira (no desktop é ignorado). */}
          <input
            ref={cameraRef}
            type="file"
            hidden
            accept={TIPOS.join(",")}
            capture="environment"
            disabled={carregando}
            onChange={escolher}
          />
          {!carregando && (
            <div className="acoes-foto">
              <button className="btn-texto" onClick={() => inputRef.current?.click()}>
                {preview ? "Trocar foto" : "Escolher da galeria"}
              </button>
              {toque && (
                <button className="btn-texto" onClick={() => cameraRef.current?.click()}>
                  Tirar foto
                </button>
              )}
            </div>
          )}

          <div className="modos" role="radiogroup" aria-label="Modo do crítico">
            {[
              ["acido", "Ácido", "roast sem dó"],
              ["gentil", "Gentil", "consultor de estilo"],
            ].map(([valor, nome, desc]) => (
              <button
                key={valor}
                role="radio"
                aria-checked={modo === valor}
                className={`modo${modo === valor ? " ligado" : ""}`}
                disabled={carregando}
                onClick={() => setModo(valor)}
              >
                <strong>{nome}</strong>
                <small>{desc}</small>
              </button>
            ))}
          </div>

          {status?.precisa_codigo && (
            <label className="campo">
              <span>Código de acesso</span>
              <input
                type="password"
                placeholder="Peça ao grupo"
                value={codigo}
                disabled={carregando}
                onChange={(e) => setCodigo(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && enviar()}
              />
            </label>
          )}

          <button className={`btn-principal${carregando ? " carregando" : ""}`} onClick={enviar} disabled={bloqueado}>
            {carregando && <span className="spinner" aria-hidden="true" />}
            {rotuloBotao}
          </button>

          {restantes != null && (
            <small className="rodape-cartao">Análises restantes hoje: ~{Math.floor(restantes / 2)}</small>
          )}
        </section>

        {/* ---------- coluna do resultado ---------- */}
        <section className="resultado" aria-live="polite" ref={resultadoRef}>
          {erro && <p className="alerta erro">{erro}</p>}

          {carregando && (
            <div className="cartao espera">
              <span className="pulso" aria-hidden="true" />
              <p>{FRASES_CARREGANDO[frase]}</p>
            </div>
          )}

          {!carregando && !resultado && !erro && (
            <div className="cartao placeholder">
              <p>O veredito aparece aqui.</p>
              <small>Escolha uma foto, o modo, e clique em analisar.</small>
            </div>
          )}

          {resultado?.status === "recusado" && (
            <div className="cartao recusa">
              <h2>Sem veredito</h2>
              <p>{resultado.mensagem}</p>
              <small>Tente uma foto de corpo inteiro, com a roupa bem visível.</small>
            </div>
          )}

          {v && (
            <article className={`cartao veredito modo-${resultado.modo}`}>
              <div className="cabeca-veredito">
                <Nota valor={v.nota} />
                <div>
                  <span className="etiqueta">{resultado.modo === "acido" ? "Veredito ácido" : "Veredito gentil"}</span>
                  <h2>{v.titulo}</h2>
                </div>
              </div>
              <p className="roast">{v.roast}</p>
              <div className="dupla">
                {v.ponto_forte && (
                  <div className="mini">
                    <span>Ponto forte</span>
                    <p>{v.ponto_forte}</p>
                  </div>
                )}
                {v.dica && (
                  <div className="mini">
                    <span>Dica</span>
                    <p>{v.dica}</p>
                  </div>
                )}
              </div>
              {v.criterios && <Rubrica criterios={v.criterios} analise={v.analise} />}
            </article>
          )}

          {resultado?.deteccao && (
            <div className="cartao deteccao">
              <h3>O que o VLM detectou</h3>
              {resultado.deteccao.pecas.length === 0 ? (
                <small>Nenhuma peça detectada.</small>
              ) : (
                <ul className="pecas">
                  {resultado.deteccao.pecas.map((p, i) => (
                    <li key={i}>
                      <div className="peca-topo">
                        <strong>{p.item}</strong>
                        <small>{Math.round(p.confianca * 100)}%</small>
                      </div>
                      <small className="peca-desc">{[p.cor, p.padrao].filter(Boolean).join(" · ")}</small>
                      <div className="barra">
                        <span style={{ width: `${Math.round(p.confianca * 100)}%` }} />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
              {resultado.deteccao.estilo_geral && (
                <p className="estilo">
                  Estilo geral: <strong>{resultado.deteccao.estilo_geral}</strong>
                </p>
              )}
              {resultado.meta.pecas_descartadas > 0 && (
                <small>{resultado.meta.pecas_descartadas} peça(s) descartada(s) por baixa confiança.</small>
              )}
              {resultado.avisos?.map((a, i) => (
                <p key={i} className="alerta aviso">
                  {a}
                </p>
              ))}
              <p className="meta">
                {resultado.meta.modelo_deteccao} · {(resultado.meta.tempo_ms / 1000).toFixed(1)} s · chamadas:{" "}
                {resultado.meta.chamadas_vlm}
                {resultado.meta.cache && " · cache"}
              </p>
              <button className="btn-texto" onClick={() => setVerJson(!verJson)}>
                {verJson ? "Esconder JSON" : "Ver JSON bruto"}
              </button>
              {verJson && <pre>{JSON.stringify(resultado, null, 2)}</pre>}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

const CRITERIOS = [
  ["harmonia_cores", "Harmonia de cores"],
  ["padroes", "Combinação de padrões"],
  ["coerencia_estilo", "Coerência de estilo"],
  ["acabamento", "Acabamento"],
];

function Rubrica({ criterios, analise }) {
  return (
    <div className="rubrica">
      <span className="rubrica-titulo">Como a nota foi calculada</span>
      <ul>
        {CRITERIOS.map(([chave, nome]) => (
          <li key={chave}>
            <div className="rubrica-linha">
              <span>{nome}</span>
              <strong>{criterios[chave]}</strong>
            </div>
            <div className="barra">
              <span style={{ width: `${criterios[chave] * 10}%` }} />
            </div>
          </li>
        ))}
      </ul>
      {analise && <p className="rubrica-analise">{analise}</p>}
      <small>Nota final = média dos 4 critérios. O modo muda só o tom do texto, não a nota.</small>
    </div>
  );
}

function Nota({ valor }) {
  const n = Math.max(0, Math.min(10, Number(valor) || 0));
  return (
    <div className="nota" style={{ "--p": n * 10 }} role="img" aria-label={`Nota ${n} de 10`}>
      <div className="nota-miolo">
        <strong>{n}</strong>
        <small>/10</small>
      </div>
    </div>
  );
}
