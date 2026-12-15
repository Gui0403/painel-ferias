# Painel Diário de Férias

**Prévia em validação prática.** Aplicativo de desktop em Python e PySide6 para acompanhar o início e o retorno das férias e editar as parcelas de uma pessoa. O painel funciona localmente, sem servidor ou navegador. Ainda não há executáveis prontos para Windows ou Linux.

![Painel com 8 entradas e 6 apresentações na demonstração fictícia](docs/painel-exemplo.png)

## Primeira execução

Baixe e extraia o projeto. Abra um terminal na pasta que contém `requirements.txt`. Use Python 3.10 ou posterior e uma sessão gráfica. A preparação cria um ambiente virtual e instala `openpyxl` e `PySide6`. Essa etapa pode precisar de internet.

### Windows

No PowerShell, execute os três comandos em ordem. O primeiro cria a configuração da demonstração apenas se ainda não houver uma configuração local.

```powershell
if (-not (Test-Path -LiteralPath .\config.json)) { Copy-Item .\config.example.json .\config.json }
.\Preparar-Ambiente.cmd
.\Iniciar-Painel-Ferias.cmd
```

Os dois arquivos `.cmd` também funcionam com dois cliques. No uso diário, abra **Iniciar-Painel-Ferias.cmd**.

### Linux

Use Bash, Python 3 com `venv` e `ensurepip`, e a biblioteca `libxcb-cursor.so.0`. No Debian ou Ubuntu com Python 3.12, se esses componentes faltarem, use `sudo apt install python3.12-venv libxcb-cursor0`. Ajuste a versão do pacote conforme `python3 --version`.

```bash
cp -n config.example.json config.json
chmod +x preparar-ambiente.sh iniciar-painel-ferias.sh
./preparar-ambiente.sh
./iniciar-painel-ferias.sh
```

No uso diário, execute apenas `./iniciar-painel-ferias.sh`. Cada sistema usa seu próprio ambiente virtual. O Windows usa `.venv` e o Linux usa `.venv-linux`. A versão atual ainda precisa ser reconferida em uma distribuição Linux.

## Experimente com dados fictícios

1. Em **Tabela**, selecione `tabela-ferias-24-pessoas.xlsx`. A demonstração contém 24 pessoas inventadas.
2. Selecione o período **Hoje** e digite **10/12/2026** no campo de data. Devem aparecer 8 entradas e 6 apresentações.
3. Experimente **Nesta semana** e **Neste mês**. A entrada usa a data inicial e a apresentação usa o dia do retorno. A semana vai de segunda a domingo.
4. Busque um nome para filtrar os cartões e alertas. A busca inclui as pessoas ocultas por **Ver mais**. **Atualizar tabela** relê o arquivo escolhido.

**Situação no ano** considera a data selecionada, independentemente do período dos eventos. Cada grupo começa com até 8 pessoas e mostra o total encontrado. **Ver mais** revela até 12 pessoas por vez. **Ver menos** recolhe o grupo.

## Usar uma tabela própria

**Mantenha os dados reais fora do Git.** Para trabalhar com dados pessoais, use uma cópia extraída do projeto em uma pasta privada, sem controle de versão. Nunca substitua o arquivo de demonstração ou a captura pública por dados reais.

Coloque uma cópia da sua tabela ao lado do `config.json`. No arquivo de configuração local, ajuste `arquivo` para o nome exato, sem caminho, e confira `aba`, `primeira_linha_dados` e `colunas`. Se houver uma entrada para a extensão em `por_formato`, ela tem prioridade. O seletor lista as tabelas da pasta e guarda a escolha no `config.json`.

Cada pessoa ocupa uma linha. Cada uma das três parcelas ocupa três colunas consecutivas com dias, início e apresentação. A coluna de apresentação indica o dia do retorno. O último dia de férias é a véspera.

| Modelo | Local dos dados | Identificação | Parcelas | Desconto e recompensa |
| --- | --- | --- | --- | --- |
| Excel de demonstração ou CSV | Aba `Férias` no Excel, dados desde a linha 2 | A para identificação e B para nome | C–E, F–H, I–K | Desconto em L |
| ODS | Aba `dados`, dados desde a linha 5 | A para categoria, B para nome e C para identificação | D–F, G–I, J–L | Desconto em AL e recompensa em BL |

A leitura usa as posições configuradas e os resultados de fórmulas gravados no arquivo. No ODS, a coluna `DT FINAL` representa a apresentação e as linhas sem parcelas ficam fora das listas. O restante é calculado como **30 − dias das parcelas − descontos**. A recompensa é exibida separadamente.

## Editar com segurança

Teste em uma **cópia** da demonstração com outro nome. Feche a tabela no Excel ou no Calc antes de gravar.

1. Clique em **Editar férias** no cartão ou escolha uma pessoa na lista. Confira o nome e a linha de origem.
2. Em **Tipo de parcela**, escolha 30 dias, 15 + 15, 10 + 10 + 10 ou **Personalizado**. O assistente conserva as datas dos campos mantidos e destaca as datas que faltam. Alterar os dias manualmente ativa **Personalizado**.
3. Revise as datas, as parcelas que serão limpas, o saldo e os alertas. A apresentação é recalculada somando os dias à data inicial. Trocar o tipo não grava nada.
4. Use **Cancelar** para descartar ou **Salvar alterações** para gravar. Preenchimento incompleto, data inválida, dias inválidos, inversão cronológica e sobreposição bloqueiam a gravação. Durações fora do padrão, remoções e restante negativo pedem confirmação.

O painel edita apenas as parcelas. Cadastro, descontos, recompensas e a aba de relatório ficam fora da edição.

| Formato | Leitura | Limites da edição |
| --- | --- | --- |
| ODS | Sim | Perfil `dados`, com as posições indicadas acima. |
| XLSX | Sim | Modelo de demonstração ou perfil `dados` configurado em `por_formato` para `.xlsx`. |
| XLSM | Sim | Somente leitura para preservar macros. |
| CSV | Sim | Apenas na estrutura mapeada, com um registro por linha, largura exata em todas as linhas e sem fórmulas. O padrão é UTF-8 e vírgula. |

O painel preserva as fórmulas simples de apresentação reconhecidas que somam início e dias da mesma parcela e atualiza o resultado em cache. Ao limpar a parcela, o cache é esvaziado. Um editor externo pode exibir zero ao recalcular uma soma vazia. Fórmulas nos campos de dias ou início, fórmulas desconhecidas na apresentação afetada, proteção de planilha e células mescladas podem impedir a gravação. O painel não recalcula a pasta de trabalho inteira.

### Backup e desfazer

Antes de substituir a tabela, o painel relê um arquivo temporário, compara pessoas e parcelas, confere se a fonte mudou e cria uma cópia em `backups-ferias/` ao lado da tabela. Se o arquivo mudar fora do painel, recarregue e revise os dados antes de tentar outra vez.

**Desfazer última edição** verifica a tabela e o backup, pede confirmação e guarda o estado atual antes de restaurar. A ação vale para a última edição da pasta, na tabela correspondente. O registro de restauração fica em `~/.painel-ferias/`, no perfil local do usuário.

O painel não envia os dados da tabela à internet. Backups contêm a planilha inteira. Proteja a pasta, confira as configurações de sincronização de outros aplicativos e mantenha tabelas, cópias, capturas pessoais, logs e `config.json` fora do repositório.

## Testes

A suíte usa dados fictícios e arquivos temporários. Execute na raiz do projeto após preparar o ambiente.

**Windows**

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -v
```

**Linux**

```bash
./.venv-linux/bin/python -B -m unittest discover -v
```
