import os

# Antes de importar o serviço: segredo de teste e sem dados de exemplo
os.environ["JWT_SEGREDO"] = "segredo-so-para-os-testes-com-mais-de-32-caracteres"
os.environ["DADOS_EXEMPLO"] = "0"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.auth import limite  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.usuarios import servico  # noqa: E402
from app.usuarios.esquemas import UsuarioCriar  # noqa: E402

SENHA = "Senha123"


@pytest.fixture
def sessao():
    """Banco novo, em memória, para cada teste."""
    limite.limpar_tudo()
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
    yield Sessao
    app.dependency_overrides.clear()


@pytest.fixture
def cliente(sessao):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def contas(sessao, cliente):
    """Cria três pessoas e devolve o id e o cabeçalho de login de cada uma."""
    resultado = {}
    for apelido, perfil in [("admin", "admin"), ("ana", "solicitante"), ("carla", "tecnico")]:
        email = f"{apelido}@x.com"
        with sessao() as db:
            servico.criar(db, UsuarioCriar(nome=apelido.title(), email=email, perfil=perfil, senha=SENHA))
        r = cliente.post("/auth/login", json={"email": email, "senha": SENHA}).json()
        resultado[apelido] = {"headers": {"Authorization": f"Bearer {r['access_token']}"}, "id": r["usuario"]["id"]}
    return resultado