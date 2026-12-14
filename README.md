# Homelab Telegram Bot

Bot Telegram para consultar a saude do homelab, executar deploy e reiniciar servicos por meio do Homelab MCP.

## Requisitos

- Python 3.8+
- Um bot criado no Telegram pelo BotFather
- Homelab MCP ativo e acessivel

## Configuracao

Na inicialização, o bot exige `TELEGRAM_BOT_TOKEN` e um
`TELEGRAM_ALLOWED_USER_ID` inteiro positivo. Se algum valor estiver ausente ou
inválido, a mensagem de erro identifica a variável a corrigir.

Na raiz de `automation`, crie ou preencha `.env` com as configuracoes compartilhadas:

```env
MCP_URL=http-url
TELEGRAM_ALLOWED_USER_ID=id-user
DEPLOY_SERVICES=names-services
# API compativel com OpenAI (OpenAI, Groq, OpenRouter etc.)
AI_API_URL=https-url
AI_MODEL=name-model-ia
```

Crie `.env.token` dentro desta pasta com o token do bot:

```env
TELEGRAM_BOT_TOKEN=cole_o_token_do_bot_aqui
AI_API_KEY=cole_a_chave_da_api_aqui
```

O `.env.token` deve permanecer privado e ja e ignorado pelo Git.

## Instalacao

```bash
cd /home/dalves/homelab-telegram-bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Execucao manual

```bash
cd /home/dalves/homelab-telegram-bot
source .venv/bin/activate
python bot.py
```

## Comandos do bot

- `/status`: mostra CPU, temperatura, memoria, disco, uptime e containers ativos.
- `/diagnostico`: verifica configuração do bot e do MCP, estado dos serviços e containers, e data do backup financeiro mais recente.
- `/deploy`: atualiza o repositorio e reinicia os servicos configurados.
- `/deploy_sync`: copia os arquivos definidos no `app-config-sync`, sem atualizar o repositorio ou reiniciar servicos.
- `/deploy_finance`: atualiza o repositorio e reinicia `dc-finance-api` e `dc-finance-dash`.
- `/finance [mês/ano]`: mostra o resumo financeiro atual ou de um mês exato, por exemplo `/finance Nov/26`.
- `/finance_invest [mês/ano]`: lista os investimentos atuais ou os itens e total de um mês exato, por exemplo `/finance_invest Nov/26`.
- `/finance_bkp`: executa o mesmo script de backup financeiro usado pelo cron e informa o destino remoto confirmado.
- Perguntas em linguagem natural, por exemplo “quanto gastei com luz nos meses anteriores?”, “liste investimentos em Tesouro de Jan/26 a Jun/26” ou “quais foram meus investimentos em Nov/26?”, consultam o histórico via MCP.
- Perguntas como “liste os meses financeiros disponíveis” ou “qual foi o saldo geral de Nov/26?” podem consultar meses anteriores e seus resumos pelo MCP.
- `/conta_fixa <nome> <valor> [mês/ano]`: pede confirmação e define o valor mensal de uma conta fixa. Sem mês, usa o atual; para outra competência, informe-a no formato `Mmm/aa`. Exemplo: `/conta_fixa luz 120,50 Nov/26`.
- `/restart_service`: mostra botoes para escolher qual servico reiniciar.
- `/restart_docker`: lista os containers Docker ativos e mostra botoes para escolher qual reiniciar.
- `/start_docker`: lista os containers Docker e mostra botoes para escolher qual iniciar.
- `/stop_docker`: lista os containers Docker e mostra botoes para escolher qual parar.

O `/deploy` executa o fluxo completo no MCP: faz `git pull --ff-only`, atualiza o sincronizador `app-config-sync`, recarrega o systemd, sincroniza os arquivos e reinicia os servicos definidos em `DEPLOY_SERVICES`. Se uma etapa falhar, o bot informa o erro retornado pelo MCP.
O `/deploy_sync` executa somente o servico `app-config-sync.service`, usando os arquivos e destinos permitidos no `sync.conf` ja instalado.

Somente o usuario cujo ID esta em `TELEGRAM_ALLOWED_USER_ID` pode usar os comandos.
Para habilitar `/conta_fixa`, configure o mesmo valor aleatório longo em `FINANCE_WRITE_TOKEN` no `.env` compartilhado, lido pelo bot e pelo MCP. O comando substitui o valor do item no mês selecionado; a confirmação evita lançamentos acidentais.
Mensagens de texto sem comando sao enviadas para a API de IA configurada, que pode consultar e operar o homelab pelas ferramentas MCP.

Para usar um provedor compativel com a API da OpenAI, configure `AI_API_URL`, `AI_API_KEY` e `AI_MODEL`. Exemplos:

```bash
# Groq
AI_API_URL=https://api.groq.com/openai/v1
AI_MODEL=openai/gpt-oss-120b
```

O provedor precisa aceitar `POST /chat/completions` e tool calling. O MCP continua rodando localmente; somente o processamento da linguagem e a chave ficam no provedor externo.
Quando a IA consulta ferramentas financeiras, os dados retornados pelo MCP são enviados ao provedor configurado para gerar a resposta. Considere isso ao usar um provedor externo como Grok.

## systemd

```bash
sudo cp scripts-services/homelab-telegram-bot.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable homelab-telegram-bot
sudo systemctl start homelab-telegram-bot
sudo systemctl status homelab-telegram-bot
```

Para acompanhar os logs:

```bash
journalctl -u homelab-telegram-bot -f
```

## Solucao de problemas

Se um comando informar que não conseguiu conectar ao MCP, o backup não foi iniciado.
Verifique se o serviço `homelab-mcp` está ativo (`sudo systemctl status homelab-mcp`)
e se `MCP_URL` aponta para o host e a porta onde ele está escutando. Quando bot e MCP
estão no mesmo host, use `http://127.0.0.1:5080/mcp`.

Verifique também se o token está em `.env.token` e se o serviço tem permissão para
executar os comandos `sudo systemctl` necessários.
