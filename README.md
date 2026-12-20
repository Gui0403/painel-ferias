# Painel de Férias

Aplicativo de desktop para acompanhar quem entra e quem volta de férias a partir das planilhas de cada ano e para editar as parcelas de uma pessoa com prévia, backup e desfazer. Funciona no próprio computador, sem servidor, sem navegador e sem internet.

**Painel de Férias · Desenvolvido por Gui0403 (Martinez) · 2026** · Licença MIT

![Demonstração do Painel de Férias com dados fictícios: abre na planilha de 2026, lista as planilhas da pasta e troca para 2025, mostra quem entra e quem se apresenta na semana, destaca os alertas de uma pessoa, edita uma parcela com prévia de apresentação e saldo, salva com backup, desfaz e termina na janela Sobre](docs/demo-painel-ferias.gif)

Vídeo gravado da interface real com a demonstração fictícia ([MP4 com mais nitidez](docs/demo-painel-ferias.mp4)).

## Usar o executável (sem instalar nada)

Baixe na página de [Releases](https://github.com/Gui0403/painel-ferias/releases) o arquivo do seu sistema. Python, PySide6 e o resto já vêm dentro do arquivo, e o painel funciona sem internet.

| Sistema | Arquivo |
| --- | --- |
| Windows 10 ou 11 (64 bits) | `PainelFerias-v1.0.0-windows.exe` |
| Linux x86-64 (Ubuntu 22.04, Debian 12, Fedora 40 ou mais novos) | `PainelFerias-v1.0.0-linux.AppImage` |

1. Coloque o executável **na mesma pasta das planilhas** de cada ano, por exemplo `Férias/` com `Férias 2025.ods` e `Férias 2026.ods`. Valem `.ods`, `.xlsx`, `.xlsm` e `.csv`.
2. Abra o executável. O seletor **Tabela** lista as planilhas da pasta em ordem de ano (as sem ano no nome ficam por último) e abre a do ano mais recente. Troque de ano pelo seletor, sem reiniciar.
3. O painel lembra a última planilha escolhida no perfil do usuário (`~/.painel-ferias/`). Nada é gravado ao lado das planilhas, exceto os backups das edições em `backups-ferias/`.

Se a pasta não tiver planilhas, o painel avisa e oferece **Escolher outra pasta**. Arquivos temporários do Excel e do LibreOffice (`~$…`, `.~lock…`), arquivos ocultos e a pasta `backups-ferias/` ficam fora da lista. Se uma planilha não abrir, o painel mostra o aviso e continua com a última leitura válida.

### Windows: aviso do SmartScreen

O executável não tem assinatura digital paga, então na primeira vez o Windows pode mostrar **"O Windows protegeu o computador"**. Clique em **Mais informações** e depois em **Executar assim mesmo**. Confira antes o SHA-256 do arquivo com o valor publicado nas notas da versão:

```powershell
Get-FileHash .\PainelFerias-v1.0.0-windows.exe -Algorithm SHA256
```

### Linux: AppImage

Dê permissão de execução e abra pelo gerenciador de arquivos ou pelo terminal:

```bash
chmod +x PainelFerias-v1.0.0-linux.AppImage
./PainelFerias-v1.0.0-linux.AppImage
```

Se o sistema não tiver FUSE (aparece um erro citando `libfuse.so.2`), rode `./PainelFerias-v1.0.0-linux.AppImage --appimage-extract-and-run`. O pacote traz as bibliotecas do Qt e usa do sistema só o que todo desktop Linux já tem: driver gráfico OpenGL, X11 (ou XWayland), fontconfig e glibc 2.35 ou mais nova.

### Créditos

Clique em **Sobre**, no rodapé, para ver nome, versão, ano, autor e licença. O rodapé mostra sempre: Painel de Férias · Desenvolvido por Gui0403 (Martinez) · 2026.

## Rodar pelo código-fonte

Baixe e extraia o projeto. Abra um terminal na pasta que contém `requirements.txt`. Use Python 3.10 ou posterior e uma sessão gráfica. A preparação cria um ambiente virtual e instala `openpyxl` e `PySide6`. Essa etapa pode precisar de internet.

### Windows

No PowerShell, execute os dois comandos em ordem. Não é preciso `config.json`: o painel lista as planilhas da pasta do projeto, incluindo a demonstração.

```powershell
.\Preparar-Ambiente.cmd
.\Iniciar-Painel-Ferias.cmd
```

Os dois arquivos `.cmd` também funcionam com dois cliques. No uso diário, abra **Iniciar-Painel-Ferias.cmd**.

### Linux

Use Bash, Python 3 com `venv` e `ensurepip`, e a biblioteca `libxcb-cursor.so.0`. No Debian ou Ubuntu com Python 3.12, se esses componentes faltarem, use `sudo apt install python3.12-venv libxcb-cursor0`. Ajuste a versão do pacote conforme `python3 --version`.

```bash
chmod +x preparar-ambiente.sh iniciar-painel-ferias.sh
./preparar-ambiente.sh
./iniciar-painel-ferias.sh
```

No uso diário, execute apenas `./iniciar-painel-ferias.sh`. Cada sistema usa seu próprio ambiente virtual. O Windows usa `.venv` e o Linux usa `.venv-linux`.

## Experimente com dados fictícios

1. Em **Tabela**, selecione `tabela-ferias-24-pessoas.xlsx`. A demonstração contém 24 pessoas inventadas.
2. Selecione o período **Hoje** e digite **10/12/2026** no campo de data. Devem aparecer 8 entradas e 6 apresentações.
3. Experimente **Nesta semana** e **Neste mês**. A entrada usa a data inicial e a apresentação usa o dia do retorno. A semana vai de segunda a domingo.
4. Busque um nome para filtrar os cartões e alertas. A busca inclui as pessoas ocultas por **Ver mais**. **Atualizar tabela** relê o arquivo escolhido.

**Situação no ano** considera a data selecionada, independentemente do período dos eventos. Cada grupo começa com até 8 pessoas e mostra o total encontrado. **Ver mais** revela até 12 pessoas por vez. **Ver menos** recolhe o grupo.

## Usar uma tabela própria

**Mantenha os dados reais fora do Git.** Para trabalhar com dados pessoais, use uma cópia extraída do projeto em uma pasta privada, sem controle de versão. Nunca substitua o arquivo de demonstração ou a captura pública por dados reais.

Com o executável, basta colocar as planilhas na mesma pasta: o mapeamento de colunas abaixo já vem embutido e nenhum `config.json` é necessário. Para outro layout, crie um `config.json` na pasta a partir de `config.example.json` e ajuste `aba`, `primeira_linha_dados` e `colunas`. Se houver uma entrada para a extensão em `por_formato`, ela tem prioridade. Quando existe `config.json`, o campo `arquivo` define a planilha inicial e o seletor guarda a escolha nele.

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

## Gerar os executáveis

Os executáveis são gerados pelo GitHub Actions (`.github/workflows/executaveis.yml`), cada um no próprio sistema, sem compilação cruzada: o Windows em `windows-latest` com PyInstaller em arquivo único e o Linux num contêiner Ubuntu 22.04 que monta a AppImage (`empacotamento/construir-linux.sh`). Antes de publicar, o fluxo roda a suíte de testes, abre o executável numa pasta fictícia com três anos (`python -m tests.ficticio PASTA`) e grava o SHA-256 de cada arquivo. No Linux, o teste repete a abertura sem rede em Ubuntu 22.04, Ubuntu 24.04, Debian 12 e Fedora 40.

### Vídeo de demonstração

O vídeo do topo é gerado por `ferramentas/gravar_demo.py`, que abre o painel de verdade numa pasta temporária só com dados fictícios, percorre as telas numa ordem fixa e monta o MP4 e o GIF em `docs/` com o ffmpeg. Para refazer o vídeo numa nova versão:

```powershell
.\.venv\Scripts\python.exe -m pip install imageio-ffmpeg
.\.venv\Scripts\python.exe -B ferramentas\gravar_demo.py
```

O script recusa rodar se a planilha de demonstração não for a publicada (conferida pelo SHA-256) ou se aparecer na pasta temporária qualquer arquivo que ele não criou. Ele não aceita caminho de planilha: nunca usa planilhas reais.

## Licença

MIT. Copyright (c) 2026 Gui0403. Veja [LICENSE](LICENSE).
