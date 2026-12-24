# Etapa 1 — Integração contínua

O [workflow CI](../.github/workflows/ci.yaml) valida o código, constrói a
imagem e testa a inicialização com dados fictícios. A etapa 3 publica a
imagem em pushes para staging e main. O servidor continua sem alterações.

## Acompanhar a primeira execução

1. Envie o commit para staging. Na aba **Actions**, abra **CI** e escolha a execução pelo commit.
2. Abra o job **validate**. Expanda cada etapa para ver o comando e o resultado.
3. Se uma etapa falhar, leia a primeira mensagem de erro e reproduza o comando
   localmente. Envie a correção para disparar outra execução.

O bloco `on` configura os eventos. Pushes em staging e main e pull requests
com destino a main disparam o CI. Enquanto houver um PR aberto de staging para
main, um push pode gerar duas execuções. Para usar **Run workflow**, o arquivo
com `workflow_dispatch` precisa estar na branch padrão (main).

## Ler o YAML

- `permissions` define leitura do código por padrão. O job docker-build também recebe permissão para escrever pacotes.
- `jobs.validate.runs-on` escolhe uma máquina Ubuntu hospedada pelo GitHub.
- `steps` define a ordem de execução. Uma falha interrompe as etapas seguintes.
- `uses` chama ações prontas para baixar o código e preparar o Python 3.13.
- `run` executa comandos no terminal da máquina.

O Ruff verifica erros comuns e a ordem dos imports. Os testes simulam o
carregamento das credenciais e interceptam o polling antes de qualquer conexão
com o Telegram. Eles conferem se os comandos anunciados foram registrados.

A última etapa de `validate` cria .env e .env.token apenas na máquina temporária do GitHub.
O Compose lê COMPOSE_FILE do exemplo e valida a configuração sem imprimir
os valores. Essa verificação não constrói a imagem nem testa o MCP.

## Reproduzir no laptop

Na raiz do projeto, com o ambiente virtual Python 3.13 ativado, execute

```sh
python -m pip install -r requirements-dev.txt
ruff check app tests
python -m unittest discover -s tests -v
```

Com Docker Compose instalado e os dois arquivos locais configurados conforme
o [README](../README.md), execute `docker compose config --quiet`.
Preserve os arquivos existentes ao testar no laptop.

# Etapa 2 — Build e teste da imagem Docker

Na aba **Actions**, abra a execução do CI. O job **docker-build** depende de
`validate` por meio de `needs`. Se a validação falhar, o GitHub pula o build.
Cada job recebe uma máquina nova, por isso o segundo também usa checkout.

O Buildx usa a raiz como contexto e lê `infra/Dockerfile`. O [cache do GitHub
Actions](https://docs.docker.com/build/ci/github-actions/cache/) guarda camadas
para builds futuros. Quando só o código muda, a instalação das dependências
pode ser reaproveitada. Procure por `CACHED` no log da segunda execução.

O CI usa [Buildx, containerd e QEMU](https://docs.docker.com/build/ci/github-actions/multi-platform/)
para construir e testar Linux AMD64 e ARM64. A release valida a revisão
das duas imagens e copia o índice completo pelo digest.

`load: true` disponibiliza a imagem no Docker do runner. Com `push: false`,
ela fica local até o teste passar. Consulte o tamanho em **Summary**. Esse valor representa
o tamanho local da imagem e pode diferir do download comprimido de um registry.

O teste roda como o usuário da imagem, sem rede. O Python recebe o script pela
entrada padrão, executa o módulo do bot e intercepta o polling. Assim, o teste
detecta imports ausentes e falhas na inicialização sem incluir testes na imagem.
Ele substitui o CMD e não verifica a conexão real com Telegram ou MCP.

## Reproduzir no laptop com Docker e Bash

```bash
docker buildx build --load -f infra/Dockerfile -t homelab-telegram-bot:ci .
docker image inspect --format '{{.Size}}' homelab-telegram-bot:ci
docker run --rm -i --network none homelab-telegram-bot:ci python - < tests/smoke_image.py
```

No PowerShell, substitua o último comando por

```powershell
Get-Content -Raw -Encoding UTF8 tests/smoke_image.py | docker run --rm -i --network none homelab-telegram-bot:ci python -
```

# Etapa 3 — Publicação no GitHub Container Registry

| Evento | Resultado após os testes |
| --- | --- |
| Push em staging | Atualiza `ghcr.io/douglasdalves/homelab-telegram-bot:staging` |
| Push em main | Atualiza `ghcr.io/douglasdalves/homelab-telegram-bot:latest` |
| Pull request para main ou execução manual | Pula a publicação |

No fim de `docker-build`, a condição `if` restringe a publicação aos pushes
da tabela. Se o teste falhar, o GitHub pula essa etapa. O comando `docker tag`
atribui o nome do GHCR à mesma imagem que passou pelo teste. O login usa
o `GITHUB_TOKEN` temporário do Actions, com `packages: write`. Não cadastre
tokens pessoais ou credenciais do bot para publicar.

O campo `concurrency` cancela uma execução anterior do mesmo evento e referência
quando chega outra. Evite reexecutar um push antigo, pois ele pode sobrescrever
a tag da branch com uma versão anterior. Para só testar, use **Run workflow**.

## Conferir a publicação

1. Abra **Actions → CI → docker-build** na execução do push. Em **Publicar
   imagem testada no GHCR**, procure o digest informado pelo Docker.
2. Em **Summary**, confira o nome completo e a tag publicada.
3. Em **Packages**, abra **homelab-telegram-bot** e confira a tag e a
   visibilidade **Private**. O [GHCR](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
   cria novos pacotes privados por padrão. O workflow preserva a visibilidade de pacotes existentes.

Se houver erro de permissão em um pacote existente, confira em **Package settings →
Manage Actions access** se o repositório tem acesso de escrita. As etiquetas OCI
`org.opencontainers.image.source` e `org.opencontainers.image.revision` registram
o repositório e o commit de origem. O Compose do servidor ainda usa o build local.

# Etapa 4 — Versionamento e releases

Cada push aprovado pelo CI em `staging` ou `main` publica duas tags para a
mesma imagem. A primeira é `sha-<SHA completo do commit>`. A segunda é
`staging` ou `latest`, respectivamente. Uma nova execução do mesmo commit
pode reconstruir a imagem. Para identificar o conteúdo exato, guarde o digest.

## Publicar uma versão

1. Faça o merge desta etapa na `main`. Aguarde o CI **da main** concluir e
   confira a tag `sha-...` no resumo. Commits anteriores à etapa 4 podem
   não ter essa imagem.
2. Escolha uma versão inédita. Use `v1.0.1` para correção, `v1.1.0` para
   funcionalidade compatível ou `v2.0.0` para mudança incompatível após v1.0.0.
3. Para lançar `v1.0.1`, execute na raiz e confira o commit antes de criar a tag.
   O exemplo funciona mesmo se sua branch local for `staging`.

```bash
git fetch origin main --tags
git log -1 --oneline origin/main
git tag -a v1.0.1 origin/main -m "Suporte a ARM64"
git push origin refs/tags/v1.0.1
```

4. Em **Actions → Release**, acompanhe os jobs `promote` e `release`.
   Confira a imagem `ghcr.io/douglasdalves/homelab-telegram-bot:v1.0.1`
   em **Packages** e as notas geradas em **Releases**.

O [workflow de release](../.github/workflows/release.yaml) aceita novas tags
no formato `vMAJOR.MINOR.PATCH`. O commit deve pertencer ao histórico da
`main`. O primeiro job confere a revisão da imagem no GHCR e publica a tag
de versão sem refazer o build ou alterar `latest`. Se a versão já apontar
para outra imagem, o processo para. Só o segundo job recebe `contents: write`
para criar a release com [notas automáticas](https://cli.github.com/manual/gh_release_create).

Se a imagem ainda estiver sendo publicada, aguarde o CI terminar e use
**Re-run failed jobs** na execução da release. Para corrigir uma versão
publicada, crie uma nova tag. O servidor continua sem deploy automático.

## Etapa 5 — preparar o homelab para o GHCR

Na raiz do projeto no servidor Linux, confirme o diretório e a arquitetura.
Guarde o identificador da imagem atual para uma eventual recuperação.

```bash
pwd
docker info --format '{{.OSType}}/{{.Architecture}}'
docker inspect dc-app-telegram-bot --format '{{.Image}} {{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.project.working_dir"}}'
```

Antes de atualizar um clone antigo, faça uma cópia privada de `.env` e
`.env.token` fora do repositório. O Git pode remover o antigo `.env`
versionado. Confira os dois arquivos na raiz depois da atualização.
Para usar só a imagem, basta manter esses arquivos e
[`infra/compose.ghcr.yaml`](../infra/compose.ghcr.yaml) nessa estrutura.

Confirme a visibilidade do pacote em **Packages**. Para um pacote privado,
use `docker login ghcr.io -u SEU_USUARIO` com uma conta com acesso de leitura
e informe o token com `read:packages` no prompt. Use o mesmo usuário do
Docker que fará o deploy.

Escolha uma tag publicada pela main ou pelo workflow Release. O exemplo
pressupõe que a versão já existe. Estes comandos mantêm o bot atual rodando.

```bash
# A v1.0.0 foi gerada apenas para AMD64. Aguarde a release com ARM64.
export BOT_IMAGE_TAG=v1.0.1
docker compose -f infra/compose.ghcr.yaml config --quiet
docker compose -f infra/compose.ghcr.yaml pull telegram-bot
docker image inspect "ghcr.io/douglasdalves/homelab-telegram-bot:$BOT_IMAGE_TAG" --format '{{.Os}}/{{.Architecture}} {{.RepoDigests}}'
```

Confirme a plataforma antes da troca. Para o homelab aarch64, exija `linux/arm64`.
Para a troca, ajuste no `.env` do servidor as linhas `COMPOSE_FILE=infra/compose.ghcr.yaml`
e `BOT_IMAGE_TAG=v1.0.1` com a versão conferida. Mantenha o Compose local
no laptop. Se o projeto atual for `homelab-telegram-bot` com o serviço
`telegram-bot`, o Compose pode recriá-lo no lugar. Se for outra instalação,
pare a anterior e resolva qualquer conflito de nome antes da troca.
Mantenha uma única instância por token.

```bash
unset BOT_IMAGE_TAG COMPOSE_FILE
docker compose config --images
# Confira a imagem antes de prosseguir.
docker compose up -d --no-build --pull never telegram-bot
docker compose ps
```

Teste o bot pelo Telegram e confirme a comunicação com o MCP.
