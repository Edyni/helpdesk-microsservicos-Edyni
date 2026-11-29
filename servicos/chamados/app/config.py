"""Configurações do serviço de Chamados (lidas das variáveis de ambiente)."""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chamados.db")

# O MESMO segredo em todos os serviços: é ele que permite conferir o token
# criado no login (serviço de Usuários). Sem ele, o serviço nem sobe.
JWT_SEGREDO = os.getenv("JWT_SEGREDO", "")
if len(JWT_SEGREDO) < 32:
    raise RuntimeError("Defina JWT_SEGREDO no .env (mínimo 32 caracteres). Todos os serviços usam o mesmo.")

JWT_ALGORITMO = "HS256"
JWT_EMISSOR = "helpdesk-ti"

# Endereços dos outros serviços e quanto tempo esperar por eles
URL_USUARIOS = os.getenv("URL_USUARIOS", "http://localhost:8002")
URL_INVENTARIO = os.getenv("URL_INVENTARIO", "http://localhost:8001")
TEMPO_LIMITE_SEGUNDOS = float(os.getenv("TEMPO_LIMITE_SEGUNDOS", "3"))

TAMANHO_MAXIMO_REQUISICAO = 64 * 1024
DOCS_ATIVA = os.getenv("DOCS", "1") == "1"