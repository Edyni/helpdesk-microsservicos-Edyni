from datetime import datetime

import httpx
import pytest

from conftest import ANA, CARLA, cabecalho


def abrir(cliente, h, **extra):
    return cliente.post("/chamados", headers=h, json={"titulo": "PC não liga", "descricao": "Nada acontece", "prioridade": "alta", **extra})


def atribuir(cliente, h, cid, tecnico_id=CARLA):
    return cliente.patch(f"/chamados/{cid}/atribuir", headers=h, json={"tecnico_id": tecnico_id})


def mudar(cliente, h, cid, status):
    return cliente.patch(f"/chamados/{cid}/status", headers=h, json={"status": status})


def test_saude_nao_exige_login(cliente):
    assert cliente.get("/saude").json()["status"] == "ok"


# ---------- regras ----------

@pytest.mark.parametrize("prioridade,horas", [("critica", 4), ("alta", 8), ("media", 24), ("baixa", 72)])
def test_abrir_calcula_sla_e_notifica(cliente, ana, prioridade, horas):
    c = abrir(cliente, ana, prioridade=prioridade).json()
    assert c["solicitante_id"] == ANA
    prazo = datetime.fromisoformat(c["prazo_sla"]) - datetime.fromisoformat(c["criado_em"])
    assert prazo.total_seconds() == horas * 3600
    assert cliente.get("/notificacoes", headers=ana).json()[0]["tipo"] == "ChamadoAberto"


def test_fluxo_completo_de_status(cliente, ana, carla):
    cid = abrir(cliente, ana, ativo_id=1).json()["id"]
    assert atribuir(cliente, carla, cid).json()["status"] == "em_atendimento"
    assert cliente.get("/notificacoes", headers=carla).json()[0]["tipo"] == "ChamadoAtribuido"
    assert mudar(cliente, carla, cid, "resolvido").status_code == 200
    assert cliente.get("/notificacoes", headers=ana).json()[-1]["tipo"] == "ChamadoResolvido"
    assert mudar(cliente, ana, cid, "fechado").json()["status"] == "fechado"
    r = cliente.post(f"/chamados/{cid}/comentarios", headers=ana, json={"texto": "oi"})
    assert r.status_code == 422  # fechado não recebe comentário


def test_solicitante_reabre_chamado_resolvido(cliente, ana, carla):
    cid = abrir(cliente, ana).json()["id"]
    atribuir(cliente, carla, cid)
    mudar(cliente, carla, cid, "resolvido")
    assert mudar(cliente, ana, cid, "em_atendimento").json()["status"] == "em_atendimento"


@pytest.mark.parametrize("status", ["fechado", "em_atendimento"])
def test_transicao_invalida_ou_sem_tecnico(cliente, ana, carla, status):
    cid = abrir(cliente, ana).json()["id"]
    assert mudar(cliente, carla, cid, status).status_code == 422


def test_comentar_usa_o_usuario_logado(cliente, ana, carla):
    cid = abrir(cliente, ana).json()["id"]
    r = cliente.post(f"/chamados/{cid}/comentarios", headers=carla, json={"texto": "Verificando a fonte."})
    assert r.status_code == 201 and r.json()["autor_id"] == CARLA
    assert len(cliente.get(f"/chamados/{cid}", headers=ana).json()["comentarios"]) == 1


def test_painel(cliente, ana, carla):
    abrir(cliente, ana)
    abrir(cliente, ana)
    p = cliente.get("/chamados/painel", headers=carla).json()
    assert p["total"] == 2 and p["por_status"] == {"aberto": 2}


# ---------- conversa com os outros serviços ----------

def test_repassa_o_token_e_usa_tempo_limite(cliente, ana, rede):
    assert abrir(cliente, ana, ativo_id=1).status_code == 201
    pedido = rede.pedidos[0]
    assert pedido["url"].endswith("/ativos/1") and pedido["headers"] == ana and pedido["timeout"] > 0


def test_ativo_inexistente(cliente, ana):
    assert abrir(cliente, ana, ativo_id=999).status_code == 404


def test_so_tecnico_existente_pode_ser_atribuido(cliente, ana, carla):
    cid = abrir(cliente, ana).json()["id"]
    assert atribuir(cliente, carla, cid, ANA).status_code == 422
    assert atribuir(cliente, carla, cid, 99).status_code == 404


@pytest.mark.parametrize("falha", [httpx.ConnectError("fora do ar"), httpx.ReadTimeout("demorou")])
def test_inventario_fora_do_ar_recebe_503_e_nao_grava(cliente, ana, rede, falha):
    rede.falha = falha
    r = abrir(cliente, ana, ativo_id=1)
    assert r.status_code == 503 and "Inventário" in r.json()["detail"]
    assert cliente.get("/chamados", headers=ana).json() == []
    assert abrir(cliente, ana).status_code == 201  # sem equipamento, continua funcionando


def test_usuarios_fora_do_ar_recebe_503_e_nao_muda_o_chamado(cliente, ana, carla, rede):
    cid = abrir(cliente, ana).json()["id"]
    rede.falha = httpx.ConnectError("fora do ar")
    r = atribuir(cliente, carla, cid)
    assert r.status_code == 503 and "Usuários" in r.json()["detail"]
    c = cliente.get(f"/chamados/{cid}", headers=ana).json()
    assert c["status"] == "aberto" and c["tecnico_id"] is None


@pytest.mark.parametrize("recebido,esperado", [(500, 503), (401, 401)])
def test_resposta_de_erro_do_outro_servico(cliente, ana, rede, recebido, esperado):
    rede.status = recebido
    assert abrir(cliente, ana, ativo_id=1).status_code == esperado


# ---------- segurança ----------

@pytest.mark.parametrize("rota", ["/chamados", "/chamados/painel", "/chamados/1", "/notificacoes"])
def test_rotas_exigem_login(cliente, rota):
    assert cliente.get(rota).status_code == 401


@pytest.mark.parametrize("opcoes", [
    {"segredo": "segredo-de-outra-pessoa-com-mais-de-32-caracteres"},
    {"segredo": None, "algoritmo": "none"},
    {"minutos": -1},
])
def test_token_falso_ou_vencido_recebe_401(cliente, opcoes):
    assert cliente.get("/chamados", headers=cabecalho(1, "admin", **opcoes)).status_code == 401


def test_solicitante_nao_ve_chamado_de_outra_pessoa(cliente, ana, bia):
    cid = abrir(cliente, ana).json()["id"]
    assert cliente.get(f"/chamados/{cid}", headers=bia).status_code == 404
    assert cliente.get("/chamados", headers=bia).json() == []


def test_solicitante_nao_atribui_nem_resolve(cliente, ana):
    cid = abrir(cliente, ana).json()["id"]
    assert atribuir(cliente, ana, cid).status_code == 403
    assert mudar(cliente, ana, cid, "em_atendimento").status_code == 403


def test_notificacoes_sao_so_do_proprio_usuario(cliente, ana, bia):
    abrir(cliente, ana)
    assert cliente.get("/notificacoes", headers=bia).json() == []


@pytest.mark.parametrize("extra", [{"solicitante_id": 3}, {"titulo": "x" * 500}])
def test_campo_extra_ou_grande_demais_e_recusado(cliente, ana, extra):
    assert abrir(cliente, ana, **extra).status_code == 422


def test_nao_da_para_comentar_em_nome_de_outro(cliente, ana):
    cid = abrir(cliente, ana).json()["id"]
    r = cliente.post(f"/chamados/{cid}/comentarios", headers=ana, json={"texto": "oi", "autor_id": CARLA})
    assert r.status_code == 422


def test_texto_com_html_e_guardado_como_texto(cliente, ana):
    assert abrir(cliente, ana, titulo="<script>alert(1)</script>").json()["titulo"] == "<script>alert(1)</script>"


def test_requisicao_grande_demais(cliente, ana):
    r = cliente.post("/chamados", headers={**ana, "Content-Type": "application/json"}, content="x" * 70000)
    assert r.status_code == 413


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/saude")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"