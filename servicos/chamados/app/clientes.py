"""Conversa com os outros serviços pela rede (HTTP).

No monólito, isto era uma chamada de função. Agora a rede pode falhar: por
isso há um tempo limite, e toda falha vira um erro claro (503).
"""
import httpx

from app.auth import NAO_AUTENTICADO
from app.config import TEMPO_LIMITE_SEGUNDOS, URL_INVENTARIO, URL_USUARIOS
from app.erros import NaoEncontrado, RegraDeNegocio, ServicoIndisponivel


def _buscar(servico: str, url: str, token: str, nao_encontrado: str) -> dict:
    indisponivel = f"O serviço de {servico} está indisponível. Tente de novo em instantes."
    try:
        resposta = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=TEMPO_LIMITE_SEGUNDOS)
        if resposta.status_code == 200:
            return resposta.json()
    except (httpx.RequestError, ValueError) as erro:
        raise ServicoIndisponivel(indisponivel) from erro

    if resposta.status_code == 401:
        raise NAO_AUTENTICADO
    if resposta.status_code == 404:
        raise NaoEncontrado(nao_encontrado)
    raise ServicoIndisponivel(indisponivel)


def conferir_ativo(ativo_id: int, token: str) -> None:
    _buscar("Inventário", f"{URL_INVENTARIO}/ativos/{ativo_id}", token, f"Ativo {ativo_id} não encontrado.")


def conferir_tecnico(usuario_id: int, token: str) -> None:
    usuario = _buscar("Usuários", f"{URL_USUARIOS}/usuarios/{usuario_id}", token, f"Usuário {usuario_id} não encontrado.")
    if usuario.get("perfil") != "tecnico":
        raise RegraDeNegocio(f"Usuário {usuario_id} não é técnico.")
