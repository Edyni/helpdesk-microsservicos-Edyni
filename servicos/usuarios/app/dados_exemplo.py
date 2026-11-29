"""Contas de exemplo (só para aula). Criadas só com o banco vazio."""
import os

from sqlalchemy.orm import Session

from app.usuarios import servico
from app.usuarios.esquemas import UsuarioCriar

SENHA = os.getenv("SENHA_EXEMPLO", "Helpdesk2026")

# A ordem importa: define o id de cada pessoa (Admin = 1, Ana = 2, ...)
CONTAS = [
    ("Admin TI", "admin@empresa.com", "admin"),
    ("Ana Souza", "ana@empresa.com", "solicitante"),
    ("Bruno Lima", "bruno@empresa.com", "solicitante"),
    ("Carla Dias", "carla@empresa.com", "tecnico"),
    ("Diego Rocha", "diego@empresa.com", "tecnico"),
]


def carregar(db: Session) -> None:
    if servico.listar(db):
        return
    for nome, email, perfil in CONTAS:
        servico.criar(db, UsuarioCriar(nome=nome, email=email, perfil=perfil, senha=SENHA))