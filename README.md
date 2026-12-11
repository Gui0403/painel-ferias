# Painel Diário de Férias

> **Prévia em validação prática.** A leitura do perfil ODS foi conferida localmente. A validação em uma distribuição Linux e o empacotamento para Windows e Linux seguem pendentes. A prévia ainda não oferece executáveis.

Painel local em Python e PySide6 para acompanhar férias a partir de uma planilha na pasta do projeto. O seletor aceita OpenDocument (`.ods`), Excel (`.xlsx` e `.xlsm`) e CSV (`.csv`). A leitura é somente leitura e os dados da planilha ficam no computador.

![Prévia do painel com dados fictícios](docs/painel-exemplo.png)

## O que o painel mostra

- Entradas e apresentações filtradas pela data do evento, com as opções **Hoje**, **Nesta semana** e **Neste mês**.
- Situação no ano, com as listas de quem ainda não tirou férias e de quem já terminou.
- Cartões com nome, parcela, datas e restante. Descontos e recompensas positivas aparecem separadamente.
- Alertas em linguagem simples, com nome em destaque e sem matrícula. A busca por nome filtra as listas e os alertas sem reler a planilha.

## Formato da planilha

O mapeamento usa posições de coluna. O modelo Excel/CSV tem uma linha por pessoa e três blocos com dias, início e apresentação. O perfil ODS lê a aba `dados` a partir da linha 5, com parcelas em D–F, G–I e J–L. A coluna `DT FINAL` é a data de apresentação. O último dia de férias é o dia anterior.

No ODS, o desconto em AL entra no restante, calculado como 30 menos os dias das parcelas e os descontos. A recompensa em BL é exibida à parte e não é deduzida. O painel usa os valores já gravados, sem recalcular fórmulas ou consultar a aba `relatorio`. Linhas ODS sem parcelas ficam fora das listas.

Copie `config.example.json` para `config.json` na primeira execução. Se já houver uma configuração, incorpore a seção `por_formato` para usar o perfil ODS. Coloque um arquivo com estrutura compatível na pasta do projeto e escolha-o no seletor **Tabela**. Para experimentar, selecione `tabela-ferias-24-pessoas.xlsx` e a data `10/12/2026`.

## Windows

Com Python 3.10 ou posterior, rode os scripts abaixo na pasta do projeto ou abra-os com dois cliques. O primeiro prepara o `.venv` e instala as dependências de `requirements.txt`.

```powershell
.\Preparar-Ambiente.cmd
.\Iniciar-Painel-Ferias.cmd
```

## Linux

Use Python 3.10 ou posterior com o módulo `venv` e uma sessão gráfica. O primeiro script prepara o `.venv-linux`, separado do ambiente Windows.

```bash
./preparar-ambiente.sh
./iniciar-painel-ferias.sh
```

Os scripts foram conferidos em Git Bash com um ambiente simulado. A instalação e a abertura do painel em uma distribuição Linux ainda precisam ser validadas.

## Privacidade

A planilha é aberta somente para leitura e seus dados não são enviados à internet. A tabela de demonstração, a captura e os testes usam dados fictícios. Tabelas locais, `config.json`, logs e capturas de trabalho ficam fora do Git.

## Testes

No Windows:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -v
```

No Linux:

```bash
./.venv-linux/bin/python -B -m unittest discover -v
```
