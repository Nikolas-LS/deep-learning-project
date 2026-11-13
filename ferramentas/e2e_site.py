"""Teste de interface do site no Edge (headless) com Playwright. Normalmente chamado por testar_site.ps1.

Uso: python e2e_site.py <pasta_imgs> <pasta_saida> [url_com_modelo] [url_sem_modelo] [url_modelo_inconsistente]
Precisa de 3 servidores no ar: um com modelo (5057), um sem modelo (5058) e um com modelo "inconsistente" (5059).
Gera capturas de tela em <pasta_saida>. A política de segurança (CSP) do site fica ativa durante o teste.
"""
import base64
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

IMGS = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
URL = sys.argv[3] if len(sys.argv) > 3 else "http://127.0.0.1:5057"
URL_VAZIO = sys.argv[4] if len(sys.argv) > 4 else "http://127.0.0.1:5058"
URL_ERRADO = sys.argv[5] if len(sys.argv) > 5 else "http://127.0.0.1:5059"

resultados = []


def checar(nome, condicao, detalhe=""):
    resultados.append((nome, bool(condicao), detalhe))
    print(("  [OK]   " if condicao else "  [FALHA]"), nome, f"-> {detalhe}" if detalhe else "")


def mock(pagina, corpo, status=200):
    pagina.route("**/api/analisar", lambda r: r.fulfill(status=status, content_type="application/json", body=json.dumps(corpo)))


def arquivo_js(pagina, caminho):
    """Cria um DataTransfer com o arquivo (para simular arrastar/colar)."""
    dados = base64.b64encode(Path(caminho).read_bytes()).decode()
    return pagina.evaluate_handle(
        """([b64, nome, tipo]) => {
            const bin = atob(b64); const u8 = new Uint8Array(bin.length);
            for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
            const dt = new DataTransfer(); dt.items.add(new File([u8], nome, {type: tipo})); return dt; }""",
        [dados, Path(caminho).name, "image/jpeg"],
    )


with sync_playwright() as p:
    nav = p.chromium.launch(channel="msedge", headless=True)

    def nova_pagina(largura=1280, altura=900, esquema="light"):
        ctx = nav.new_context(viewport={"width": largura, "height": altura}, color_scheme=esquema, locale="pt-BR")
        pg = ctx.new_page()
        pg.problemas = []
        pg.on("pageerror", lambda e: pg.problemas.append(f"pageerror: {e}"))
        pg.on("console", lambda m: pg.problemas.append(f"console.{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        return ctx, pg

    # ---------- 1) carga inicial: claro / escuro / celular ----------
    print("\n1) Carga inicial")
    for rotulo, (w, h, esq) in {"claro": (1280, 900, "light"), "escuro": (1280, 900, "dark"), "celular": (390, 844, "light")}.items():
        ctx, pg = nova_pagina(w, h, esq)
        pg.goto(URL)
        pg.wait_for_selector("#info-modelo >> text=pronto")
        pg.screenshot(path=str(OUT / f"01_inicial_{rotulo}.png"), full_page=True)
        status = pg.inner_text("#info-modelo")
        checar(f"[{rotulo}] info do modelo carregada", "pronto" in status, status.replace("\n", " | ")[:120])
        sem_rolagem = pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        checar(f"[{rotulo}] sem rolagem horizontal", sem_rolagem)
        checar(f"[{rotulo}] sem erros no console", not pg.problemas, "; ".join(pg.problemas)[:200])
        ctx.close()

    # ---------- 2) upload real (modelo falso) ----------
    print("\n2) Fluxo completo com a API real")
    ctx, pg = nova_pagina()
    pg.goto(URL)
    pg.set_input_files("#arquivo", str(IMGS / "sdxl.jpg"))
    pg.wait_for_selector("#resultado:not([hidden])", timeout=15000)
    pg.screenshot(path=str(OUT / "02_resultado_api_real.png"), full_page=True)
    checar("previa carregada", pg.evaluate("document.getElementById('previa').naturalWidth") > 0)
    checar("area de envio escondida", not pg.is_visible("#area-envio"))
    checar("veredito e pontuacao preenchidos", pg.inner_text("#veredito-titulo") != "" and "%" in pg.inner_text("#pontuacao-valor"),
           f"{pg.inner_text('#veredito-titulo')} / {pg.inner_text('#pontuacao-valor')} / {pg.inner_text('#resultado-meta')}")
    pg.click("#botao-outra")
    checar("'Analisar outra imagem' volta ao inicio", pg.is_visible("#area-envio") and not pg.is_visible("#analise"))
    checar("sem erros no console", not pg.problemas, "; ".join(pg.problemas)[:200])
    ctx.close()

    # ---------- 3) os 3 vereditos (API simulada) ----------
    print("\n3) Os três vereditos (API simulada) + avisos")
    casos = {
        "ia": {"veredito": "ia", "pontuacao_ia": 0.93, "limiar": 0.5, "largura": 1024, "altura": 1024, "avisos": [], "tempo_ms": 48},
        "real": {"veredito": "real", "pontuacao_ia": 0.04, "limiar": 0.5, "largura": 4032, "altura": 3024, "avisos": [], "tempo_ms": 130},
        "incerto": {"veredito": "incerto", "pontuacao_ia": 0.52, "limiar": 0.5, "largura": 200, "altura": 150,
                    "avisos": ["Imagem de baixa resolução: a confiabilidade do resultado pode ser menor."], "tempo_ms": 9},
    }
    for tipo, corpo in casos.items():
        for esq in ("light", "dark"):
            ctx, pg = nova_pagina(1100, 860, esq)
            mock(pg, corpo)
            pg.goto(URL)
            pg.set_input_files("#arquivo", str(IMGS / "real.jpg"))
            pg.wait_for_selector("#resultado:not([hidden])")
            pg.wait_for_timeout(700)  # termina a animação da barra
            pg.screenshot(path=str(OUT / f"03_veredito_{tipo}_{esq}.png"), full_page=True)
            if esq == "light":
                checar(f"veredito '{tipo}' mostrado", pg.get_attribute("#veredito", "data-tipo") == tipo, pg.inner_text("#veredito-titulo"))
                if tipo == "incerto":
                    checar("aviso de baixa resolução exibido", pg.is_visible("#avisos"), pg.inner_text("#avisos"))
                largura_barra = pg.evaluate("getComputedStyle(document.querySelector('.medidor__preenchimento')).width")
                checar(f"barra proporcional à pontuação ({tipo})", float(largura_barra.replace('px', '')) > 0, largura_barra)
            ctx.close()

    # ---------- 4) erros ----------
    print("\n4) Erros")
    ctx, pg = nova_pagina()
    pg.goto(URL)
    pg.set_input_files("#arquivo", str(IMGS / "doc.pdf"))  # barrado no navegador, sem chamar o servidor
    pg.wait_for_selector("#erro:not([hidden])")
    checar("PDF barrado no cliente", "Formato não suportado" in pg.inner_text("#erro-texto"), pg.inner_text("#erro-texto"))
    pg.screenshot(path=str(OUT / "04_erro_formato.png"), full_page=True)
    pg.click("#botao-outra")

    pg.set_input_files("#arquivo", str(IMGS / "texto.jpg"))  # passa no cliente, o servidor recusa (400)
    pg.wait_for_selector("#erro:not([hidden])")
    checar("arquivo corrompido recusado pelo servidor", "Não consegui abrir" in pg.inner_text("#erro-texto"), pg.inner_text("#erro-texto"))
    pg.click("#botao-outra")

    pg.set_input_files("#arquivo", str(IMGS / "grande_acima_10mb.png"))  # barrado no cliente pelo tamanho
    pg.wait_for_selector("#erro:not([hidden])")
    checar("arquivo > 10 MB barrado no cliente", "limite" in pg.inner_text("#erro-texto"), pg.inner_text("#erro-texto"))
    pg.click("#botao-outra")

    mock(pg, {"erro": "Erro interno ao analisar a imagem."}, status=500)
    pg.set_input_files("#arquivo", str(IMGS / "real.jpg"))
    pg.wait_for_selector("#erro:not([hidden])")
    checar("erro 500 do servidor exibido", "Erro interno" in pg.inner_text("#erro-texto"), pg.inner_text("#erro-texto"))
    ctx.close()

    ctx, pg = nova_pagina()
    pg.goto(URL)
    pg.route("**/api/analisar", lambda r: r.abort())
    pg.set_input_files("#arquivo", str(IMGS / "real.jpg"))
    pg.wait_for_selector("#erro:not([hidden])")
    checar("servidor fora do ar -> mensagem amigavel", "servidor" in pg.inner_text("#erro-texto"), pg.inner_text("#erro-texto"))
    ctx.close()

    # ---------- 5) arrastar, colar e tema ----------
    print("\n5) Arrastar e soltar, colar, tema")
    ctx, pg = nova_pagina()
    mock(pg, casos["ia"])
    pg.goto(URL)
    dt = arquivo_js(pg, IMGS / "sd3.jpg")
    pg.dispatch_event("#area-envio", "dragenter", {"dataTransfer": dt})
    checar("destaque ao arrastar por cima", "arrastando" in (pg.get_attribute("#area-envio", "class") or ""))
    pg.screenshot(path=str(OUT / "05_arrastando.png"))
    pg.dispatch_event("#area-envio", "drop", {"dataTransfer": dt})
    pg.wait_for_selector("#resultado:not([hidden])")
    checar("soltar imagem analisa", pg.get_attribute("#veredito", "data-tipo") == "ia")
    pg.click("#botao-outra")

    dt2 = arquivo_js(pg, IMGS / "midjourney.jpg")
    pg.evaluate("dt => document.dispatchEvent(new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}))", dt2)
    pg.wait_for_selector("#resultado:not([hidden])")
    checar("colar imagem (Ctrl+V) analisa", pg.get_attribute("#veredito", "data-tipo") == "ia")

    antes = pg.evaluate("getComputedStyle(document.body).backgroundColor")
    pg.click("#alternar-tema")
    depois = pg.evaluate("getComputedStyle(document.body).backgroundColor")
    checar("botão de tema alterna cores", antes != depois, f"{antes} -> {depois} (data-theme={pg.evaluate('document.documentElement.dataset.theme')})")
    checar("sem erros no console", not pg.problemas, "; ".join(pg.problemas)[:200])
    ctx.close()

    # ---------- 6) teclado ----------
    print("\n6) Acessibilidade básica")
    ctx, pg = nova_pagina()
    pg.goto(URL)
    pg.keyboard.press("Tab"); pg.keyboard.press("Tab"); pg.keyboard.press("Tab")
    foco = pg.evaluate("document.activeElement?.id || document.activeElement?.className")
    checar("Tab chega ao botão 'Escolher imagem'", foco == "botao-escolher", str(foco))
    checar("lang=pt-BR e título", pg.evaluate("document.documentElement.lang") == "pt-BR" and "Detector" in pg.title(), pg.title())
    ctx.close()

    # ---------- 7) sem modelo ----------
    print("\n7) Servidor sem modelo")
    ctx, pg = nova_pagina()
    pg.goto(URL_VAZIO)
    pg.wait_for_selector("#aviso-modelo:not([hidden])")
    pg.screenshot(path=str(OUT / "07_sem_modelo.png"), full_page=True)
    checar("banner de modelo ausente", "Modelo não encontrado" in pg.inner_text("#aviso-modelo"), pg.inner_text("#aviso-modelo")[:90])
    checar("botão de escolher desabilitado", pg.is_disabled("#botao-escolher"))
    ctx.close()

    # ---------- 8) modelo que responde diferente do treino ----------
    print("\n8) Aviso de inconsistência do modelo")
    ctx, pg = nova_pagina()
    pg.goto(URL_ERRADO)
    pg.wait_for_selector("#aviso-modelo:not([hidden])")
    pg.screenshot(path=str(OUT / "08_aviso_inconsistencia.png"), full_page=True)
    checar("banner de inconsistência exibido", "responde de forma diferente" in pg.inner_text("#aviso-modelo"), pg.inner_text("#aviso-modelo")[:80])
    checar("site continua utilizável (botão habilitado)", not pg.is_disabled("#botao-escolher"))
    ctx.close()

    ctx, pg = nova_pagina()
    pg.goto(URL)
    pg.wait_for_selector("#info-modelo >> text=pronto")
    checar("modelo consistente: sem banner", not pg.is_visible("#aviso-modelo"))
    ctx.close()

    nav.close()

falhas = [r for r in resultados if not r[1]]
print(f"\n=== {len(resultados) - len(falhas)}/{len(resultados)} verificações OK ===")
for nome, _, det in falhas:
    print("FALHOU:", nome, det)
sys.exit(1 if falhas else 0)
