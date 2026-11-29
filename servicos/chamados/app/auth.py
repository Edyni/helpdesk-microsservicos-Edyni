"""Confere o token JWT criado no login.

Este serviço NÃO tem a tabela de usuários. Quem é a pessoa (sub) e qual é o
perfil dela vêm de dentro do token, que foi assinado com o JWT_SEGREDO
compartilhado. Se a assinatura confere, dá para confiar nesses dados.
"""
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import JWT_ALGORITMO, JWT_EMISSOR, JWT_SEGREDO

esquema = HTTPBearer(auto_error=False)

NAO_AUTENTICADO = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Faça login para continuar.",
    headers={"WWW-Authenticate": "Bearer"},
)


@dataclass
class UsuarioToken:
    """O usuário logado, como vem no token."""
    id: int
    perfil: str
    token: str  # guardado para repassar aos outros serviços


def usuario_atual(credenciais: HTTPAuthorizationCredentials | None = Depends(esquema)) -> UsuarioToken:
    if credenciais is None or credenciais.scheme.lower() != "bearer":
        raise NAO_AUTENTICADO
    try:
        dados = jwt.decode(
            credenciais.credentials, JWT_SEGREDO, algorithms=[JWT_ALGORITMO], issuer=JWT_EMISSOR,
            options={"require": ["exp", "iat", "sub", "iss"]},
        )
        return UsuarioToken(id=int(dados["sub"]), perfil=str(dados["perfil"]), token=credenciais.credentials)
    except (jwt.PyJWTError, ValueError, KeyError):
        raise NAO_AUTENTICADO


def exigir_perfil(*perfis: str):
    """Libera a rota só para os perfis informados."""
    def verificar(usuario: UsuarioToken = Depends(usuario_atual)) -> UsuarioToken:
        if usuario.perfil not in perfis:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Você não tem permissão para esta ação.")
        return usuario
    return verificar