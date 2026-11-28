import os

# Antes de importar o serviço: segredo de teste e sem dados de exemplo
os.environ["JWT_SEGREDO"] = "segredo-so-para-os-testes-com-mais-de-32-caracteres"
os.environ["DADOS_EXEMPLO"] = "0"

from datetime import datetime, timedelta, timezone  # noqa: E402

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402


def criar_token(usuario_id: int, perfil: str, segredo: str = os.environ["JWT_SEGREDO"], minutos: int = 5) -> str:
    """Faz um token igual ao que o login (serviço de Usuários) entrega."""
    agora = datetime.now(timezone.utc)
    dados = {"sub": str(usuario_id), "perfil": perfil, "iat": agora,
             "exp": agora + timedelta(minutes=minutos), "iss": "helpdesk-ti"}
    return jwt.encode(dados, segredo, algorithm="HS256")


def cabecalho(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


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


@pytest.fixture
def tecnico():
    return cabecalho(criar_token(4, "tecnico"))


@pytest.fixture
def solicitante():
    return cabecalho(criar_token(2, "solicitante"))