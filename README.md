# Painel Diário de Férias

> **Prévia em validação prática.** Este projeto ainda não é uma versão final. Ele será usado com uma tabela real, corrigido a partir desse uso e só depois empacotado para Windows e Linux.

Painel local em Python e PySide6 para acompanhar férias a partir de uma tabela Excel ou CSV que fica na mesma pasta do sistema. A leitura é local e somente leitura: o painel não altera a planilha e não envia dados para a internet.

![Prévia do painel com dados fictícios](docs/painel-exemplo.png)

## Recursos atuais

- Filtro **Hoje**, **Nesta semana** e **Neste mês**, sempre pela data do evento.
- Listas de quem está **entrando de férias** e de quem está **apresentando-se de férias**.
- Seção de situação no ano: quem ainda não tirou férias e quem já terminou.
- Seletor de tabela da pasta, útil para alternar entre anos como 2025 e 2026.
- Cartões limpos, sem matrícula, mostrando parcela, datas, descontos e restante.
- Alertas em linguagem simples para datas sobrepostas, restante negativo e outras inconsistências.
- Busca por nome sem reler a tabela.
- Paleta verde-musgo e layout pensado para pouca poluição visual.

## Como a tabela é lida

A estrutura atual espera uma linha por pessoa, com matrícula, nome, três blocos de parcela lado a lado e uma coluna final de dispensa por desconto em férias. Cada bloco contém dias da parcela, início das férias e apresentação.

O término é calculado como o dia anterior à apresentação. O restante é calculado assim:

```text
Restante = 30 - soma das parcelas preenchidas - descontos
```

Os nomes das colunas podem variar; o mapeamento é feito por posição/letra de coluna na configuração local.

## Como executar no Windows

Instale o Python 3.10 ou posterior. Na pasta do projeto, copie `config.example.json` para `config.json` na primeira execução:

```powershell
Copy-Item config.example.json config.json
```

Abra `Preparar-Ambiente.cmd` com dois cliques para criar o `.venv` e instalar as dependências. Depois, abra `Iniciar-Painel-Ferias.cmd`. No PowerShell, na pasta do projeto:

```powershell
.\Preparar-Ambiente.cmd
.\Iniciar-Painel-Ferias.cmd
```

O iniciador usa o Python do `.venv` do projeto. As dependências diretas ficam em `requirements.txt`. Para experimentar a planilha fictícia incluída, selecione `tabela-ferias-24-pessoas.xlsx` e a data `10/12/2026`.

## Privacidade

- A tabela é aberta somente para leitura.
- Nenhum dado é enviado para a internet.
- O repositório contém apenas exemplo e testes com pessoas fictícias.
- Tabelas reais, `config.json` local, logs e capturas com dados reais ficam fora do Git.

## Limitações da prévia

- A validação com a tabela real ainda está pendente.
- A estrutura da tabela precisa seguir o formato em blocos descrito acima ou ser mapeada na configuração.
- Ainda não há executável `.exe` para Windows nem executável Linux publicado.

## Próximos passos

- Usar na prática e corrigir o que aparecer.
- Confirmar mapeamento e contadores com a tabela real.
- Avaliar exportação/impressão se houver necessidade.
- Fazer os ajustes finais e empacotar para Windows e Linux após a validação.

## Testes

Os testes usam dados fictícios e devem ser executados pelo Python do `.venv` do projeto.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -v
```
