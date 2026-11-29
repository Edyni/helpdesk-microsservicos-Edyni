from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app import config
from app.usuarios.modelos import Usuario
from conftest import SENHA

EVA = {"nome": "Eva", "email": "eva@x.com", "perfil": "tecnico", "senha": "Forte1234"}


def fabricar_token(usuario_id, segredo=config.JWT_SEGREDO, algoritmo="HS256", minutos=5):
    agora = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(usuario_id), "perfil": "admin", "iss": config.JWT_EMISSOR, "iat": agora,
                       "exp": agora + timedelta(minutes=minutos)}, segredo, algorithm=algoritmo)


def test_saude_nao_exige_login(cliente):
    assert cliente.get("/saude").json()["status"] == "ok"


# ---------- login e token ----------

def test_login_devolve_token_com_id_e_perfil(cliente, contas):
    token = contas["carla"]["headers"]["Authorization"].removeprefix("Bearer ")
    dados = jwt.decode(token, config.JWT_SEGREDO, algorithms=["HS256"], issuer=config.JWT_EMISSOR)
    assert dados["sub"] == str(contas["carla"]["id"]) and dados["perfil"] == "tecnico"


@pytest.mark.parametrize("rota", ["/usuarios", "/usuarios/1", "/auth/eu"])
def test_rotas_exigem_login(cliente, rota):
    assert cliente.get(rota).status_code == 401


@pytest.mark.parametrize("email", ["ana@x.com", "ninguem@x.com"])
def test_login_errado_tem_sempre_a_mesma_mensagem(cliente, contas, email):
    r = cliente.post("/auth/login", json={"email": email, "senha": "errada123"})
    assert r.status_code == 401 and r.json()["detail"] == "E-mail ou senha inválidos."


def test_bloqueio_apos_varias_senhas_erradas(cliente, contas):
    for _ in range(config.LOGIN_MAX_FALHAS):
        cliente.post("/auth/login", json={"email": "ana@x.com", "senha": "errada123"})
    assert cliente.post("/auth/login", json={"email": "ana@x.com", "senha": SENHA}).status_code == 429


@pytest.mark.parametrize("opcoes", [
    {"segredo": "segredo-de-outra-pessoa-com-mais-de-32-caracteres"},
    {"segredo": None, "algoritmo": "none"},
    {"minutos": -1},
])
def test_token_falso_ou_vencido_recebe_401(cliente, contas, opcoes):
    token = fabricar_token(contas["admin"]["id"], **opcoes)
    assert cliente.get("/auth/eu", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_usuario_desativado_perde_o_acesso(cliente, sessao, contas):
    with sessao() as db:
        db.get(Usuario, contas["ana"]["id"]).ativo = False
        db.commit()
    assert cliente.get("/auth/eu", headers=contas["ana"]["headers"]).status_code == 401


# ---------- usuários ----------

def test_admin_cria_usuario_sem_devolver_a_senha(cliente, contas):
    r = cliente.post("/usuarios", headers=contas["admin"]["headers"], json=EVA)
    assert r.status_code == 201
    assert "senha" not in r.json() and "senha_hash" not in r.json()


@pytest.mark.parametrize("quem", ["ana", "carla"])
def test_so_admin_cria_usuario(cliente, contas, quem):
    assert cliente.post("/usuarios", headers=contas[quem]["headers"], json=EVA).status_code == 403


@pytest.mark.parametrize("mudanca", [{"email": "ANA@x.com"}, {"senha": "abcdefgh"}, {"extra": "x"}])
def test_dados_invalidos_sao_recusados(cliente, contas, mudanca):
    assert cliente.post("/usuarios", headers=contas["admin"]["headers"], json={**EVA, **mudanca}).status_code == 422


def test_senha_guardada_com_hash(sessao, contas):
    with sessao() as db:
        usuario = db.get(Usuario, contas["ana"]["id"])
    assert SENHA not in usuario.senha_hash and usuario.senha_hash.startswith("scrypt$")


def test_lista_publica_nao_mostra_email(cliente, contas):
    lista = cliente.get("/usuarios", headers=contas["ana"]["headers"]).json()
    assert len(lista) == 3 and all("email" not in u for u in lista)


def test_obter_usuario_mostra_o_perfil(cliente, contas):
    r = cliente.get(f"/usuarios/{contas['carla']['id']}", headers=contas["ana"]["headers"])
    assert r.json()["perfil"] == "tecnico" and "email" not in r.json()


def test_usuario_inexistente_recebe_404(cliente, contas):
    assert cliente.get("/usuarios/99", headers=contas["ana"]["headers"]).status_code == 404


# ---------- proteções HTTP ----------

def test_requisicao_grande_demais(cliente):
    r = cliente.post("/auth/login", content="x" * 70000, headers={"Content-Type": "application/json"})
    assert r.status_code == 413


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/saude")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"