"""Chamados de exemplo (só para aula). Criados só com o banco vazio.

Não chama os outros serviços: assim, este sobe mesmo se eles estiverem fora
do ar. Os ids são os dos dados de exemplo de Usuários e de Inventário.
"""
from datetime import datetime

from sqlalchemy.orm import Session

from app.chamados import repositorio
from app.chamados.modelos import Chamado
from app.chamados.servico import calcular_prazo
from app.notificacoes.servico import notificar

ANA, BRUNO, CARLA = 2, 3, 4
COMPUTADOR, IMPRESSORA = 1, 2

# título, descrição, prioridade, solicitante, equipamento, técnico
EXEMPLOS = [
    ("Computador não liga", "Apertei o botão e nada acontece.", "alta", ANA, COMPUTADOR, CARLA),
    ("Impressora atolando papel", "Atola a cada 3 folhas.", "media", BRUNO, IMPRESSORA, None),
    ("Acesso ao sistema de RH", "Preciso de acesso para a nova estagiária.", "baixa", BRUNO, None, None),
]


def carregar(db: Session) -> None:
    if repositorio.listar(db):
        return
    for titulo, descricao, prioridade, solicitante, ativo, tecnico in EXEMPLOS:
        agora = datetime.now()
        c = repositorio.salvar(db, Chamado(
            titulo=titulo, descricao=descricao, prioridade=prioridade, solicitante_id=solicitante,
            ativo_id=ativo, tecnico_id=tecnico, status="em_atendimento" if tecnico else "aberto",
            criado_em=agora, prazo_sla=calcular_prazo(prioridade, agora),
        ))
        notificar(db, "ChamadoAberto", solicitante, f"Seu chamado #{c.id} foi aberto. Prazo: {c.prazo_sla:%d/%m %H:%M}.")
        if tecnico:
            notificar(db, "ChamadoAtribuido", tecnico, f"O chamado #{c.id} foi atribuído a você.")
