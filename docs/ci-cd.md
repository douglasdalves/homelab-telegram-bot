# Etapa 1 — Integração contínua

O [workflow CI](../.github/workflows/ci.yaml) verifica o código sem publicar
imagens ou atualizar o servidor. Ele usa dados fictícios e dispensa secrets.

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

- `permissions` limita o token do workflow à leitura do conteúdo do repositório.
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

`load: true` disponibiliza a imagem no Docker do runner. Com `push: false`,
ela fica local. Consulte o tamanho em **Summary**. Esse valor representa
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
