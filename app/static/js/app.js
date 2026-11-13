"use strict";

/* ==========================================================================
   Detector de Imagens IA - lógica da página
   Fluxo: escolher/arrastar/colar imagem -> validar -> pré-visualizar ->
   POST /api/analisar -> mostrar veredito e pontuação.
   ========================================================================== */

const TIPOS_ACEITOS = ["image/jpeg", "image/png", "image/webp"];
const EXTENSOES_ACEITAS = [".jpg", ".jpeg", ".png", ".webp"];
const LIMITE_BYTES = 10 * 1024 * 1024;

const $ = (id) => document.getElementById(id);

const el = {
  areaEnvio: $("area-envio"),
  entrada: $("arquivo"),
  botaoEscolher: $("botao-escolher"),
  botaoOutra: $("botao-outra"),
  botaoTema: $("alternar-tema"),
  analise: $("analise"),
  previa: $("previa"),
  nomeArquivo: $("nome-arquivo"),
  carregando: $("carregando"),
  erro: $("erro"),
  erroTexto: $("erro-texto"),
  resultado: $("resultado"),
  veredito: $("veredito"),
  vereditoIcone: $("veredito-icone"),
  vereditoTitulo: $("veredito-titulo"),
  vereditoDetalhe: $("veredito-detalhe"),
  pontuacaoValor: $("pontuacao-valor"),
  medidorBarra: $("medidor-barra"),
  avisos: $("avisos"),
  resultadoMeta: $("resultado-meta"),
  avisoModelo: $("aviso-modelo"),
  infoModelo: $("info-modelo"),
};

const VEREDITOS = {
  ia: {
    titulo: "Provavelmente gerada por IA",
    detalhe: "O modelo encontrou padrões típicos de imagens sintéticas.",
    icone: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"/></svg>',
  },
  real: {
    titulo: "Provavelmente uma foto real",
    detalhe: "O modelo não encontrou os padrões típicos de imagens geradas por IA.",
    icone: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h3l2-2.5h6L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.5"/></svg>',
  },
  incerto: {
    titulo: "Resultado inconclusivo",
    detalhe: "A pontuação ficou perto do limiar de decisão. Se possível, use uma versão de maior qualidade da imagem.",
    icone: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M9.6 9.4a2.5 2.5 0 1 1 3.6 2.2c-.8.4-1.2 1-1.2 1.9"/><path d="M12 17h.01"/></svg>',
  },
};

let urlPrevia = null;
let controlador = null;

/* ---------- utilidades ---------- */

function mostrarEstado(estado) {
  // estado: "vazio" | "carregando" | "resultado" | "erro"
  el.areaEnvio.hidden = estado !== "vazio";
  el.analise.hidden = estado === "vazio";
  el.carregando.hidden = estado !== "carregando";
  el.resultado.hidden = estado !== "resultado";
  el.erro.hidden = estado !== "erro";
  el.botaoOutra.hidden = estado === "vazio" || estado === "carregando";
}

function formatarPercentual(valor) {
  const pct = valor * 100;
  if (pct < 1) return "< 1%";
  if (pct > 99) return "> 99%";
  return `${Math.round(pct)}%`;
}

function formatarTamanho(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1).replace(".", ",")} MB`;
}

function arquivoValido(arquivo) {
  const nome = (arquivo.name || "").toLowerCase();
  const extensaoOk = EXTENSOES_ACEITAS.some((ext) => nome.endsWith(ext));
  const tipoOk = TIPOS_ACEITOS.includes(arquivo.type) || (!arquivo.type && extensaoOk);
  if (!tipoOk) return "Formato não suportado. Envie uma imagem JPG, PNG ou WEBP.";
  if (arquivo.size === 0) return "O arquivo está vazio.";
  if (arquivo.size > LIMITE_BYTES) {
    return `A imagem tem ${formatarTamanho(arquivo.size)}. O limite é ${formatarTamanho(LIMITE_BYTES)}.`;
  }
  return null;
}

function liberarPrevia() {
  if (urlPrevia) {
    URL.revokeObjectURL(urlPrevia);
    urlPrevia = null;
  }
}

function reiniciar() {
  if (controlador) controlador.abort();
  controlador = null;
  liberarPrevia();
  el.previa.removeAttribute("src");
  el.entrada.value = "";
  mostrarEstado("vazio");
}

/* ---------- análise ---------- */

async function analisar(arquivo) {
  if (controlador) controlador.abort();

  const problema = arquivoValido(arquivo);
  liberarPrevia();
  urlPrevia = URL.createObjectURL(arquivo);
  el.previa.src = urlPrevia;
  el.nomeArquivo.textContent = `${arquivo.name || "imagem colada"} · ${formatarTamanho(arquivo.size)}`;

  if (problema) {
    mostrarErro(problema);
    return;
  }

  mostrarEstado("carregando");
  controlador = new AbortController();
  const meu = controlador;

  try {
    const dados = new FormData();
    dados.append("imagem", arquivo);
    const resposta = await fetch("/api/analisar", {
      method: "POST",
      body: dados,
      signal: meu.signal,
    });

    let corpo = null;
    try {
      corpo = await resposta.json();
    } catch (_) {
      /* resposta sem JSON */
    }

    if (!resposta.ok) {
      throw new Error(corpo && corpo.erro ? corpo.erro : `Erro do servidor (${resposta.status}).`);
    }
    mostrarResultado(corpo);
  } catch (e) {
    if (e.name === "AbortError") return;
    const rede = e instanceof TypeError;
    mostrarErro(rede ? "Não consegui falar com o servidor. Confira se o aplicativo está em execução." : e.message);
  } finally {
    if (controlador === meu) controlador = null;
  }
}

function mostrarErro(mensagem) {
  el.erroTexto.textContent = mensagem;
  mostrarEstado("erro");
}

function mostrarResultado(r) {
  const info = VEREDITOS[r.veredito] || VEREDITOS.incerto;

  el.veredito.dataset.tipo = r.veredito in VEREDITOS ? r.veredito : "incerto";
  el.vereditoIcone.innerHTML = info.icone; // SVG fixo definido neste arquivo
  el.vereditoTitulo.textContent = info.titulo;
  el.vereditoDetalhe.textContent = info.detalhe;

  const pontuacao = Number(r.pontuacao_ia);
  const limiar = Number(r.limiar);
  el.pontuacaoValor.textContent = formatarPercentual(pontuacao);
  el.medidorBarra.style.setProperty("--p", String(Math.round(pontuacao * 1000) / 10));
  el.medidorBarra.style.setProperty("--limiar", String(Math.round(limiar * 1000) / 10));
  el.medidorBarra.setAttribute(
    "aria-label",
    `Pontuação de IA: ${formatarPercentual(pontuacao)}. Limiar de decisão: ${formatarPercentual(limiar)}.`
  );

  el.avisos.replaceChildren();
  const avisos = Array.isArray(r.avisos) ? r.avisos : [];
  avisos.forEach((texto) => {
    const li = document.createElement("li");
    li.textContent = texto;
    el.avisos.appendChild(li);
  });
  el.avisos.hidden = avisos.length === 0;

  const partes = [];
  if (r.largura && r.altura) partes.push(`Original: ${r.largura}×${r.altura} px`);
  if (r.tempo_ms != null) partes.push(`Análise em ${r.tempo_ms} ms`);
  el.resultadoMeta.textContent = partes.join(" · ");

  mostrarEstado("resultado");
}

/* ---------- eventos de envio ---------- */

el.botaoEscolher.addEventListener("click", () => el.entrada.click());
el.botaoOutra.addEventListener("click", reiniciar);

el.entrada.addEventListener("change", () => {
  const arquivo = el.entrada.files && el.entrada.files[0];
  if (arquivo) analisar(arquivo);
});

["dragenter", "dragover"].forEach((nome) => {
  el.areaEnvio.addEventListener(nome, (ev) => {
    ev.preventDefault();
    el.areaEnvio.classList.add("arrastando");
  });
});
["dragleave", "drop"].forEach((nome) => {
  el.areaEnvio.addEventListener(nome, (ev) => {
    ev.preventDefault();
    el.areaEnvio.classList.remove("arrastando");
  });
});
el.areaEnvio.addEventListener("drop", (ev) => {
  const arquivo = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
  if (arquivo) analisar(arquivo);
});

// Evita que soltar uma imagem fora da área faça o navegador abrir o arquivo.
["dragover", "drop"].forEach((nome) => {
  window.addEventListener(nome, (ev) => ev.preventDefault());
});

document.addEventListener("paste", (ev) => {
  const itens = (ev.clipboardData && ev.clipboardData.items) || [];
  for (const item of itens) {
    if (item.kind === "file" && item.type.startsWith("image/")) {
      const arquivo = item.getAsFile();
      if (arquivo) {
        ev.preventDefault();
        analisar(arquivo);
        return;
      }
    }
  }
});

/* ---------- tema claro/escuro ---------- */

function temaAtual() {
  const forcado = document.documentElement.dataset.theme;
  if (forcado) return forcado;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function aplicarTema(tema) {
  document.documentElement.dataset.theme = tema;
  try {
    localStorage.setItem("tema", tema);
  } catch (_) {
    /* armazenamento indisponível: segue sem lembrar a escolha */
  }
}

try {
  const salvo = localStorage.getItem("tema");
  if (salvo === "light" || salvo === "dark") document.documentElement.dataset.theme = salvo;
} catch (_) {
  /* ignora */
}

el.botaoTema.addEventListener("click", () => aplicarTema(temaAtual() === "dark" ? "light" : "dark"));

/* ---------- informações do modelo ---------- */

function linhaInfo(rotulo, valor, numerico = false) {
  const linha = document.createElement("div");
  const dt = document.createElement("dt");
  const dd = document.createElement("dd");
  dt.textContent = rotulo;
  dd.textContent = valor;
  if (numerico) dd.className = "num"; // números não podem quebrar linha ("91,2" / "%")
  linha.append(dt, dd);
  return linha;
}

function pct(valor) {
  return typeof valor === "number" ? `${(valor * 100).toFixed(1).replace(".", ",")}%` : null;
}

async function carregarInfo() {
  try {
    const resposta = await fetch("/api/info");
    const info = await resposta.json();

    if (!info.modelo_carregado) {
      el.avisoModelo.textContent = info.erro || "O modelo ainda não foi carregado.";
      el.avisoModelo.hidden = false;
      el.botaoEscolher.disabled = true;
    } else if (info.aviso) {
      el.avisoModelo.textContent = info.aviso;
      el.avisoModelo.hidden = false;
    }

    const linhas = [["Status", info.modelo_carregado ? "pronto" : "indisponível"]];
    if (info.nome_modelo) linhas.push(["Arquitetura", info.nome_modelo]);
    if (info.dataset) linhas.push(["Dataset", info.dataset]);
    if (info.tamanho_entrada) linhas.push(["Entrada", `${info.tamanho_entrada}×${info.tamanho_entrada} px`, true]);
    const limpo = info.metricas_teste || {};
    const perturbado = info.metricas_teste_oficial || {};
    if (pct(limpo.acc_bal)) linhas.push(["Acurácia balanceada (teste limpo)", pct(limpo.acc_bal), true]);
    if (pct(limpo.auc)) linhas.push(["AUC (teste limpo)", pct(limpo.auc), true]);
    if (pct(perturbado.acc_bal)) linhas.push(["Acurácia balanceada (teste com perturbações)", pct(perturbado.acc_bal), true]);

    el.infoModelo.replaceChildren(...linhas.map(([r, v, n]) => linhaInfo(r, v, n)));
  } catch (_) {
    el.infoModelo.replaceChildren(linhaInfo("Status", "servidor indisponível"));
  }
}

mostrarEstado("vazio");
carregarInfo();
