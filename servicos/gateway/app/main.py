"""API Gateway: a única porta de entrada do HelpDesk.

Serve a tela e encaminha cada rota para o serviço certo. Não tem banco, não
tem o JWT_SEGREDO e não confere o token: repassa, e cada serviço confere.
"""
import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from app.config import TAMANHO_MAXIMO_REQUISICAO
from app.seguranca_http import CabecalhosDeSeguranca

WEB = Path(__file__).parent / "web"

SERVICOS = {
    "usuarios": os.getenv("URL_USUARIOS", "http://localhost:8002"),
    "inventario": os.getenv("URL_INVENTARIO", "http://localhost:8001"),
    "chamados": os.getenv("URL_CHAMADOS", "http://localhost:8003"),
}

# Começo do endereço -> (serviço que responde, nome para mostrar à pessoa)
ROTAS = {
    "auth": ("usuarios", "Usuários"),
    "usuarios": ("usuarios", "Usuários"),
    "ativos": ("inventario", "Inventário"),
    "chamados": ("chamados", "Chamados"),
    "notificacoes": ("chamados", "Chamados"),
}

# Maior que o limite do Chamados (3 s), para o erro dele chegar primeiro
TEMPO_LIMITE_SEGUNDOS = 10

# Só estes cabeçalhos passam de um lado para o outro
CABECALHOS_IDA = ("authorization", "content-type", "accept")
CABECALHOS_VOLTA = ("content-type", "www-authenticate")


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    async with httpx.AsyncClient(timeout=TEMPO_LIMITE_SEGUNDOS) as cliente:
        app.state.cliente = cliente
        yield


app = FastAPI(title="HelpDesk TI · Gateway", lifespan=ciclo_de_vida, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CabecalhosDeSeguranca)


@app.get("/")
def tela_inicial():
    return FileResponse(WEB / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(WEB / "app.js", media_type="text/javascript")


@app.get("/estilo.css")
def estilo():
    return FileResponse(WEB / "estilo.css", media_type="text/css")


@app.get("/saude")
async def saude(request: Request):
    """Mostra quais serviços estão no ar."""
    async def consultar(url: str) -> str:
        try:
            resposta = await request.app.state.cliente.get(f"{url}/saude", timeout=2)
            return "ok" if resposta.status_code == 200 else "fora do ar"
        except httpx.RequestError:
            return "fora do ar"

    situacoes = await asyncio.gather(*(consultar(url) for url in SERVICOS.values()))
    return {"servico": "gateway", "status": "ok", "servicos": dict(zip(SERVICOS, situacoes))}


@app.api_route("/{caminho:path}", methods=["GET", "POST", "PATCH"])
async def encaminhar(caminho: str, request: Request):
    """Repassa a requisição para o serviço dono da rota."""
    destino = ROTAS.get(caminho.split("/")[0])
    if destino is None:
        return JSONResponse(status_code=404, content={"detail": "Rota não encontrada."})
    servico, nome = destino

    corpo = b""
    async for parte in request.stream():
        corpo += parte
        if len(corpo) > TAMANHO_MAXIMO_REQUISICAO:
            return JSONResponse(status_code=413, content={"detail": "Requisição grande demais."})

    cabecalhos = {c: request.headers[c] for c in CABECALHOS_IDA if c in request.headers}
    # Diz de onde veio o pedido (usado no bloqueio de login). Nunca copia o valor
    # enviado pela pessoa: senão, bastaria inventar um endereço para fugir do bloqueio.
    cabecalhos["x-forwarded-for"] = request.client.host if request.client else "-"

    url = httpx.URL(SERVICOS[servico]).copy_with(path=request.url.path, query=request.url.query.encode())
    try:
        resposta = await request.app.state.cliente.request(request.method, url, content=corpo, headers=cabecalhos)
    except httpx.RequestError:
        return JSONResponse(
            status_code=503, content={"detail": f"O serviço de {nome} está indisponível. Tente de novo em instantes."}
        )
    volta = {c: resposta.headers[c] for c in CABECALHOS_VOLTA if c in resposta.headers}
    return Response(content=resposta.content, status_code=resposta.status_code, headers=volta)