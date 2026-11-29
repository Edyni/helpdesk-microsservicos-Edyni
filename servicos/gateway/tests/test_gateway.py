import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app


class ServicosFalsos:
    """Faz o papel dos serviços atrás do gateway."""

    def __init__(self):
        self.pedidos = []
        self.fora_do_ar = set()
        self.status = 200

    def responder(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        if pedido.url.port in self.fora_do_ar:
            raise httpx.ConnectError("fora do ar")
        return httpx.Response(self.status, json={"porta": pedido.url.port})


@pytest.fixture
def servicos():
    return ServicosFalsos()


@pytest.fixture
def cliente(servicos):
    with TestClient(app) as c:
        app.state.cliente = httpx.AsyncClient(transport=httpx.MockTransport(servicos.responder))
        yield c


@pytest.mark.parametrize("rota,porta", [
    ("/auth/login", 8002), ("/usuarios", 8002), ("/usuarios/4", 8002), ("/ativos", 8001),
    ("/chamados", 8003), ("/chamados/painel", 8003), ("/notificacoes", 8003),
])
def test_cada_rota_vai_para_o_servico_certo(cliente, servicos, rota, porta):
    assert cliente.get(rota).json()["porta"] == porta
    assert servicos.pedidos[0].url.path == rota


def test_repassa_metodo_corpo_parametros_e_token(cliente, servicos):
    cliente.patch("/chamados/1/status?x=1", headers={"Authorization": "Bearer abc"}, json={"status": "fechado"})
    pedido = servicos.pedidos[0]
    assert pedido.method == "PATCH" and pedido.url.query == b"x=1"
    assert pedido.headers["authorization"] == "Bearer abc" and b"fechado" in pedido.content


@pytest.mark.parametrize("status", [401, 403, 404, 422])
def test_devolve_a_resposta_do_servico(cliente, servicos, status):
    servicos.status = status
    assert cliente.get("/chamados").status_code == status


def test_servico_fora_do_ar_recebe_503_e_os_outros_continuam(cliente, servicos):
    servicos.fora_do_ar = {8001}
    r = cliente.get("/ativos")
    assert r.status_code == 503 and "Inventário" in r.json()["detail"]
    assert cliente.get("/usuarios").status_code == 200
    assert cliente.get("/chamados").status_code == 200


def test_saude_mostra_quem_esta_no_ar(cliente, servicos):
    servicos.fora_do_ar = {8001}
    assert cliente.get("/saude").json()["servicos"] == {"usuarios": "ok", "inventario": "fora do ar", "chamados": "ok"}


def test_nao_aceita_endereco_de_origem_inventado(cliente, servicos):
    cliente.post("/auth/login", headers={"X-Forwarded-For": "1.2.3.4"}, json={})
    assert servicos.pedidos[0].headers["x-forwarded-for"] != "1.2.3.4"


@pytest.mark.parametrize("rota", ["/docs", "/openapi.json", "/qualquer"])
def test_rota_desconhecida_nao_e_encaminhada(cliente, servicos, rota):
    assert cliente.get(rota).status_code == 404 and servicos.pedidos == []


@pytest.mark.parametrize("corpo", ["x" * 70000, (b"x" * 10000 for _ in range(7))])
def test_requisicao_grande_demais(cliente, servicos, corpo):
    assert cliente.post("/chamados", content=corpo).status_code == 413 and servicos.pedidos == []


@pytest.mark.parametrize("rota", ["/", "/app.js", "/estilo.css"])
def test_serve_a_tela(cliente, rota):
    assert cliente.get(rota).status_code == 200


def test_tela_escapa_o_html(cliente):
    js = cliente.get("/app.js").text
    assert "const esc =" in js and "onclick" not in js


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/")
    assert "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"