# Registro de desenvolvimento

## 10/12/2026 — Preparação da prévia pública

- Preparada a configuração de demonstração com uma planilha de 24 pessoas fictícias. O exemplo, os testes e a captura da interface usam dados inventados.
- Documentados o formato da tabela, a preparação do ambiente Windows e o uso do painel. A configuração pessoal, as outras planilhas, os registros locais e as capturas de trabalho ficam fora do Git.
- Executados os 26 testes com o Python do ambiente virtual. A planilha de demonstração foi conferida com o painel aberto e seu SHA-256 permaneceu idêntico.
- A prévia aguarda aprovação para publicação. A validação com uma tabela real e o empacotamento para Windows e Linux seguem pendentes.

## 11/12/2026 — Leitura do formato ODS

- Adicionado leitor OpenDocument somente leitura pela biblioteca padrão de Python. O perfil ODS lê a aba `dados` a partir da linha 5 e usa apenas os valores persistidos pelas fórmulas. Os perfis Excel e CSV continuam disponíveis.
- O perfil ODS interpreta `DT FINAL` como apresentação, ignora linhas sem parcelas e separa desconto e recompensa. O restante considera apenas o desconto. Os cards ocultam desconto igual a zero.
- Os 28 testes passaram pelo Python do `.venv`. O ODS fictício cobre cabeçalhos, parcelas, valores gravados, descontos, recompensas, apresentação divergente, preservação da última leitura e SHA-256.
- Conferido o painel localmente com o ODS operacional. A leitura retornou 56 pessoas com 88 parcelas e quatro alertas, sendo dois por restante negativo e dois por divergência na data de apresentação. A seleção foi preservada ao reabrir e o SHA-256 permaneceu idêntico.

## 11/12/2026 — Execução por scripts no Linux

- Adicionados os scripts Bash de preparação e início, com ambiente `.venv-linux/` separado e módulo de entrada compartilhado com o Windows. Os dois scripts têm modo Git `100755` e regra de final de linha LF.
- Conferidos os caminhos da aplicação e os nomes relativos nas configurações. Os 28 testes passaram no Windows. A planilha fictícia foi obtida de uma cópia do Git, aberta no painel Windows e manteve o SHA-256.
- No Git Bash, foi validada a sintaxe e, com Python simulado, a chamada a partir de outra pasta, a criação/reutilização do ambiente e as instruções em caso de dependência ausente.
- O WSL disponível só tinha o ambiente interno do Docker Desktop, e o motor do Docker estava parado. A instalação real das dependências em Linux, os testes em `.venv-linux`, a abertura do PySide6 e a identificação de bibliotecas de sistema de uma distribuição Linux seguem pendentes.

## 11/12/2026 — Identificação nos alertas

- Os cartões de alerta passaram a destacar o nome e a ordenar por nome e tipo de problema. A linha aparece como referência secundária apenas quando o nome está vazio. Para homônimos, o painel mostra o contexto das parcelas e das datas. A busca filtra os alertas em memória e atualiza ambos os contadores.
- Os 31 testes passaram pelo Python do `.venv`. A conferência visual com dados fictícios mostrou 6 alertas (4 por restante negativo, 1 por apresentação divergente e 1 por sobreposição) e uma redução de 6 para 2, depois 0, pela busca. A janela ficou sem rolagem horizontal, e o SHA-256 da tabela usada na conferência permaneceu idêntico.

