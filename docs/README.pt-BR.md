# Homelab Telegram Bot

[English overview](../README.md)

O NotApHome permite consultar a saúde do homelab, gerenciar containers,
executar deploys e acompanhar as finanças pelo Telegram. Os exemplos de
terminal partem da raiz do repositório.

## Arquitetura

```text
                        Telegram Bot API
                               ↕
                     Long polling via HTTPS
                               ↕
                  ┌──────────────────────────┐
                  │      Bot em Python       │
                  │  Valida o ID do usuário  │
                  └──────────────────────────┘
                               │
             ┌─────────────────┴─────────────────┐
             │                                   │
           HTTPS                            MCP via HTTP
             ↕                                   ↕
┌──────────────────────────┐        ┌──────────────────────────┐
│    API de IA opcional    │        │   Servidor Homelab MCP   │
│    Linguagem natural     │        │    Ferramentas locais    │
└──────────────────────────┘        └──────────────────────────┘
                                                 │
                                          Docker · systemd
                                         Deploys · Finanças
```

O bot recebe mensagens por long polling e verifica o ID do usuário.
O comando `/versao` lê dados locais do bot e consulta as imagens do Finance no MCP. Para responder a `/status`, o bot chama
o servidor MCP por HTTP. O MCP acessa os recursos do host e devolve os dados
ao bot, que formata a resposta para o Telegram.

Os comandos funcionam sem IA. Para perguntas em linguagem natural, o bot
envia a mensagem e os resultados das ferramentas ao provedor configurado.

## Estrutura do projeto

- `app/bot.py` inicia o bot e registra os comandos.
- `app/config.py` lê as variáveis de ambiente.
- `app/clients/` reúne os clientes de IA e do Homelab MCP.
- `app/handlers/` agrupa os comandos de Docker, finanças e reinício de serviços.
- `docs/legacy/` guarda os comandos antigos de instalação com systemd.
- `app/health.py` registra e verifica o heartbeat do bot.
- `infra/` reúne os arquivos do Docker Compose, o Dockerfile e as regras de exclusão do build. As dependências e os arquivos de ambiente ficam na raiz.

Para executar localmente com as dependências instaladas, use `python -m app.bot`
na raiz. Após atualizar a estrutura no servidor, rode `docker compose up -d --build`.

## Integração contínua

Veja [como testar no laptop e publicar uma versão no GitHub e no GHCR](ci-cd.md).

**Ao atualizar um clone antigo**, salve uma cópia privada do .env fora do
repositório antes do primeiro git pull que remove esse arquivo do Git.
Restaure a cópia na raiz após a atualização e confira docker compose config --quiet
antes de recriar o container. O .env.token continua local.

## Requisitos

- Linux com Docker Engine e Docker Compose v2
- Um bot criado no Telegram pelo BotFather
- Homelab MCP ativo e acessível

## Configuração

Na inicialização, o bot exige `TELEGRAM_BOT_TOKEN` e um
`TELEGRAM_ALLOWED_USER_ID` inteiro positivo. Se algum valor estiver ausente ou
inválido, a mensagem de erro identifica a variável a corrigir.

Em um clone novo, copie .env.example para .env na raiz e substitua o ID de exemplo pelo seu ID numérico do Telegram. Preserve a linha COMPOSE_FILE=infra/compose.yaml. O Git ignora .env e .env.token.

```env
MCP_URL=http://127.0.0.1:5080/mcp
TELEGRAM_ALLOWED_USER_ID=123456789
# API compatível com OpenAI (OpenAI, Groq, OpenRouter etc.)
# AI_API_URL=https://api.groq.com/openai/v1
# AI_MODEL=openai/gpt-oss-120b
```

Crie `.env.token` na raiz do projeto com o token do bot:

```env
TELEGRAM_BOT_TOKEN=cole_o_token_do_bot_aqui
# AI_API_KEY=cole_a_chave_da_api_aqui
```

Mantenha os dois arquivos privados. AI_API_KEY é opcional para quem usa apenas os comandos do bot.

## Servidor com imagem do GHCR

O [homelab-deploy](https://github.com/douglasdalves/homelab-deploy) contém
o Compose de produção em `services/telegram-bot/compose.yaml`. Mantenha
`.env` e `.env.token` ao lado desse arquivo, com `COMPOSE_FILE=compose.yaml`
e a tag publicada em `BOT_IMAGE_TAG` no `.env`. O servidor só precisa da
imagem do bot e dos arquivos de operação.

Para migrar o clone existente, siga o [guia de migração](ci-cd.md#servidor).
Mantenha o clone até verificar o container e os comandos no Telegram.

## Docker Compose com build local

Execute os comandos na raiz. Se já tem um .env local, mantenha nele a linha
`COMPOSE_FILE=infra/compose.yaml` para o Compose localizar o arquivo.
Também é possível usar docker compose -f infra/compose.yaml up -d --build.

O bot usa polling e compartilha a rede do host Linux para acessar o MCP em
127.0.0.1. Não precisa publicar portas nem montar o socket Docker.
O Compose lê .env e depois .env.token, que tem prioridade. Ambos ficam fora
da imagem. Mantenha apenas uma instância por token.

Na primeira migração, remova homelab-telegram-bot de DEPLOY_SERVICES no MCP
e de qualquer automação que reative a unidade antiga. Teste a configuração
antes de interromper o serviço.

```bash
docker compose config --quiet
docker compose build
docker compose run --rm --no-deps telegram-bot python -c "import app.bot"
```

Se os testes passarem, execute a primeira linha apenas se usava systemd.

```bash
sudo systemctl disable --now homelab-telegram-bot.service
docker compose up -d
docker compose ps
docker compose logs -f --tail=50 telegram-bot
```

Confira /status no Telegram. Com o Docker habilitado no boot, o container
reinicia automaticamente, exceto se você o parar manualmente.
Para atualizar o código ou a configuração, rode docker compose up -d --build.
Para reverter a migração, execute docker compose down antes de
sudo systemctl enable --now homelab-telegram-bot.service.

## Saúde do container

A imagem ativa o heartbeat com `BOT_HEALTHCHECK=1`. A cada 5 segundos o loop
do bot atualiza um arquivo em `/dev/shm` enquanto a aplicação e o polling
estão ativos. O Docker verifica o arquivo a cada 5 segundos e aceita até
15 segundos de idade. Após a tolerância inicial de 20 segundos, duas falhas
consecutivas deixam o container `unhealthy`.

```bash
docker inspect --format '{{.State.Health.Status}}' dc-app-telegram-bot
docker exec dc-app-telegram-bot python -m app.health
```

O teste é local. Ele detecta um loop bloqueado, mas um comando individual
pode ficar pendente enquanto o loop continua ativo. Confira `/versao` e
`/status` para testar Telegram e MCP. O homelab-deploy verifica a saúde
durante a atualização. Depois disso, o estado `unhealthy` sozinho não
reinicia o container.

## Comandos do bot

- `/options` lista todos os comandos disponíveis.
- `/status`: mostra CPU, temperatura, memória, disco, uptime e containers ativos.
- `/versao` mostra a tag configurada em `BOT_IMAGE_TAG`, o commit gravado pelo CI na imagem, a arquitetura e o ambiente. Em builds locais sem `BUILD_SHA`, o commit aparece como indisponível.
- `/diagnostico`: verifica configuração do bot e do MCP, estado dos serviços e containers, e data do backup financeiro mais recente.
- `/deploy`: atualiza o repositório e reinicia os serviços configurados.
- `/deploy_sync`: copia os arquivos definidos no `app-config-sync`, sem atualizar o repositório ou reiniciar serviços.
- `/deploy_infra` atualiza o clone de `~/homelab-deploy` pelo MCP, testa a versão e reinicia o timer do usuário. Requer o MCP com a ferramenta `deploy_infra`.
- A seção Finance de `/versao` mostra as tags da API e do dashboard e avisa quando divergem. A publicação é feita via `homelab-deploy`.
- `/finance [mês/ano]`: mostra o resumo financeiro atual ou de um mês exato, por exemplo `/finance Nov/26`.
- `/finance_invest [mês/ano]`: lista os investimentos atuais ou os itens e total de um mês exato, por exemplo `/finance_invest Nov/26`.
- `/finance_contas` lista as contas fixas e extras do mês atual.
- `/finance_bkp`: executa o mesmo script de backup financeiro usado pelo cron e informa o destino remoto confirmado.
- Perguntas em linguagem natural, por exemplo “quanto gastei com luz nos meses anteriores?”, “liste investimentos em Tesouro de Jan/26 a Jun/26” ou “quais foram meus investimentos em Nov/26?”, consultam o histórico via MCP.
- Perguntas como “liste os meses financeiros disponíveis” ou “qual foi o saldo geral de Nov/26?” podem consultar meses anteriores e seus resumos pelo MCP.
- `/conta_fixa <nome> <valor> [mês/ano]`: pede confirmação e define o valor mensal de uma conta fixa. Sem mês, usa o atual. Para outra competência, informe-a no formato `Mmm/aa`. Exemplo: `/conta_fixa luz 120,50 Nov/26`.
- `/restart_service`: mostra botões para escolher qual serviço reiniciar.
- `/create_docker` permite escolher um arquivo Compose de `dc-local` para iniciar os serviços.
- `/restart_docker`: lista os containers Docker ativos e mostra botões para escolher qual reiniciar.
- `/start_docker`: lista os containers Docker e mostra botões para escolher qual iniciar.
- `/stop_docker`: lista os containers Docker e mostra botões para escolher qual parar.

No repositório `automation`, o `/deploy` faz `git pull --ff-only`, atualiza o sincronizador `app-config-sync`, recarrega o systemd, sincroniza os arquivos e reinicia os serviços definidos em `DEPLOY_SERVICES` no MCP. Se uma etapa falhar, o bot informa o erro retornado pelo MCP.
O `/deploy_sync` executa somente o serviço `app-config-sync.service`, usando os arquivos e destinos permitidos no `sync.conf` já instalado.

Somente o usuário cujo ID está em `TELEGRAM_ALLOWED_USER_ID` pode usar os comandos.
Para habilitar `/conta_fixa`, configure o mesmo valor aleatório longo em `FINANCE_WRITE_TOKEN` no `.env.token` do bot e na configuração do MCP. O comando substitui o valor do item no mês selecionado. A confirmação evita lançamentos acidentais.
Mensagens de texto sem comando são enviadas para a API de IA configurada, que pode consultar e operar o homelab pelas ferramentas MCP.

Para usar um provedor compatível com a API da OpenAI, configure `AI_API_URL`, `AI_API_KEY` e `AI_MODEL`. Exemplos:

```bash
# Groq
AI_API_URL=https://api.groq.com/openai/v1
AI_MODEL=openai/gpt-oss-120b
```

O provedor precisa aceitar `POST /chat/completions` e tool calling. O MCP continua rodando localmente.
Quando a IA consulta ferramentas financeiras, os dados retornados pelo MCP são enviados ao provedor configurado para gerar a resposta. Considere isso ao usar um provedor externo.

## Solução de problemas

Se o bot não conseguir se conectar ao MCP, teste primeiro `/versao` e depois `/status`. Os dados do bot continuam disponíveis mesmo se o MCP não responder em quatro segundos.
Verifique se o serviço `homelab-mcp` está ativo (`sudo systemctl status homelab-mcp`)
e se `MCP_URL` aponta para o host e a porta onde ele está escutando. Quando bot e MCP
estão no mesmo host, use `http://127.0.0.1:5080/mcp`.

Confira as credenciais em .env.token e as permissões do MCP para gerenciar os serviços no host.
