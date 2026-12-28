"""Gera carrossel estilo 'tweet' (1080x1350 PNG) para @wesleyvitor.ecom.

Uso: python3 scripts/gerar_tweet.py post.json pasta_saida

post.json = {"slides": [{"paras": ["texto com <b>negrito</b>", ...],
                         "visual": "<html opcional: gráfico, ilustração, <img src='data:...'>>",
                         "fonte": "texto opcional de fonte, rodapé"}]}
"""
import asyncio, base64, io, json, re, sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from playwright.async_api import async_playwright

RAIZ = Path(__file__).resolve().parent.parent
NOME, HANDLE = "Wesley Vitor", "@wesleyvitor.ecom"
FOTO = base64.b64encode((RAIZ / "assets" / "foto.png").read_bytes()).decode()

# tema sempre escuro; o que varia é a montagem
ESTILOS = ("base", "destaque", "numero", "foto")

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
body{width:1080px;height:1350px;background:#fff;font-family:'Inter',sans-serif;color:#0f1419}
.s{width:1080px;height:1350px;padding:0 110px;display:flex;flex-direction:column;justify-content:center;position:relative}
.hd{display:flex;align-items:center;gap:30px;margin-bottom:56px}
.av{width:150px;height:150px;border-radius:50%;overflow:hidden;flex-shrink:0}
.av img{width:100%;height:100%;object-fit:cover;transform:scale(1.06)}
.nm{font-weight:800;font-size:52px;letter-spacing:-.5px}
.hn{font-size:44px;color:#536471;margin-top:4px}
.t p{font-size:62px;line-height:1.28;letter-spacing:-.8px;margin-bottom:48px}
.t p:last-child{margin-bottom:0}
.t b{font-weight:800}
.v .t p{font-size:52px;margin-bottom:34px}
.vis{margin-top:48px}
.fonte{position:absolute;left:110px;right:110px;bottom:60px;font-size:24px;color:#8b98a5}
/* tema escuro fixo */
body,.s{background:#0b0f14;color:#f2f4f5}
.hn{color:#8b98a5}
.t b{color:#4da3ff}
.destaque .vis{margin-top:36px}
.destaque .vis img{width:100%;height:500px;object-fit:contain}
.destaque .t p{font-size:48px}
.destaque .hd{margin-bottom:36px}
.numero .t p{font-size:50px;margin-bottom:28px}
.numero .hd{margin-bottom:40px}
.big{font-size:200px;font-weight:900;letter-spacing:-8px;color:#4da3ff;line-height:1;margin-top:60px;white-space:nowrap}
.leg{font-size:44px;color:#8b98a5;margin-top:12px}
.foto{padding:0 70px;justify-content:flex-end;padding-bottom:130px;background-size:cover;background-position:center}
.foto .card{background:#0b0f14;border-radius:44px;padding:56px;box-shadow:0 30px 70px rgba(0,0,0,.5)}
.foto .t p{font-size:52px}
.foto .hd{margin-bottom:36px}
.foto .fonte{left:70px;right:70px;color:#fff}
"""

def recortar(html):
    """Tira o fundo branco das ilustrações <img data:...> (o tema é escuro).
    Precisa de: pip install "rembg[cpu]" opencv-python-headless (baixa o modelo na 1ª vez)."""
    def troca(m):
        from rembg import new_session, remove
        orig = Image.open(io.BytesIO(base64.b64decode(m.group(1))))
        if "A" in orig.getbands() and orig.getchannel("A").getextrema()[0] < 255:
            return m.group(0)  # já vem sem fundo: recortar de novo estraga
        im = orig.convert("RGB")
        out = remove(im, session=new_session("isnet-general-use"))
        # produto branco sai meio transparente: firma o miolo e mantém a borda suave
        out.putalpha(out.getchannel("A").point(lambda a: max(0, min(255, (a - 64) * 4))))
        # fundo branco puro ligado à borda é sempre fundo (tira "fumaça" que sobra no recorte)
        claro = (np.array(im).min(axis=2) >= 252).astype(np.uint8)
        _, rot = cv2.connectedComponents(claro, connectivity=4)
        borda = np.unique(np.concatenate([rot[0], rot[-1], rot[:, 0], rot[:, -1]]))
        alfa = np.array(out.getchannel("A"))
        alfa[np.isin(rot, borda[borda != 0])] = 0
        out.putalpha(Image.fromarray(alfa))
        buf = io.BytesIO()
        out.save(buf, "PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return re.sub(r"data:image/[a-z]+;base64,([A-Za-z0-9+/=]+)", troca, html)

def slide(s, estilo="base"):
    """estilo (montagem): base (imagem embaixo do texto)
    | destaque (um objeto grande) | numero (s["numero"], s["legenda_numero"])
    | foto (s["fundo"], caminho relativo à raiz do repo)."""
    if estilo not in ESTILOS:
        raise ValueError(f"estilo desconhecido: {estilo}")
    ps = "".join(f"<p>{p}</p>" for p in s["paras"])
    visual = s.get("visual", "")
    visual = recortar(visual)
    vis = f'<div class="vis">{visual}</div>' if s.get("visual") else ""
    fonte = f'<div class="fonte">Fonte: {s["fonte"]}</div>' if s.get("fonte") else ""
    cls = "s v" if s.get("visual") else "s"
    corpo = f"""<div class="hd"><div class="av"><img src="data:image/png;base64,{FOTO}"></div>
<div><div class="nm">{NOME}</div><div class="hn">{HANDLE}</div></div></div><div class="t">{ps}</div>{vis}"""
    fundo = ""
    if estilo == "numero":
        corpo += f'<div class="big">{s["numero"]}</div><div class="leg">{s.get("legenda_numero", "")}</div>'
    if estilo == "foto":
        corpo = f'<div class="card">{corpo}</div>'
    if estilo == "foto":
        img = base64.b64encode((RAIZ / s["fundo"]).read_bytes()).decode()
        fundo = (' style="background-image:linear-gradient(rgba(0,0,0,.05) 40%,rgba(0,0,0,.75)),'
                 f'url(data:image/jpeg;base64,{img})"')
    return f'<div class="{cls} {estilo}"{fundo}>{corpo}{fonte}</div>'

async def main(post, out):
    out.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1080, "height": 1350})
        for k, s in enumerate(post["slides"], 1):
            await pg.set_content(f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{slide(s, s.get("estilo", post.get("estilo", "base")))}</body></html>")
            await pg.wait_for_timeout(150)
            await pg.screenshot(path=str(out / f"slide_{k:02d}.png"))
        await b.close()
    print(len(post["slides"]), "slides em", out)

if __name__ == "__main__":
    asyncio.run(main(json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])))
