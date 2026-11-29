import os

# Antes de importar o serviço: segredo de teste e sem dados de exemplo
os.environ["JWT_SEGREDO"] = "segredo-so-para-os-testes-com-mais-de-32-caracteres"
os.environ["DADOS_EXEMPLO"] = "0"

from datetime import datetime, timedelta, timezone  # noqa: E402

import httpx  # noqa: E402
import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app import clientes  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402

ANA, BIA, CARLA = 2, 3, 4


def cabecalho(usuario_id: int, perfil: str, segredo: str = os.environ["JWT_SEGREDO"],
              minutos: int = 5, algoritmo: str = "HS256") -> dict:
    """Faz um token igual ao que o login (serviço de Usuários) entrega."""
    agora = datetime.now(timezone.utc)
    dados = {"sub": str(usuario_id), "perfil": perfil, "iat": agora,
             "exp": agora + timedelta(minutes=minutos), "iss": "helpdesk-ti"}
    return {"Authorization": "Bearer " + jwt.encode(dados, segredo, algorithm=algoritmo)}


@pytest.fixture
def cliente():
    """Banco novo, em memória, para cada teste."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def db_de_teste():
        db = Sessao()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = db_de_teste
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


class RedeFalsa:
    """Faz o papel dos serviços de Usuários e de Inventário."""

    def __init__(self):
        self.falha = None      # um erro de rede para simular
        self.status = None     # um código de resposta para simular
        self.pedidos = []

    def get(self, url, headers, timeout):
        self.pedidos.append({"url": url, "headers": headers, "timeout": timeout})
        if self.falha:
            raise self.falha
        if self.status:
            return httpx.Response(self.status, json={})
        respostas = {"/ativos/1": {"id": 1}, f"/usuarios/{ANA}": {"id": ANA, "perfil": "solicitante"},
                     f"/usuarios/{CARLA}": {"id": CARLA, "perfil": "tecnico"}}
        corpo = respostas.get(httpx.URL(url).path)
        return httpx.Response(200 if corpo else 404, json=corpo or {})


@pytest.fixture(autouse=True)
def rede(monkeypatch):
    falsa = RedeFalsa()
    monkeypatch.setattr(clientes.httpx, "get", falsa.get)
    return falsa


@pytest.fixture
def ana():
    return cabecalho(ANA, "solicitante")


@pytest.fixture
def bia():
    return cabecalho(BIA, "solicitante")


@pytest.fixture
def carla():
    return cabecalho(CARLA, "tecnico")