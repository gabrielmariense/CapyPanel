# Novidades

As mudanças de cada versão que você vai notar. As
[versões no GitHub](https://github.com/gabrielmariense/CapyPanel/releases) têm os downloads.

## 0.32.1 <a id="whats-new-0321"></a>

- A **Lista ao iniciar**, em Configurações › Hosts › Geral e Impressoras › Geral, oferece **A
  última lista usada** ou qualquer lista da tabela de listas acima dela. Uma lista tirada da tabela
  sai desse menu também, e não é mais aberta ao iniciar. O **Mostrar primeiro** define o que
  essa lista abre, inclusive um dos grupos dela; com **A última lista usada**, cada lista abre na
  sua própria escolha. Veja [Trocar, criar e compartilhar
  listas](hosts/host-lists.pt-BR.md#host-lists-switch-make-and-share-lists).
- Um grupo fechado continua fechado quando o grupo escolhido dentro dele aparece de novo, depois
  de uma edição, do **Classificar grupos de A a Z** ou de uma lista abrir nele.
- O **Atualizar todos** e o **F5** sempre verificam o status e os usuários logados de todos os
  hosts exibidos. O painel do botão direito que escolhia o que verificar saiu.
- Toda leitura de um PC verifica o status antes. Um PC que não responde aparece como **Offline** e
  não é lido, e os dados do PC dizem **Inacessível**. Veja [Ler o status de um
  host](hosts/checking.pt-BR.md#hosts-checking-read-a-hosts-status).
- Depois de uma reinicialização pelo CapyPanel, o PC aparece como **Offline** enquanto está
  desligado. Quando ele responde de novo, o status e quem está logado são lidos, sem Atualizar. O
  **Reiniciar** e o **Desligar** em vários hosts abrem em **Agora**, como num host sozinho. Veja
  [Reiniciar ou desligar um PC](hosts/commands.pt-BR.md#commands-restart-or-shut-down-a-pc).
- O **Não pedir outra conta**, em **Comandos ▾ > Verificar**, faz o CapyPanel parar de pedir outra
  conta para um PC que recusa a sua. O PC continua sendo lido, e a coluna Usuário diz o porquê.
  Veja [Quando um host recusa a sua
  conta](hosts/checking.pt-BR.md#hosts-checking-when-a-host-refuses-your-account).
- A pesquisa do Hosts acompanha a digitação numa lista grande, inclusive pesquisando por endereço.
- Os cartões da Limpeza de perfis rolam quando têm mais linhas do que cabem, no lugar do link **e
  mais 3…**.
- Um perfil `.bak`, que falhou ao carregar, aparece como **Falhou ao carregar** e pode ser
  excluído como os outros: a pasta, depois o registro. O **Último uso** dele é a entrada mais
  recente dessa pessoa no PC. Veja [Excluir
  perfis](profiles/user-profiles.pt-BR.md#profiles-delete-profiles).
- As Impressoras têm um sétimo motivo de aviso, **Erro da impressora**: uma impressora que só diz
  que está pausada enquanto os Detalhes mostram um erro dela. Ele vem marcado, também numa lista
  de marcas que você salvou antes, e a faixa o conta como "1 com erro". Veja [Escolher quais
  problemas avisam](printers/checking.pt-BR.md#printers-checking-choose-which-problems-warn).
- O **O que isso significa?** passa inteiro para a linha de baixo quando não cabe.
- A barra de título e a procura de atualizações pegam a versão do próprio CapyPanel.exe, então uma
  cópia com arquivos de duas versões recebe a oferta da mais nova.
- O CapyPanel lê só as definições de visualizador que vêm com ele. Uma colocada em
  `ProgramData\CapyPanel\tools` não é mais lida.

## 0.32.0 <a id="whats-new-0320"></a>

- O Hosts guarda os dados de cada PC depois que o CapyPanel fecha, num arquivo ao lado da lista,
  então eles estão lá da próxima vez, com a hora em que foram lidos. Uma leitura que falha mantém
  os últimos dados bons, e os detalhes dizem "Mostrando o que foi lido em 17:40." Veja [Ler os
  dados de um PC](hosts/checking.pt-BR.md#hosts-checking-read-a-pcs-facts).
- Os dados podem virar colunas na tabela: **Número de série**, **Modelo**, **Windows**,
  **Memória**, **BIOS**, **Livre em C:**, **Última reinicialização** e **Dados lidos em**,
  desligadas até você marcá-las em **Exibir > Colunas**. Elas ordenam, e a pesquisa procura nelas.
- O **Ler dados dos PCs**, na barra de ferramentas, lê os dados de todos os hosts exibidos, 8 por
  vez; o botão direito lê os de uma seleção ou de um grupo. Veja [Ler os dados de vários
  PCs](hosts/checking.pt-BR.md#hosts-checking-read-the-facts-of-many-pcs).
- Todo Atualizar que você roda também lê a **Última reinicialização** e o **Livre em C:** de cada
  PC online, para eles ficarem em dia. Ele entra em cada PC com a conta que o CapyPanel já usa
  nele.
- Depois que você sai com conexões do SSH abertas, o SSH as nomeia numa faixa da próxima vez que
  você o abrir. Clique num nome para se conectar a ele de novo. Veja [Quando uma conexão
  termina](ssh/ssh.pt-BR.md#ssh-when-a-connection-ends).
- Comandos rodam em vários hosts de uma vez: selecione-os e use o botão direito, ou os botões dos
  detalhes, para reiniciar, desligar, cancelar uma reinicialização pendente, fazer logoff de todos,
  enviar uma mensagem, ou reiniciar o Spooler de Impressão ou um serviço fixado. Uma janela lista
  todos os PCs com quem está conectado e confere que cada um é o PC que você queria antes de
  qualquer coisa rodar. Veja [Executar um comando em vários
  hosts](hosts/commands.pt-BR.md#commands-run-a-command-on-several-hosts).
- Com vários hosts selecionados, os detalhes mostram quantos estão online, quem está conectado e
  todos os hosts numa lista, do último Atualizar deles. Veja [Ver vários hosts de uma
  vez](hosts/checking.pt-BR.md#hosts-checking-see-several-hosts-at-once).
- O **Despertar**, em **Energia**, liga um PC desligado, para um host ou muitos. O CapyPanel
  descobre o endereço MAC de cada PC quando lê os dados dele, e uma lista que você importa pode
  trazê-los numa coluna **Endereço MAC**. O Relatório também pode exportá-los. Veja [Despertar um
  PC](hosts/commands.pt-BR.md#commands-wake-a-pc).
- O **Reiniciar um serviço…**, em **Ferramentas administrativas**, lista os serviços de um PC para
  reiniciar ou iniciar um, e o **Fixar…** transforma um deles em comando rápido. Veja [Reiniciar um
  serviço](hosts/commands.pt-BR.md#commands-restart-a-service).
- O **Exibir > Histórico…** (Ctrl+H) mostra o que foi feito nos PCs da lista, por quem e quando:
  reinicializações, desligamentos, sinais para despertar, logoffs, mensagens, serviços e perfis
  excluídos. Veja [O histórico](hosts/commands.pt-BR.md#commands-the-history).
- A tabela de hosts da Limpeza de perfis tem uma coluna **Última limpeza**, a mesma para todos que
  abrem a lista.
- No Hosts, no Impressoras e no SSH, o nome e o **Status** sempre aparecem, e o **Status** nunca é
  cortado: numa janela estreita, o **Endereço** estreita primeiro. Arraste o título de uma coluna
  para pôr as colunas na sua própria ordem.
- O **Configurações > CapyPanel > Geral > Linhas** pode deixar as linhas das tabelas
  **Compactas**, para caber mais na tela.
- Um grupo que você fecha continua fechado da próxima vez que o CapyPanel abre.
- No Impressoras, o Atualizar preenche a marca, o modelo e o nº de série vazios de uma impressora na
  lista com o que a impressora informa, e os mantém em dia, então uma impressora trocada no mesmo
  endereço mostra a nova. Um valor que você digitou ou importou nunca muda. Veja [Verificar as suas
  impressoras](printers/checking.pt-BR.md#printers-checking-check-your-printers).
- A nova página [Segurança](security.pt-BR.md) é para a equipe de segurança que decide se o
  CapyPanel pode entrar: as portas que ele usa, as funções do Windows que ele chama em outros PCs,
  os arquivos que ele grava, como chegam as atualizações e o que ele nunca faz, cada "nunca" com o
  teste ou o código que o garante.
- Um botão esmaecido agora parece apagado, então é fácil diferenciá-lo dos que você pode clicar.
- O **Reiniciar o Spooler de Impressão** avisa quando o spooler parou e o Windows não o iniciou de
  novo, para você saber que o PC não imprime. Antes, só dizia que a reinicialização falhou.
- O **Ler dados dos PCs com** de Configurações › Hosts › Conexão agora é **Ler outros PCs com**.
- A **Última reinicialização** mostra só a hora para uma reinicialização de hoje, como todas as
  outras horas. Antes, dizia "Hoje 08:43".
- A janela de atualização não abre mais com o anel do teclado em volta da lista quando aparece
  sozinha depois que você digitou.

## 0.31.1 <a id="whats-new-0311"></a>

- Numa instalação nova, o perfil do UltraVNC deixa a senha para a janela do próprio UltraVNC Viewer,
  então ela não vai mais pela linha de comando, que programas de segurança costumam registrar. O
  primeiro Conectar com ele avisa isso uma vez. Os perfis que já estão no seu PC ficam como estão.
  Veja [Configurar os perfis de
  conexão](hosts/connecting.pt-BR.md#connecting-set-up-connection-profiles).
- A janela de um perfil de conexão mostra só as linhas que a ferramenta dele usa. No UltraVNC e no
  RealVNC, a **Senha** é **Pedida pelo** visualizador ou **Salva no CapyPanel**, e salvá-la no
  UltraVNC pergunta antes. A lista de perfis tem a coluna **Senha**.
- Um perfil novo do UltraVNC não pode mais escolher um arquivo de configurações do visualizador. Um
  perfil que já tem um continua com ele, e o CapyPanel apaga qualquer senha salva dentro dele.
- O Reiniciar o Spooler de Impressão agora avisa quando o spooler ainda está parando depois de 30
  segundos e por isso não foi iniciado. Use o comando de novo daqui a um minuto: ele espera o
  spooler parar e depois o inicia. Antes, essa segunda tentativa falhava.
- Quando você a abre com o mouse, a janela que lista as mudanças de uma atualização não abre mais
  com o anel do teclado em volta da lista. O mesmo vale para qualquer janela aberta com o mouse.

## 0.31.0 <a id="whats-new-0310"></a>

- O CapyPanel funciona só com o teclado na janela principal, nas Configurações, no Hosts, no
  Impressoras, no SSH e na Limpeza de perfis. Um anel na cor de destaque do tema mostra onde o
  teclado está, e a tecla de menu ou Shift+F10 abre o menu que o botão direito abre. O **Exibir >
  Classificar por** e o **Exibir > Colunas** classificam uma tabela e escolhem as colunas dela. Veja
  [Atalhos de teclado](getting-started.pt-BR.md#start-keyboard-shortcuts).
- O terminal do SSH pesquisa texto com o **Pesquisar…** (Ctrl+Shift+F), salva tudo num arquivo com o
  **Salvar todo o texto…** e reorganiza as linhas quando a aba muda de largura.
- O terminal também passa o mouse para os programas que pedem, como o htop e o mc, abre um endereço
  web com Ctrl+clique, marca uma aba com um sino quando um servidor toca a campainha nela, e mostra
  o cursor na forma que um programa pede. Configurações › SSH › Geral define o **Tamanho do texto**
  e o **Histórico de rolagem** dele.
- Uma conexão pode ir para uma janela própria, para um segundo monitor, e voltar: **Mover para uma
  nova janela** no menu do botão direito da aba dela ou do terminal. Veja [Mover uma conexão para
  uma janela própria](ssh/ssh.pt-BR.md#ssh-move-a-connection-to-its-own-window).
- O **Conectar numa janela separada** pode abrir o ssh.exe no Windows Terminal ou em outro programa
  de terminal: **Abrir em**, em Configurações › SSH › Geral.
- Na primeira vez que um servidor conecta numa aba, uma faixa avisa que o ssh.exe vai perguntar se
  você confia nele, e que é para digitar yes, não só y.
- O **Importar hosts…** lê as colunas **Porta SSH** e **Login SSH**, e o **Inventário** do SSH
  também o tem. O Relatório do Hosts escreve as duas, marcadas no **Para importar**.
- No Hosts, clique com o botão direito num host para **Abrir no SSH**, ou em vários para **Abrir 3
  hosts no SSH**.
- O primeiro início de uma cópia portátil termina o guia do Início com um cartão sobre o que a cópia
  guarda ao lado dela, com **Abrir a pasta userdata**.
- A janela principal abre mais cedo num PC lento: cerca de 0,7 s num que medimos.
- Nos temas do Windows, um botão Usuários ou Energia que não pode ser usado fica todo cinza. Antes,
  a palavra dele continuava âmbar, então ele parecia clicável.
- O CapyPanel termina assim que você o fecha, mesmo no meio de uma verificação de hosts, impressoras
  ou servidores. Antes, ele podia continuar rodando sem aparecer até todos os hosts responderem, e
  uma atualização iniciada nesse meio-tempo era recusada.
- Quando outro CapyPanel da mesma pasta ainda está aberto, a atualização agora diz isso. Antes, ela
  dizia que uma conexão SSH estava aberta numa janela separada.
- Trocar de tema não corre mais o risco de fechar o CapyPanel depois de um dos temas do Windows.
- No Impressoras, os detalhes dizem por que uma impressora recusou ou não pôde ser lida, embaixo da
  linha de status. Configurações › Impressoras › Avisos e suprimentos diz o que Offline, Parada e
  Suprimento baixo querem dizer, e o Adicionar impressora diz quando começar um endereço com
  https://.
- O botão **Atualizar** do Relatório, quando está cinza, diz o motivo numa linha embaixo dele.

## 0.30.1 <a id="whats-new-0301"></a>

- No SSH e na Limpeza de perfis, a linha curta ao lado da aba da lista agora é um traço fino na
  cor das bordas do tema, como os da barra de ferramentas, então não parece mais um cursor de
  texto.
- Numa aba do SSH, uma linha longa demais para a aba, que continua na fileira seguinte, agora é
  copiada como uma linha só e colada inteira. Antes, a cópia tinha uma quebra de linha onde ela
  continuava.

## 0.30.0 <a id="whats-new-0300"></a>

- A F1, o **Ajuda > Ajuda desta tela** ou o novo **?** embaixo na barra lateral abre estas páginas
  na parte da tela em que você está. As Configurações têm um **?** embaixo da lista de páginas, e a
  maioria das janelas tem um no começo da fileira de botões. A F1 fica reservada à ajuda, então não
  pode ir para outro comando. Veja [Pedir ajuda, ou relatar um
  problema](getting-started.pt-BR.md#start-get-help-or-report-a-problem).
- Avisos e erros têm **O que isso significa?** embaixo do texto. Ele abre a linha da mensagem nestas
  páginas, com o que ela quer dizer e o que fazer. A faixa vermelha de um comando que falhou, no
  Hosts e na janela Comandos, também leva ao motivo, e a do SSH também, quando uma conexão termina
  com erro.
- O CapyPanel abre mais rápido com uma lista grande de hosts: com 480 hosts, abriu em cerca de 30%
  menos tempo nos nossos testes. Uma ferramenta que você ainda não abriu preenche a lista quando
  você a abre.
- Na Limpeza de perfis, selecione vários perfis com Ctrl ou Shift e um clique, Shift e as setas, ou
  Ctrl+A, e o **Espaço** marca todos. Um clique na caixa de marcar também faz da linha dela a
  atual, então as setas seguem dali.
- No painel da direita da Limpeza de perfis, a última linha de um cartão, como **e mais 7…**, agora
  é um link: o menu dele lista o resto, e escolher um vai até ele.
- Na Limpeza de perfis e no SSH, as setas de rolagem da barra de abas e o **▾** são botões da altura
  das abas, e nenhuma aba aparece cortada embaixo deles. Com só a lista aberta, a linha curta depois
  da aba dela sumiu.
- A janela de um perfil de conexão mantém um tamanho e as mesmas linhas seja qual for a ferramenta.
  Uma linha que a ferramenta não usa fica cinza, e a dica dela diz o motivo. **Configurações do
  visualizador** agora é **Ajustes**.
- O **Adicionar uma conta** mantém o campo de PC, grupo ou tag no lugar, cinza enquanto **Todos os
  PCs** está escolhido, então escolher onde a conta vale não move nada.
- O perfil inicial do UltraVNC agora vem com o **SecureVNC plugin** marcado. Os perfis iniciais são
  gravados no primeiro início de um PC e pelo **Restaurar originais…**; os perfis que já estão num
  PC ficam como estão.
- Verificar se um PC está ligado não conecta mais na porta do VNC, e o CapyPanel pergunta a cada
  servidor UltraVNC os tipos de login dele uma vez enquanto está aberto. Servidores UltraVNC até a
  1.6.1 recusam um PC depois de seis conexões que não fazem login, então um host que você verificava
  muito e abria pouco podia passar a recusar o seu. Se um ainda recusar, espere um minuto e abra-o
  uma vez pelo UltraVNC Viewer, ou reinicie o serviço do UltraVNC nele.
- As janelas crescem até caber o texto quebrado em linhas quando abrem e quando as linhas delas
  mudam. **Abrir uma pasta** com um caminho longo, **Reiniciar** e **Desligar** abriam cortadas
  antes.
- As Configurações abrem em 960 × 740 na primeira vez, então a lista de páginas cabe inteira também
  nos temas do próprio Windows.
- Mensagens mais claras: um salvamento que falha diz para fechar o arquivo no Excel ou em outro
  programa e salvar de novo, e uma lista que sumiu diz que saiu das suas listas. Quando o
  Gerenciador de Credenciais do Windows recusa uma mudança nas configurações do Impressoras, a caixa
  diz que nada foi alterado.
- Quando salvar de quanto em quanto tempo procurar nova versão falhava, escolher a mesma opção de
  novo não fazia nada. Agora tenta de novo.

## 0.29.0 <a id="whats-new-0290"></a>

- O **SSH** é uma quarta ferramenta (Ctrl+4), para os servidores, switches e outros aparelhos que
  você acessa por SSH. Ele mostra a lista de hosts aberta no Hosts, verifica quais hosts respondem
  na porta SSH e abre um terminal em qualquer um deles numa aba ao lado da lista, pelo próprio
  ssh.exe do Windows. Veja [A ferramenta SSH](ssh/ssh.pt-BR.md).
- O **Entrar como** define a conta com que o ssh.exe entra, para um host ou um grupo inteiro, pelo
  painel de detalhes ou pelo botão direito.
- O **Conectar numa janela separada** abre o ssh.exe fora do CapyPanel. Depois de um erro, a
  janela fica aberta até você pressionar uma tecla, para você ler o motivo.
- O **Inventário > Importar impressoras…** adiciona muitas impressoras de uma vez: de uma lista de
  nomes e endereços, de um Relatório de Impressoras ou da própria lista de impressoras do Windows
  (`Get-Printer`). Uma lista de impressoras vazia também oferece o botão.
- Os quatro blocos da página inicial ficam em duas fileiras iguais.
- A Limpeza de perfis também fecha uma aba com Ctrl+Shift+W, como o SSH.
- Na janela Comandos, o **Adicionar à lista de hosts…** está sempre ali. Quando não há nada para
  adicionar, ele fica cinza e a dica diz o motivo, como onde o PC já está na lista.
- Nos menus do Hosts e do Impressoras, os itens de Atualizar usam o U como letra sublinhada, então
  o R continua sendo do Remover.
- As caixas que a Conexão manual abre, como a da senha, aparecem por cima dela, então ela não fica
  mais atrás da janela principal.
- Uma atualização que encontra um arquivo do CapyPanel em uso, por um CapyPanel em outra sessão do
  Windows ou por uma verificação de antivírus, por exemplo, agora para sem mudar nada, e o
  CapyPanel abre como estava. Antes, uma atualização assim podia deixar o CapyPanel sem abrir.

## 0.28.1 <a id="whats-new-0281"></a>

- A ferramenta Perfis de usuário agora se chama **Limpeza de perfis**, um nome que diz para que ela
  serve. A tecla dela, Ctrl+3, continua a mesma.
- No Hosts, o botão direito num ou em vários hosts oferece **Abrir na Limpeza de perfis**: cada um
  abre lá numa aba própria, escaneado.
- Digite na caixa de pesquisa do Hosts um PC que não está na lista, e o **Conectar a DESK-07…** abre
  a conexão manual com ele preenchido. O botão **Escanear** da Limpeza de perfis agora aparece do
  mesmo jeito, mesmo quando outros hosts correspondem a parte do nome.
- O **Conectar com**, no painel de detalhes, termina com **Perfis de conexão…**, que abre as
  configurações deles.
- As dicas e o guia do Impressoras mostram a tecla que o comando tem agora, então uma tecla que
  você trocou também aparece ali.
- Na Limpeza de perfis, a lista de hosts e os painéis da direita começam na altura do painel de
  grupos.
- O campo onde você aperta uma nova tecla mantém as palavras centralizadas e no lugar quando uma
  tecla é recusada, e numa janela de Configurações estreita a linha que você está mudando continua
  à vista.

## 0.28.0 <a id="whats-new-0280"></a>

- **Configurações > CapyPanel > Atalhos de teclado** é nova: dê a um comando a tecla que você
  quiser, ou tire a tecla dele. Hosts e Impressoras guardam teclas próprias, mesmo para um comando
  que os dois têm, e os menus mostram as suas teclas na hora.
- A janela de atualização é nova. Ela mostra a sua versão e a nova lado a lado, cada mudança na
  sua linha, e o andamento do download embaixo; depois do reinício ela diz **Atualização
  instalada**.
- Procurar uma nova versão funciona nos PCs em que falhava com "CERTIFICATE_VERIFY_FAILED": agora
  o próprio Windows confere o certificado do GitHub, como o Edge faz. Na 0.27.1 com esse erro,
  abra https://api.github.com no Edge uma vez e depois atualize do jeito de sempre.
- Na janela Comandos, o **Perfil**, uma engrenagem para os perfis de conexão e o **Conectar**
  ficam na linha de cima, ao lado do **Host**, e o **Adicionar à lista de hosts…** foi para baixo,
  à esquerda.
- A tabela de Perfis de usuário não tem mais a coluna **Tipo**. O tipo de um perfil continua nos
  detalhes dele.

## 0.27.1 <a id="whats-new-0271"></a>

- Uma atualização não para mais num arquivo que uma atualização anterior deixou para trás. Cópias
  que não conseguiam sair da 0.26.4, com "Acesso negado", atualizam direto para a 0.27.1, sem nada
  para limpar à mão.

## 0.27.0 <a id="whats-new-0270"></a>

- **Configurações > Impressoras > Avisos e suprimentos** tem uma tabela **Avisos** nova: marque
  quais problemas contam nos avisos do CapyPanel e quais mandam uma notificação do Windows, motivo
  por motivo. Ela substitui a escolha **Notificação do Windows**, que é levada para a tabela.
- O que avisa por padrão mudou. Uma impressora sem papel ou parada sem dizer o motivo não avisa mais
  (marque **Sem papel** ou **Parada** para trazê-las de volta), uma porta aberta ou uma bandeja
  retirada nunca avisa, e um suprimento no nível baixo agora também manda notificação.

## 0.26.4 <a id="whats-new-0264"></a>

- O **Instalar e reiniciar** agora confere a versão nova antes de o CapyPanel fechar, e depois diz
  que o CapyPanel vai abrir de novo sozinho em alguns segundos. Enquanto os arquivos são trocados,
  a tela de abertura diz "Atualizando para a 0.26.4…".
- Uma atualização guarda os arquivos de trabalho na pasta de dados de apps do Windows, nunca ao
  lado da pasta do CapyPanel, e os apaga quando termina. As pastas `CapyPanel.update` e
  `CapyPanel.previous` que atualizações anteriores deixaram ali somem no próximo início.

## 0.26.3 <a id="whats-new-0263"></a>

- Nada muda no app: uma versão para testar as janelas de nova versão da 0.26.2.

## 0.26.2 <a id="whats-new-0262"></a>

- Quando o CapyPanel encontra sozinho uma versão mais nova, a janela de nova versão abre sozinha
  com as notas, no idioma do CapyPanel. Ele procura mais ou menos um segundo depois de abrir.
- Depois do **Instalar e reiniciar**, o CapyPanel abre com uma janela dizendo que a atualização
  foi instalada, ou por que não foi.

## 0.26.1 <a id="whats-new-0261"></a>

- O título da janela mostra só a versão, como em "Padrão — CapyPanel 0.26.1". O número de build e
  o commit ficam em **Ajuda > Sobre o CapyPanel**.

## 0.26.0 <a id="whats-new-0260"></a>

A primeira versão que você pode baixar.

- **Um zip para baixar.** Descompacte e rode o **CapyPanel.exe**: sem instalador, sem direitos de
  administrador. Cada versão traz o SHA-256 do zip ao lado (veja
  [Baixar e atualizar](download.pt-BR.md)).
- **Novas versões de dentro do app.** Quando sai uma versão mais nova, um botão **Nova versão**
  aparece na barra de menus. O **Instalar e reiniciar** baixa, confere e troca os arquivos; as suas
  configurações, listas e logins continuam como estão. O CapyPanel procura a cada início, uma vez
  por dia, uma vez por semana ou nunca, como diz **Configurações > CapyPanel > Geral > Novas
  versões**.
- **Guias.** Na primeira vez que cada tela abre, alguns cartões mostram o que há nela, num PC ou
  numa impressora de exemplo, com o resto da janela escurecido. O **Ajuda > Guia desta tela**
  mostra um guia de novo, e o **Ajuda > Mostrar todos os guias de novo** traz todos de volta.
- **Um aviso antes do primeiro uso do Perfis de usuário**, dizendo o que ele exclui. O
  **Continuar** só funciona depois que você marca que entendeu.
- **O que é de todos neste PC.** Nas Configurações, as seções que são as mesmas para todos que
  usam o CapyPanel no PC dizem **Todos neste PC**, e dizem quem pode alterá-las (veja
  [Configurações para todos neste PC](settings-and-files.pt-BR.md#encontrar-uma-configuracao)).
- **Uma cópia por pessoa.** Abrir o CapyPanel de novo traz a janela aberta para a frente,
  inclusive da bandeja.
- **Ao abrir.** Uma tela de abertura aparece enquanto o CapyPanel carrega, e depois a janela vem
  para a frente, pronta para digitar. O primeiro início usa o idioma em que o Windows aparece.
- **Ao fechar.** Com o **Ao fechar** em **Perguntar sempre**, o ✕ pergunta toda vez.
- **Cores.** Os avisos ficam legíveis em todos os temas, inclusive os claros, assim como os pontos
  e as barras de suprimentos do Impressoras. Graphite e Paper têm os mesmos cantos dos outros temas.
- **Os comandos rápidos** seguem uma ordem só, a da janela Comandos, no painel de detalhes e no
  menu do botão direito.
- **O Atualizar todos** continua quando um PC recusa uma conta que outros PCs aceitaram. Os PCs
  que recusaram da última vez são tentados por último.

Corrigido:

- Marcar um comando rápido podia fechar o CapyPanel.
- No Perfis de usuário, o **Último uso** às vezes ficava em branco.
- Nos temas do Windows, as caixas de marcar das listas não mostravam a caixa.
- No Perfis de usuário, o estado que se chamava **Verificar** agora se chama **Revisar**.
