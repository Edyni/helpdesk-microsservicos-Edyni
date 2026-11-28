from conftest import cabecalho, criar_token

PC = {"patrimonio": "PAT-1", "tipo": "computador", "descricao": "Dell", "setor": "TI"}


def test_saude_nao_exige_login(cliente):
    assert cliente.get("/saude").json()["status"] == "ok"


def test_sem_token_recebe_401(cliente):
    assert cliente.get("/ativos").status_code == 401


def test_token_com_outro_segredo_recebe_401(cliente):
    falso = cabecalho(criar_token(1, "admin", segredo="um-segredo-diferente-com-mais-de-32-caracteres"))
    assert cliente.get("/ativos", headers=falso).status_code == 401


def test_token_vencido_recebe_401(cliente):
    vencido = cabecalho(criar_token(1, "admin", minutos=-1))
    assert cliente.get("/ativos", headers=vencido).status_code == 401


def test_solicitante_nao_cadastra_ativo(cliente, solicitante):
    assert cliente.post("/ativos", headers=solicitante, json=PC).status_code == 403


def test_tecnico_cadastra_e_filtra_por_setor(cliente, tecnico, solicitante):
    assert cliente.post("/ativos", headers=tecnico, json=PC).status_code == 201
    cliente.post("/ativos", headers=tecnico, json={**PC, "patrimonio": "PAT-2", "setor": "RH"})
    assert len(cliente.get("/ativos", params={"setor": "RH"}, headers=solicitante).json()) == 1


def test_obter_ativo_por_id(cliente, tecnico):
    criado = cliente.post("/ativos", headers=tecnico, json=PC).json()
    assert cliente.get(f"/ativos/{criado['id']}", headers=tecnico).json()["patrimonio"] == "PAT-1"


def test_ativo_inexistente_recebe_404(cliente, tecnico):
    assert cliente.get("/ativos/999", headers=tecnico).status_code == 404


def test_patrimonio_repetido_e_recusado(cliente, tecnico):
    cliente.post("/ativos", headers=tecnico, json=PC)
    assert cliente.post("/ativos", headers=tecnico, json=PC).status_code == 422


def test_campo_extra_e_recusado(cliente, tecnico):
    assert cliente.post("/ativos", headers=tecnico, json={**PC, "dono": "eu"}).status_code == 422