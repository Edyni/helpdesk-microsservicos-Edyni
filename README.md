# HelpDesk TI · versão em microsserviços

**Vídeo de demonstração:** https://youtu.be/IutKZ7AAmuw

Sistema de chamados de TI em **Python + FastAPI**. Era um monólito (uma aplicação e um banco) e foi
separado em três serviços independentes, atrás de um API Gateway.
Trabalho da disciplina de Arquitetura de Software, do Prof. Filipe Cavalcante ([enunciado](DESAFIO.md)).

## Arquitetura

```mermaid
flowchart TB
    Tela[Navegador] -->|porta 8000| GW[API Gateway<br/>serve a tela e encaminha as rotas]
    subgraph rede[Rede interna do Docker, sem portas para fora]
        GW -->|/auth e /usuarios| SU[Serviço de Usuários<br/>cadastro e login]
        GW -->|/ativos| SI[Serviço de Inventário]
        GW -->|/chamados e /notificacoes| SC[Serviço de Chamados]
        SC -->|GET /usuarios/id + token| SU
        SC -->|GET /ativos/id + token| SI
        SU --> BU[(usuarios.db)]
        SI --> BI[(inventario.db)]
        SC --> BC[(chamados.db)]
    end
```

| Parte | O que faz | Banco | Porta para fora |
|---|---|---|---|
| **Gateway** | Serve a tela, encaminha cada rota e mostra quem está no ar | nenhum | `127.0.0.1:8000` |
| **Usuários** | Cadastro e login; é o único que cria tokens | `usuarios.db` | não |
| **Inventário** | Cadastro de equipamentos | `inventario.db` | não |
| **Chamados** | Chamados, comentários, painel e notificações | `chamados.db` | não |

## Como rodar

É preciso ter o **Docker**. O segredo dos tokens não fica no Git, então crie o `.env` uma vez
(este comando usa o Python; ele gera o segredo e não altera um `.env` que já exista):

```bash
python -c "import secrets; t=open('.env.example',encoding='utf-8').read(); open('.env','x',encoding='utf-8').write(t.replace('JWT_SEGREDO=','JWT_SEGREDO='+secrets.token_urlsafe(48),1))"
```

Sem Python, copie `.env.example` para `.env` e preencha `JWT_SEGREDO` com pelo menos 32 caracteres aleatórios.

Depois, um comando sobe tudo:

```bash
docker compose up --build
```

- Tela: http://localhost:8000
- Situação dos serviços: http://localhost:8000/saude

### Contas de exemplo

Todas usam a senha `Helpdesk2026` (só para aula).

| E-mail | Perfil |
|---|---|
| `admin@empresa.com` | Administrador |
| `carla@empresa.com`, `diego@empresa.com` | Técnico |
| `ana@empresa.com`, `bruno@empresa.com` | Solicitante |

## Um serviço fora do ar

Com a tela aberta e um equipamento já escolhido no formulário, pare o Inventário e envie o chamado:

```bash
docker compose stop inventario
docker compose start inventario
```

| Ação com o Inventário parado | Resposta |
|---|---|
| Listar usuários e chamados | 200 |
| Abrir chamado **sem** equipamento | 201 |
| Abrir chamado **com** equipamento | 503, com mensagem clara, e nada é gravado |
| Listar equipamentos | 503 |

## Decisões

1. **Um serviço por vez.** Inventário e Usuários saíram primeiro, porque não dependem dos outros. Chamados veio depois e, por último, o gateway substituiu o monólito.
2. **Sem chave estrangeira entre serviços.** Em Chamados, `solicitante_id`, `tecnico_id`, `ativo_id` e `autor_id` são só números. O técnico e o equipamento são conferidos por HTTP antes de gravar.
3. **Token conferido em cada serviço.** Todos usam o mesmo `JWT_SEGREDO`, que vem do `.env`. Sem ele, os três serviços se recusam a subir. O gateway não tem o segredo: só repassa o token.
4. **Quem está logado vem do token.** Inventário e Chamados não têm a tabela de usuários; leem o id e o perfil de dentro do token assinado. Assim, continuam respondendo mesmo com Usuários fora do ar.
5. **Token repassado.** Ao chamar outro serviço, Chamados envia o cabeçalho `Authorization` da própria pessoa.
6. **Tempo limite.** Chamados usa 3 segundos em cada fase da chamada e o gateway, 10. O do gateway é maior para que o erro do Chamados chegue primeiro.
7. **Notificações dentro de Chamados.** A fila de eventos era bônus e não foi feita.
8. **Origem do pedido.** O gateway informa o endereço de quem fez o pedido (`X-Forwarded-For`) e descarta o valor enviado de fora, para que ninguém escape do bloqueio de login inventando um endereço.

## O que mudou em relação ao monólito

| Ficou melhor | Ficou mais difícil |
|---|---|
| Cada serviço pode ser publicado e reiniciado sozinho | Uma chamada de função virou uma chamada de rede, que pode falhar ou demorar |
| A queda do Inventário não derruba o resto | Há mais contêineres, bancos e configurações para cuidar |
| Cada serviço só enxerga o próprio banco | O banco não garante mais que o técnico ou o equipamento existem |

**Limitações conhecidas**

- Um usuário desativado perde o acesso a Usuários na hora, mas Inventário e Chamados aceitam o token dele até vencer (60 minutos por padrão). No monólito, o bloqueio era imediato.
- O limite de tentativas de login fica na memória do serviço de Usuários. Com várias cópias dele, seria preciso um lugar compartilhado.
- Com Usuários fora do ar, não é possível fazer login nem recarregar a tela.

## Testes

São 94 testes: 25 no gateway, 10 no Inventário, 24 em Usuários e 35 em Chamados. Eles incluem os de segurança.
O GitHub Actions roda os de cada serviço a cada envio. Para rodar no computador, entre na pasta do serviço:

```bash
pip install -r requirements-dev.txt
cd servicos/chamados        # ou gateway, inventario, usuarios
python -m pytest -q
```

## Pastas

```
servicos/
├── gateway/       # entrada única e tela (app/web)
├── usuarios/      # cadastro, login e tokens
├── inventario/    # equipamentos
└── chamados/      # chamados e notificações; clientes.py chama os outros serviços
docker-compose.yml # sobe tudo
```

As proteções de segurança herdadas do monólito estão descritas em [SECURITY.md](SECURITY.md).
