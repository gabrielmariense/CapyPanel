# Primeiros passos

Esta página leva você do primeiro início até a sua primeira lista de PCs, verificada e conectada.
O guia que o CapyPanel mostra na primeira vez que cada tela abre apresenta a própria janela.

## Rodar o CapyPanel <a id="start-run-capypanel"></a>

1. [Baixe o zip](download.pt-BR.md#baixar-o-capypanel) e descompacte.
2. Rode o **CapyPanel.exe**. Uma tela de abertura com a capivara e a versão aparece enquanto ele
   carrega.

O CapyPanel roda no Windows 10 22H2 ou no Windows 11. A Área de Trabalho Remota funciona de cara.
Para o VNC você também precisa de um visualizador: o [UltraVNC](https://uvnc.com) ou o
[RealVNC Viewer](https://www.realvnc.com/en/connect/download/viewer/).

![A página inicial: a barra lateral à esquerda, a capivara e o nome do app, e um bloco para cada ferramenta](images/home-dark-pt-BR.png)

O CapyPanel abre na página inicial, com um bloco para cada ferramenta: **Hosts** (Ctrl+1),
**Impressoras** (Ctrl+2), **Limpeza de perfis** (Ctrl+3) e **SSH** (Ctrl+4). Clique em **Hosts**
para começar.

Na primeira vez que cada tela abre, um guia de poucos cartões mostra o que há nela, num PC ou numa
impressora de exemplo que some quando ele termina. O resto da janela fica escurecido até você
terminar ou clicar em **Pular**. O **Ajuda > Guia desta tela** mostra o guia de novo.

![O primeiro cartão do guia do Hosts, Suas listas, ao lado da lista de listas na janela escurecida, com o PC de exemplo escolhido](images/guide-card-dark-pt-BR.png)

??? note "Mais sobre o início"

    - A barra de título mostra a versão, como em "Padrão — CapyPanel 0.26.1". O **Ajuda > Sobre o
      CapyPanel** acrescenta o número de build e o commit, como em "Build: build 518 · commit
      abc1234"; um número de build maior é um build mais novo. Clique na versão ali para copiar os
      dois, e informe-a ao relatar um problema.
    - O primeiro início fala o idioma em que o Windows aparece: português para qualquer português,
      inglês para os outros. **Configurações > CapyPanel > Geral > Idioma** muda isso.
    - Roda uma cópia por usuário do Windows. Abrir o CapyPanel de novo traz a janela aberta para a
      frente, inclusive da bandeja.
    - Enquanto um guia roda, só os botões do cartão funcionam, e nada é lido do exemplo nem salvo.
      Quem usava o CapyPanel antes da 0.26 não recebe os guias sozinho; o **Ajuda > Mostrar todos
      os guias de novo** traz todos de volta, cada um na próxima vez que a tela dele abrir.
    - A página inicial é o botão de cima da barra lateral, o **Exibir > Início** e o **Ctrl+0**.
      Todas as ferramentas estão sempre lá; não há nada para ligar. Para começar em outro lugar,
      defina **Configurações > CapyPanel > Geral > Abrir ao iniciar** como a última ferramenta usada,
      ou como uma delas pelo nome.
    - Os blocos dizem para que serve cada ferramenta: Hosts "Seus computadores: conecte, veja quem
      está logado, verifique-os.", Impressoras "Suas impressoras: status e toner, páginas web,
      relatórios.", Limpeza de perfis "Os perfis de um PC: veja quais podem ser excluídos.", SSH
      "Seus servidores e switches: conecte por SSH, veja quais respondem." Os blocos ficam em duas
      fileiras iguais, Hosts e Impressoras em cima de Limpeza de perfis e SSH; uma janela estreita
      os distribui em mais fileiras.

## Adicionar os seus primeiros hosts <a id="start-add-your-first-hosts"></a>

![A janela do Hosts: grupos à esquerda, os hosts no meio, os detalhes de um host à direita](images/main-window-dark-pt-BR.png)

1. **Inventário > Adicionar host…** (Ctrl+N).
2. Digite um **Nome** e um **Endereço**, um nome de computador ou endereço IP. Deixe o endereço em
   branco se o nome *for* o nome do computador (por exemplo `PC-1234`).
3. Escolha um **Grupo**, acrescente **Tags** se quiser (digite uma e aperte Enter) e clique em
   **Adicionar**.

As edições são salvas no arquivo da lista na hora; não há botão Salvar. Para adicionar muitos hosts
de uma vez, de uma planilha ou de outro inventário, veja
[Adicionar hosts de uma planilha](hosts/host-lists.pt-BR.md#adicionar-hosts-de-uma-planilha). Para
criar grupos, veja [Listas de hosts](hosts/host-lists.pt-BR.md).

??? note "Mais sobre adicionar hosts"

    - Uma lista nova começa com um grupo, **Grupo padrão**. **Inventário > Adicionar grupo…**
      (Ctrl+Shift+N) cria outro; com um grupo selecionado, o novo fica dentro dele. Já o **+** ao
      lado do título **Grupos**, e o botão direito no título ou num espaço vazio, adicionam um no
      nível superior.
    - **Sem grupo** também é uma opção, para um host que ainda não pertence a lugar nenhum.
    - O **Perfil de conexão** diz como acessar o host; "Do grupo" segue o perfil do grupo (veja
      [Conectando](hosts/connecting.pt-BR.md)).
    - Na caixa Tags, Backspace numa caixa vazia traz a última tag de volta para edição.
    - Uma lista vazia mostra os botões **Adicionar host…** e **Importar hosts…** ali mesmo.

## Verificar e conectar <a id="start-check-them-and-connect"></a>

1. Clique em **Atualizar todos** na barra de ferramentas (F5). A coluna **Status** diz quais hosts
   estão online, e **Usuário** quem está logado.
2. Selecione um host: o painel de detalhes mostra os botões dele, a conexão, quem está logado e o
   que o PC é.
3. Dê um clique duplo no host, ou aperte **Enter**, para abrir a tela dele.

Veja [Verificando hosts](hosts/checking.pt-BR.md), [Conectando](hosts/connecting.pt-BR.md) e
[Comandos em um host](hosts/commands.pt-BR.md) para os próximos passos.

??? note "A janela, parte por parte"

    | Parte | O que mostra |
    |---|---|
    | **Barra lateral** (borda esquerda) | O **Início** (Ctrl+0) no topo, depois um ícone por ferramenta, **Hosts** (Ctrl+1), **Impressoras** (Ctrl+2), **Limpeza de perfis** (Ctrl+3) e **SSH** (Ctrl+4), e o **?** da ajuda (F1) e as **Configurações** (Ctrl+,) embaixo. Onde você está tem um quadrado colorido atrás do ícone |
    | **Barra de ferramentas** (topo) | Os botões da ferramenta aberta. Para o Hosts: **Conectar**, **Atualizar todos**, **Ler dados dos PCs**, **Comandos**, **Inventário** e **Relatório** |
    | **Painel de grupos** (esquerda) | O nome da lista aberta no topo, como um menu que troca de lista. Depois "Todos os hosts", com quantos hosts a lista tem, e "Sem grupo", com quantos não estão em nenhum. Depois **Grupos**, com um botão **+** para adicionar um, e **Tags**; arraste a linha acima de Tags para dar mais espaço a um dos dois, e isso fica guardado |
    | **Painel de hosts** (meio) | A caixa de pesquisa acima dos hosts do grupo ou da tag selecionada, com **Status** e **Usuário** |
    | **Painel de detalhes** (direita) | O host selecionado: o nome e o status dele, uma grade de botões para os [comandos](hosts/commands.pt-BR.md) dele, depois **Conexão**, quem está **logado**, os **dados do PC**, as **tags** e as **notas**. Clique em qualquer valor para copiá-lo. Sem nada selecionado, quantos hosts estão exibidos e quantos estão online, offline, não encontrados ou não verificados; com vários, quem e o que eles são (veja [Ver vários hosts de uma vez](hosts/checking.pt-BR.md#hosts-checking-see-several-hosts-at-once)) |
    | **Barra de status** | A lista aberta e as contagens dela, como em "Compartilhada · Clínica · 8 hosts · 3 online · 1 selecionado". Deixe o mouse sobre ela para ver o caminho do arquivo da lista; um clique o copia |

    A barra de menus é a mesma em toda ferramenta. **Arquivo** abre as **Configurações…** (Ctrl+,) e
    o **Sair** (Ctrl+Q). **Exibir** leva ao **Início** e a cada ferramenta, e depois mostra ou
    esconde os painéis, a **Barra de ferramentas** e a **Barra de status**; no Hosts ele também
    guarda **Personalizar o painel de detalhes…**, **Mostrar domínio dos usuários** e
    **Histórico…** (Ctrl+H, veja [O histórico](hosts/commands.pt-BR.md#commands-the-history)). No
    Hosts, no Impressoras e no SSH ele também tem **Classificar por** e **Colunas** para a tabela
    da ferramenta, e a Limpeza de perfis tem **Classificar por** para a aba da frente. Ele fica
    aberto enquanto você marca. **Ajuda** tem **Guia desta tela**, **Mostrar todos os guias de
    novo**, **Ajuda desta tela**, **Documentação**, **Relatar um problema**, **Procurar nova
    versão…** e **Sobre o CapyPanel**. Quando sai uma versão mais nova, um botão **Nova versão**
    aparece na ponta direita da barra de menus (veja [Atualizar o
    CapyPanel](download.pt-BR.md#atualizar-o-capypanel)).

??? note "Organizar a janela"

    - Arraste a borda entre dois painéis para movê-la, ou dê um **clique duplo** na borda direita
      do **painel de grupos** ou do **painel de hosts** para ajustar esse painel ao que tem dentro.
    - Clique com o botão direito nos títulos das colunas da tabela de hosts, ou use **Exibir >
      Colunas**, para escolher quais aparecem, ou em **Ajustar colunas ao conteúdo** para ajustar
      todas ao texto delas; um clique duplo na borda de uma coluna ajusta só ela. O nome e o
      **Status** sempre aparecem: lá eles ficam marcados e esmaecidos.
    - Arraste o título de uma coluna para mudá-la de lugar; o nome fica sempre em primeiro. O
      **Restaurar a ordem das colunas**, no mesmo menu, as põe de volta. O **Classificar por** e o
      **Copiar ▸** seguem a ordem da tela. Cada ferramenta guarda a sua ordem, nas suas
      configurações.
    - Quando a janela fica estreita demais para as colunas, o **Endereço** estreita primeiro,
      cortado no meio para as duas pontas aparecerem, e o **Status** fica com a largura inteira.
    - Com **Configurações > CapyPanel > Geral > Linhas** em **Compactas**, as linhas das tabelas
      ficam cerca de um quarto mais baixas e as linhas dos detalhes, mais próximas, para caber
      mais na tela.
    - As larguras são salvas para a próxima vez, e nada as redimensiona por trás, nem uma
      atualização nem trocar de lista.

??? note "O menu do botão direito de um host"

    Clique com o botão direito num host para conectar, para atualizá-lo com **Atualizar host**, para
    executar um dos seus quatro primeiros comandos rápidos ou abrir **Todos os comandos…**, para
    copiar uma coluna em **Copiar ▸**, ou para editá-lo, movê-lo ou removê-lo. Com vários hosts
    selecionados, o menu também escolhe a conta com que os comandos deles rodam, em **Comandos como
    ▸**. O **Copiar** lista todas as colunas que a tabela mostra, uma linha por host selecionado, e
    o **Endereço** mantém o Ctrl+Shift+C. O botão direito num espaço vazio oferece **Adicionar
    grupo…** no painel de grupos, e **Adicionar host…** e **Adicionar grupo…** na lista de hosts.

## Esconder partes do painel de detalhes <a id="start-hide-parts-of-the-details-panel"></a>

1. **Exibir > Personalizar o painel de detalhes…**, ou o botão direito no painel de detalhes.
2. Na aba **Informações**, desmarque o que você não usa: **Conexão**, **Usuários logados**, **Dados
   do PC**, **Tags** ou **Notas**.

"Esconder uma parte não para nenhuma verificação." O pé do painel passa a dizer quantas estão
ocultas, como em "2 partes ocultas · Personalizar…". O nome do host, o status dele e o aviso de
reinício pendente sempre aparecem. A escolha "Vale só para você, neste PC." A outra aba, **Comandos
rápidos**, escolhe os seus botões (veja
[Escolher os seus comandos rápidos](hosts/commands.pt-BR.md#escolher-os-seus-comandos-rapidos)).

## Fechar o CapyPanel, ou deixá-lo na bandeja <a id="start-close-capypanel-or-keep-it-in-the-tray"></a>

1. Clique no **✕** da janela. O CapyPanel pergunta "Manter o CapyPanel aberto na bandeja?"
2. Clique em **Manter na bandeja** para ele continuar trabalhando em segundo plano, ou em **Sair**
   para fechá-lo.
3. Para não ver mais a pergunta, marque **Não perguntar de novo**, ou escolha uma resposta em
   **Configurações > CapyPanel > Geral > Ao fechar**.

O **Arquivo > Sair** (Ctrl+Q) e o Windows fazendo logoff sempre fecham. Na bandeja, a
[atualização sozinha](printers/checking.pt-BR.md#atualizar-as-impressoras-sozinho) da ferramenta
Impressoras e os avisos continuam funcionando; sair os interrompe.

Na bandeja, o ícone do CapyPanel tem a mesma contagem vermelha da barra lateral. Um clique abre a
janela de novo.

![O menu da bandeja: Abrir o CapyPanel, as impressoras que requerem atenção e Sair do CapyPanel](images/tray-menu-dark-pt-BR.png)

??? note "Mais sobre a bandeja e sair"

    - Embaixo da pergunta: "A atualização sozinha e os avisos continuam funcionando enquanto o
      CapyPanel estiver na bandeja. Sair os interrompe." O **Manter na bandeja** é o padrão, e o
      **Cancelar** mantém a janela aberta.
    - O **Ao fechar** tem **Perguntar sempre** (o padrão, que pergunta a cada ✕), **Manter aberto na
      bandeja** e **Sair**; os dois últimos nunca perguntam.
    - O menu da bandeja tem o **Abrir o CapyPanel** em negrito, uma linha por ferramenta com algo a
      relatar, como "3 impressoras requerem atenção…", que abre aquela ferramenta com só esses itens
      listados, e o **Sair do CapyPanel**.
    - Sair enquanto a Limpeza de perfis exclui perfis pergunta antes: "Sair agora cancela
      os perfis ainda na fila. O perfil sendo excluído em cada host termina primeiro; o CapyPanel
      sai depois disso." O **Cancelar o restante e sair** faz isso; o **Continuar** mantém o
      CapyPanel aberto (veja [Excluir perfis](profiles/user-profiles.pt-BR.md#excluir-perfis)).
    - Sair com conexões SSH abertas pergunta uma vez, como em "Sair do CapyPanel com 2 conexões
      abertas?" (veja [Quando uma conexão termina](ssh/ssh.pt-BR.md#quando-uma-conexao-termina)).

## Pedir ajuda, ou relatar um problema <a id="start-get-help-or-report-a-problem"></a>

- **Ajuda > Ajuda desta tela** (F1), ou o **?** embaixo na barra lateral, abre este site na parte do
  que está na tela: Primeiros passos a partir do Início, a página da ferramenta a partir dela.
  Nas Configurações, o **?** embaixo da lista de páginas e a F1 abrem a parte da página exibida, e
  a maioria das janelas tem um **?** no começo da fileira de botões, para a parte dela.
- Um aviso ou um erro tem **O que isso significa?** embaixo do texto, e a F1 faz o mesmo: abre a
  linha da mensagem em "Mensagens que podem aparecer", destacada, com o que ela quer dizer e o que
  fazer. A faixa vermelha de um comando que falhou também tem o link.
- **Ajuda > Documentação** abre este site, em português quando o app está em português.
- **Ajuda > Guia desta tela** mostra o guia da tela atual de novo, e **Ajuda > Mostrar todos os
  guias de novo** traz todos os guias de volta.
- **Ajuda > Procurar nova versão…** procura uma versão mais nova (veja
  [Baixar e atualizar](download.pt-BR.md#atualizar-o-capypanel)).
- **Ajuda > Relatar um problema** abre uma issue nova no GitHub já com a versão, o Windows, o tema,
  o idioma, o Qt e o Python. Nunca inclui nome de usuário, computador, domínio nem caminho de
  arquivo.
- **Ajuda > Sobre o CapyPanel** abre as Configurações na página **Sobre**, com a versão para copiar,
  as licenças, onde o CapyPanel guarda os arquivos e o **Abrir pasta de logs** (veja
  [Configurações e arquivos](settings-and-files.pt-BR.md#sobre)).

## Atalhos de teclado <a id="start-keyboard-shortcuts"></a>

Estas são as teclas com que o CapyPanel começa. O **Configurações > CapyPanel > Atalhos de
teclado** as muda, menos F1, Esc, Ctrl+F, Tab e Ctrl+Shift+W, que ficam reservadas ao próprio
CapyPanel (veja
[Configurações e arquivos](settings-and-files.pt-BR.md#capypanel-atalhos-de-teclado)).

| Atalho | Ação |
|---|---|
| Enter (na lista de hosts) | Abrir uma conexão com os hosts selecionados |
| Ctrl+F / Esc | Pesquisar na lista inteira / encerrar a pesquisa |
| F5 | Atualizar os hosts exibidos, verificando o que está marcado no painel do botão Atualizar |
| Ctrl+M | A janela Comandos para um endereço que não está na lista |
| Ctrl+E | Abrir o compartilhamento C$ do host selecionado |
| Ctrl+Shift+O | Abrir um caminho no host selecionado |
| Ctrl+Shift+U | Abrir a pasta do usuário logado |
| Ctrl+Shift+M | O Gerenciamento do Computador, apontado para o host selecionado |
| Ctrl+Shift+C | Copiar os endereços dos hosts selecionados |
| Ctrl+N / Ctrl+Shift+N | Adicionar host / Adicionar grupo |
| F2 / Del | Editar / remover a seleção |
| Ctrl+0 / Ctrl+1 / Ctrl+2 / Ctrl+3 / Ctrl+4 | Início / a ferramenta Hosts / a ferramenta Impressoras / a Limpeza de perfis / a ferramenta SSH |
| Ctrl+O | Abrir um arquivo de lista de hosts |
| F1 | Ajuda da tela em que você está |
| Ctrl+, | Configurações |
| Ctrl+Q | Sair |

??? note "Usar só o teclado"

    - O **Tab** passa por cada janela na ordem de leitura. Um anel na cor de destaque do tema mostra
      onde o teclado está: sempre num campo, e em qualquer outra coisa depois que uma tecla levou o
      teclado até ela. Numa tabela, ele contorna a linha atual.
    - A tecla de menu, ou **Shift+F10**, abre o menu que o botão direito abre: na linha atual de uma
      tabela, na aba atual, no cursor de um terminal SSH, ou no cursor de texto de um campo.
    - A barra lateral é uma parada só do Tab, e a lista de páginas das Configurações também: as
      setas **para cima** e **para baixo** andam por ela, e **Enter** ou **Espaço** abre o que está
      com o anel. Da lista das Configurações, o Tab segue para a página exibida.
    - No Início, as setas andam entre os blocos, e Enter ou Espaço abre um.
    - Uma fileira de abas é uma parada só: as setas **para a esquerda** e **para a direita** vão
      para a próxima aba, e **Home** e **End** para a primeira e a última.
    - Cada link numa linha de texto é uma parada própria. Uma área com rolagem, como os detalhes ou
      uma página das Configurações, só é uma parada enquanto tem mais para rolar.
    - O **Exibir > Classificar por** classifica a tabela da ferramenta, e o **Exibir > Colunas**
      escolhe as colunas dela, como os títulos das colunas fazem com um clique e com o botão
      direito.

## Mensagens que você pode ver <a id="start-messages-you-may-see"></a>

| Mensagem | O que significa | O que fazer |
|---|---|---|
| <a id="app-error-logged"></a>"Algo deu errado. Os detalhes foram salvos no log do aplicativo." | Algo falhou dentro do próprio CapyPanel | **Copiar tudo** e colar no **Relatar um problema**. Um segundo erro entra na mesma janela, e uma repetição é contada ("Este erro aconteceu 3 vezes:") |
| <a id="hosts-list-empty"></a>"Esta lista ainda não tem hosts. Adicione um, ou importe vários de uma vez." | A lista está vazia | **Adicionar host…** ou **Importar hosts…** |
| <a id="already-running"></a>"O CapyPanel já está em execução para EXAMPLE\user, mas não foi possível trazer a janela dele para a frente: …" | A sua outra cópia está aberta em outra sessão do Windows, ou não está respondendo | Feche-a por lá, ou finalize-a no Gerenciador de Tarefas, e abra o CapyPanel de novo |
| <a id="start-folder-other-user"></a>"A pasta “…” foi criada por outro usuário, então o CapyPanel não vai usá-la. Peça a um administrador para excluí-la; ela será criada de novo." | Uma pasta em que o CapyPanel guarda os seus arquivos foi criada por outra pessoa, então não dá para confiar nos arquivos dela | Peça a um administrador para excluir a pasta que a mensagem cita. O CapyPanel a cria de novo |
