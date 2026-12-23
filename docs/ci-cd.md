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

A última etapa cria .env e .env.token apenas na máquina temporária do GitHub.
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
