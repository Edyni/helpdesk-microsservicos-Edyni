"""Configurações do serviço de Inventário (lidas das variáveis de ambiente)."""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./inventario.db")

# O MESMO segredo em todos os serviços: é ele que permite conferir o token
# criado no login (serviço de Usuários). Sem ele, o serviço nem sobe.
JWT_SEGREDO = os.getenv("JWT_SEGREDO", "")
if len(JWT_SEGREDO) < 32:
    raise RuntimeError("Defina JWT_SEGREDO no .env (mínimo 32 caracteres). Todos os serviços usam o mesmo.")

JWT_ALGORITMO = "HS256"
JWT_EMISSOR = "helpdesk-ti"

TAMANHO_MAXIMO_REQUISICAO = 64 * 1024
DOCS_ATIVA = os.getenv("DOCS", "1") == "1"