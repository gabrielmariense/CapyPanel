# Comandos em um host

Os comandos de um host são as tarefas de todo dia que você faria por um console: abrir o disco C:
de um PC, ver o que está instalado, mandar uma mensagem para quem o está usando ou fazer logoff
dessa pessoa, reiniciá-lo, desligá-lo ou despertá-lo, reiniciar um serviço dele ou destravar a
impressão dele. Muitos também rodam em vários hosts de uma vez (veja [Executar um comando em vários
hosts](#commands-run-a-command-on-several-hosts)). Nada é instalado no outro PC: todo comando usa as
próprias funções remotas do Windows.

![O painel de detalhes: a fileira fixa de botões, os comandos rápidos embaixo dela, e depois Conexão, Logados e Dados do PC](../images/commands-details-dark-pt-BR.png)

## Executar um comando num host <a id="commands-run-a-command-on-a-host"></a>

1. Selecione o host.
2. Clique num botão do painel de detalhes, use o botão direito no host, ou abra o **Comandos ▾** da
   barra de ferramentas.
3. Os comandos que atrapalham quem está usando o PC ficam em âmbar, e sempre perguntam antes.

A primeira fileira do painel de detalhes é sempre **Atualizar**, **Comandos** (a
[janela Comandos](#a-janela-comandos)), **Usuários ▾** (fazer logoff ou desconectar alguém) e
**Energia ▾** (reiniciar ou desligar). Os seus [comandos rápidos](#escolher-os-seus-comandos-rapidos)
vêm depois, quatro por fileira.

??? note "Todos os lugares onde um comando começa"

    - **Botão direito num host:** **Conectar** em negrito, **Atualizar host**, os seus quatro
      primeiros comandos rápidos, **Todos os comandos…**, **Abrir na Limpeza de perfis** e **Abrir
      no SSH**, e depois **Copiar ▸**, **Editar…**, **Mover para ▸**, **Tags ▸** e **Remover**. Com
      vários hosts selecionados, o menu traz o que funciona em todos eles: **Conectar**, **Atualizar
      3 hosts**, **Ler dados do PC de 3 hosts**, os comandos para vários hosts nos grupos deles
      (**Verificar**, **Pastas**, **Ferramentas administrativas**, **Usuários**, **Impressoras** e
      **Energia**), **Abrir 3 hosts na Limpeza de perfis**, **Abrir 3 hosts no SSH**, **Comandos
      como ▸**, **Copiar ▸**, **Mover para ▸**, **Tags ▸** e **Remover**. O **Abrir na Limpeza de
      perfis** escaneia os hosts na [Limpeza de
      perfis](../profiles/user-profiles.pt-BR.md#escanear-os-perfis-de-um-pc), e o **Abrir no SSH**
      abre cada um numa aba de conexão da [ferramenta SSH](../ssh/ssh.pt-BR.md#conectar), com a
      porta e o Entrar como dele, até dez de uma vez.
    - **A barra de ferramentas:** o **Comandos** abre a janela Comandos para o host selecionado. A
      seta dele lista todos os comandos por grupo (**Verificar**, **Pastas**, **Ferramentas
      administrativas**, **Usuários**, **Impressoras** e **Energia**) e termina com **Todos os
      comandos…**.
    - **Uma pessoa em Logados:** botão direito nela nos detalhes para **Enviar uma mensagem para
      {user}…**, **Desconectar {user}…** e **Fazer logoff de {user}…**, e depois **Copiar ▸**.
    - Uma dica dá o nome completo de cada botão.

??? note "Qual conta um comando usa"

    A que o **Comandos como** do painel de detalhes diz para o host: o seu próprio login do Windows,
    a não ser que uma conta tenha sido definida para ele (veja
    [Usar outra conta em alguns PCs](connecting.pt-BR.md#usar-outra-conta-em-alguns-pcs)). Os
    comandos usam o compartilhamento de arquivos, o serviço de sessões, o desligamento remoto, o
    spooler de impressão, o gerenciador de serviços e o WMI para os dados do PC, os programas e as
    unidades mapeadas (veja [Como o CapyPanel lê outros PCs](checking.pt-BR.md#ler-os-dados-de-um-pc)).

    Um comando feito para a pessoa no PC, como Enviar uma mensagem ou a pasta do usuário, diz "…
    (ninguém conectado)" e fica esmaecido quando a última atualização do host, de menos de 10
    minutos atrás, não encontrou ninguém. Antes de qualquer atualização, ou depois que ela fica mais
    velha, ele continua utilizável.

## Escolher os seus comandos rápidos <a id="commands-choose-your-quick-commands"></a>

![A janela Personalizar o painel de detalhes na aba Comandos rápidos: todos os comandos por grupo, na ordem da janela Comandos, quatro marcados](../images/customize-dark-pt-BR.png)

1. Abra **Exibir > Personalizar o painel de detalhes…**, ou clique com o botão direito no painel de
   detalhes.
2. Na aba **Comandos rápidos**, marque os comandos que você quer como botões. Cada mudança aparece
   no painel na hora.

Os botões seguem a ordem da janela Comandos, no painel e no menu do botão direito, então um
comando fica sempre no mesmo lugar.

Cada administrador escolhe os seus: a escolha fica nas suas configurações neste PC, nunca na lista.
O CapyPanel começa com **Compartilhamento C$**, **Pasta do usuário**, **Gerenciamento do
Computador** e **Enviar uma mensagem…**, e o **Restaurar padrão…** volta a eles. Os quatro primeiros
também ficam no menu do botão direito do host.

??? note "Mais sobre os comandos rápidos"

    - **Configurações > Hosts > Geral > Painel de detalhes > Comandos rápidos > Escolher…** abre a
      mesma aba.
    - A aba lista todos os comandos por grupo, na ordem da janela Comandos, cada um com o atalho
      em cinza e a palavra que o botão mostra; marcar um não o tira do lugar. Uma linha abaixo da
      tabela os conta, como em "6 de 15 marcados · 2 fileiras no painel", e outra diz "Os quatro
      primeiros marcados também ficam no menu do botão direito de um host."
    - Qualquer um destes pode ser um comando rápido: Status, Usuários logados, Dados do PC,
      Programas instalados, Compartilhamento C$, Pasta do usuário, Pasta Inicializar, Abrir um
      caminho…, Gerenciamento do Computador, Visualizador de Eventos, Serviços, cada serviço que
      você [fixou](#commands-restart-a-service), Enviar uma mensagem…, Unidades mapeadas,
      Impressoras deste PC e Reiniciar o Spooler de Impressão…. "Comandos rápidos nunca reiniciam
      ou desligam o PC, nem fazem logoff ou desconectam alguém: isso interrompe quem está no PC."

## Abrir as pastas e as ferramentas administrativas de um PC <a id="commands-open-a-pcs-folders-and-admin-tools"></a>

Estes abrem algo no *seu* PC, apontado para o outro:

| Comando | O que abre |
|---|---|
| **Compartilhamento C$** (Ctrl+E) | O disco C: do PC no Explorador de Arquivos |
| **Pasta de {usuário}** (Ctrl+Shift+U) | A pasta de perfil do usuário conectado |
| **Pasta Inicializar** | Os programas que iniciam para todo usuário que entra |
| **Abrir um caminho…** (Ctrl+Shift+O) | Qualquer pasta do PC, como `D:\Logs` |
| **Gerenciamento do Computador** (Ctrl+Shift+M) | O Gerenciamento do Computador do Windows, apontado para o PC |
| **Visualizador de Eventos** | Os logs de eventos do PC |
| **Serviços** | Os serviços do Windows no PC |

O **Reiniciar um serviço…**, depois de **Serviços**, reinicia um serviço dentro do CapyPanel (veja
[Reiniciar um serviço](#commands-restart-a-service)).

??? note "Mais sobre pastas e caminhos"

    - Uma pasta espera o PC responder antes de o Explorador de Arquivos abrir, porque o próprio
      Explorador pode travar por meio minuto num PC desligado. Os três consoles do Windows abrem na
      hora e mostram o erro deles quando o PC não pode ser alcançado.
    - O **Abrir um caminho…** aceita o caminho do jeito que você já o tem: como o Explorador de
      Arquivos copia, com aspas e tudo (`"D:\Logs\App"`), em outro disco (`D:\Logs` ou `D$\Logs`),
      só no C: (`Users\Public`), ou um caminho `\\PC\compartilhamento\…` inteiro. Uma linha embaixo
      da caixa mostra o que vai abrir, como em "Abre \\DESK-02\D$\Logs\App". A caixa guarda as
      últimas 10 pastas que você abriu.
    - Um caminho que não é uma pasta é recusado, para que um arquivo nunca seja aberto, e assim
      executado, no seu próprio PC.
    - Abrir uma pasta diz "Aberto: \\DESK-02\C$" na barra de status.

## Reiniciar um serviço <a id="commands-restart-a-service"></a>

1. **Ferramentas administrativas > Reiniciar um serviço…** abre "Reiniciar um serviço em DESK-02":
   os serviços do PC com **Nome**, **Estado**, **Tipo de inicialização** e **Nome do serviço**. O
   **Pesquisar serviços** acha um por qualquer um dos dois nomes.
2. Escolha um serviço e clique em **Reiniciar…** para um em execução, ou em **Iniciar…** para um
   parado.
3. A pergunta nomeia o que mais ele afeta; clique em **Reiniciar** ou **Iniciar**.

Os serviços que dependem dele, e estão em execução, param antes e iniciam de novo depois dele, e a
pergunta os nomeia. A lista é lida de novo quando termina. "Reiniciar e Iniciar perguntam antes.
Não há Parar aqui: parar o serviço errado pode quebrar um PC."

Para reiniciar sempre o mesmo serviço, escolha-o e clique em **Fixar…**, e digite a palavra que o
botão dele mostra, com até nove letras. O serviço fixado vira o comando rápido **Reiniciar Windows
Update…**: um botão nos detalhes, em **Ferramentas administrativas** depois de **Reiniciar um
serviço…**, e no menu do botão direito quando está entre os seus quatro primeiros. Ele faz a mesma
pergunta antes de rodar. O **Desafixar** o tira de todos os lugares.

??? note "Mais sobre serviços"

    - Um serviço desativado nunca é parado: o **Reiniciar…** e o **Iniciar…** ficam esmaecidos
      para ele, porque "o Windows não os iniciaria de novo." e "o CapyPanel não muda o tipo de
      inicialização."
    - Um serviço que ainda está parando depois de 30 segundos não é iniciado de novo, e o resultado
      avisa: tente outra vez daqui a um minuto. Um serviço que não inicia de novo aparece como
      parado, com os que ficam parados com ele, e o motivo.
    - Num host cujo **Conectar com** é um visualizador VNC, o servidor VNC do PC vem primeiro, num
      título próprio, e depois **Todos os serviços**. Reiniciar qualquer serviço com VNC no nome
      avisa que "Quem estiver conectado a DESK-02 por ele perde a conexão e precisa conectar de
      novo."
    - A linha de contagem diz quando a lista foi lida, como em "112 serviços em DESK-02 · lido às
      14:32". O **Ler de novo** a lê outra vez.
    - Fixar o Spooler de Impressão marca o **Reiniciar o Spooler de Impressão…** que já vem no app.
      Um serviço fixado que você desmarca nos comandos rápidos continua fixado e listado lá.
    - Com vários hosts selecionados, as **Ferramentas administrativas** têm **Reiniciar Windows
      Update em 12 hosts…** para cada serviço fixado (veja [Executar um comando em vários
      hosts](#commands-run-a-command-on-several-hosts)).

## Mandar mensagem, fazer logoff ou desconectar alguém <a id="commands-message-log-off-or-disconnect-someone"></a>

- O **Enviar uma mensagem…** aparece na tela de todos que estão conectados no PC até clicarem em
  OK, com o título "Mensagem de {seu usuário do Windows}". O Windows mostra cerca de 255 caracteres
  dela.
- **Fazer logoff** e **Desconectar** agem sobre uma pessoa: botão direito nela em **Logados**, ou
  abra o **Usuários ▾**, que lista cada pessoa conectada com **Fazer logoff…** e **Desconectar…**
  embaixo de cada uma.

Os dois perguntam antes, nomeando a pessoa e onde ela está conectada. O Fazer logoff avisa que "O
que não foi salvo se perde."; o Desconectar mantém os programas dela abertos para a próxima vez.

Para mandar mensagem ou fazer logoff de todos em vários PCs de uma vez, selecione-os e use o
**Usuários ▾** (veja [Executar um comando em vários
hosts](#commands-run-a-command-on-several-hosts)).

??? note "Mais sobre mensagens e usuários"

    - Os destinatários da mensagem aparecem como etiquetas ao lado do **Para:**, cuja dica diz onde
      cada um está conectado; sessões desconectadas, e a sua, ficam de fora.
    - O **Usuários ▾** fica esmaecido quando ninguém está conectado, ou quando ninguém foi
      verificado ainda.
    - O **Cancelar** é o botão pronto para apertar nas duas perguntas.

## Reiniciar ou desligar um PC <a id="commands-restart-or-shut-down-a-pc"></a>

![A pergunta Reiniciar: quem está conectado, o Quando em Agora e a caixa de mensagem esmaecida](../images/commands-restart-dark-pt-BR.png)

1. **Energia ▾ > Reiniciar…** ou **Desligar…**.
2. Escolha o **Quando**: **Agora**, ou **Em 1 minuto**, **Em 5 minutos** ou **Em 15 minutos**, que
   mandam às pessoas conectadas uma mensagem com contagem regressiva.
3. Clique no botão âmbar: **Reiniciar agora**, ou **Reiniciar** com um tempo de espera.

Uma reinicialização com espera aparece na coluna **Status**, como "Reinicia às 14:37", e como uma
faixa âmbar nos detalhes com **Cancelar reinicialização**. Quando o PC responde de novo, uma
notificação do Windows diz "{host} está online de novo".

![Um host com uma reinicialização aguardando: a coluna Status e a faixa âmbar nos Detalhes, com Cancelar reinicialização](../images/commands-restart-waiting-dark-pt-BR.png)

??? note "Mais sobre reinicializações"

    - A janela nomeia quem está conectado e o que essa pessoa tem a perder. Com **Agora**, a caixa
      de mensagem fica esmaecida ("Sem mensagem: ele reinicia na hora.") e uma linha avisa que o PC
      reinicia na hora, sem aviso na tela.
    - A mensagem com espera já vem preenchida como "Este PC reinicia em 5 minutos. Salve o seu
      trabalho." e é sua para mudar.
    - O teclado começa no **Quando**: as setas escolhem, o **Tab** vai para a mensagem e depois para
      o botão âmbar, onde o **Enter** o executa. O Enter em qualquer outro lugar é o **Cancelar**, o
      botão padrão.
    - A faixa âmbar diz "Reinicia às 14:37" e "Você pediu às 14:32. bruno recebeu a sua mensagem."
      O **Energia > Cancelar a reinicialização pendente** faz o mesmo que o **Cancelar
      reinicialização**.
    - Depois da reinicialização, o CapyPanel procura o PC a cada 15 segundos. Quando ele para de
      responder, o Status diz **Offline** e o **Logados** deixa de listar as pessoas de antes;
      quando responde de novo, o status e quem está logado são lidos, sem Atualizar. A notificação
      acrescenta "Ele reiniciou às 14:37 e respondeu de novo às 14:39. Clique para mostrá-lo."; o
      clique seleciona o host. O CapyPanel para de procurar 20 minutos depois do horário da
      reinicialização.

## Despertar um PC <a id="commands-wake-a-pc"></a>

O **Energia ▾ > Despertar** envia o sinal que liga um PC desligado (Wake on LAN). Ele não pergunta
antes, porque despertar um PC não interrompe ninguém. A coluna **Status** diz "Sinal enviado 14:32"
até o PC responder, e então uma notificação do Windows diz "DESK-02 está online de novo". "Enviado
não quer dizer que ligou: o CapyPanel avisa quando o PC responder."

O Despertar precisa do endereço da placa de rede do PC, o MAC. O CapyPanel o descobre quando lê os
dados do PC com ele ligado, e o mostra nos detalhes como **Endereço MAC**. Um PC cujo MAC não é
conhecido não pode ser despertado: "leia os dados do PC uma vez com ele ligado".

??? note "Mais sobre o Despertar"

    - O sinal é um "pacote mágico" na porta UDP 9, enviado ao endereço de broadcast da sua rede e
      ao da sub-rede do PC. Nada é instalado ou executado no PC.
    - O CapyPanel procura o PC a cada 15 segundos. Depois de 5 minutos sem resposta, a célula se
      apaga e a barra de status diz que o PC não respondeu, e por que isso pode ter acontecido.
    - O MAC também vem de uma verificação de status que encontra o PC na sua própria sub-rede (o
      CapyPanel pergunta ao seu PC, que em geral já o conhece), ou de uma coluna **Endereço MAC**
      quando você
      [adiciona hosts de uma planilha](host-lists.pt-BR.md#host-lists-add-hosts-from-a-spreadsheet).
      Vale o MAC lido mais recente; o importado, só quando nenhum foi lido.
    - O Windows desperta da suspensão e da hibernação. De um desligamento completo, que é o que o
      **Desligar** faz, ele só desperta se o firmware do PC mantiver a placa de rede ligada: o Wake
      on LAN ligado na BIOS dele e, em alguns PCs, uma opção de sono profundo desligada.
    - Um PC em outra sub-rede só desperta se os roteadores no caminho repassarem o sinal. O
      **Desligar** em vários hosts diz quais podem ser despertados depois.
    - Com vários hosts selecionados, é **Energia > Despertar 12 hosts**. O Despertar não fica no
      menu do botão direito de um host e não pode ter tecla.

## Consertar a impressão de um PC <a id="commands-fix-a-pcs-printing"></a>

![As impressoras instaladas num host: impressora, driver, porta, status e trabalhos, com Limpar fila e Reiniciar o Spooler de Impressão](../images/commands-printers-dark-pt-BR.png)

1. O **Impressoras deste PC** lista as impressoras do PC: **Impressora**, **Driver**, **Porta**,
   **Status** e **Trabalhos**.
2. Escolha uma impressora travada e clique em **Limpar fila…** para excluir os documentos
   aguardando nela.
3. Ou clique em **Reiniciar o Spooler de Impressão…**, que para todas as impressoras daquele PC por
   alguns segundos; os documentos aguardando ficam, e saem quando ele volta. Um spooler que ainda
   está parando depois de 30 segundos não é iniciado, e o CapyPanel avisa; use o comando de novo
   daqui a um minuto, e ele espera o spooler parar antes de iniciá-lo. Se o spooler parar e não
   iniciar de novo, o CapyPanel avisa, com o motivo do Windows: até ele voltar, aquele PC não
   imprime.

Os dois perguntam antes. Estas são as impressoras do próprio PC, não as que um usuário adicionou de
um servidor de impressão, nem as impressoras de rede da
[ferramenta Impressoras](../printers/printers.pt-BR.md).

## Ver o que está instalado e mapeado <a id="commands-see-whats-installed-and-mapped"></a>

- O **Programas instalados** lista os programas instalados para todos os usuários do PC: **Nome**,
  **Fabricante**, **Versão** e **Instalado em**, com **Pesquisar programas**, **Copiar lista**,
  **Exportar CSV…** e **Ler de novo**.
- As **Unidades mapeadas** listam as unidades de rede salvas para cada pessoa conectada:
  **Pessoa**, **Unidade** e **Caminho**. "Estas são as unidades que voltam a cada entrada."

![As unidades mapeadas de um host: cada pessoa conectada, as letras de unidade dela e para onde cada uma aponta](../images/commands-drives-dark-pt-BR.png)

??? note "Mais sobre programas e unidades"

    - As partes do próprio Windows e as atualizações dele ficam fora dos programas, e o CapyPanel
      nunca pergunta ao Windows pelo `Win32_Product`, que repara cada programa que lista enquanto
      passa por eles.
    - O CSV dos programas abre na planilha que o seu PC usa para arquivos CSV, com a mesma proteção
      contra fórmulas que o relatório de hosts tem.
    - As unidades mapeadas são lidas da parte de cada pessoa no registro do PC, pelo WMI; nada é
      executado no PC. Uma pessoa sem nenhuma aparece como "Nenhuma unidade salva". O **Copiar
      lista** põe as linhas na área de transferência.

## Executar um comando em vários hosts <a id="commands-run-a-command-on-several-hosts"></a>

1. Selecione os hosts na tabela (Ctrl+clique ou Shift+clique). O painel de detalhes mostra quem e o
   que eles são (veja [Ver vários hosts de uma
   vez](checking.pt-BR.md#hosts-checking-see-several-hosts-at-once)).
2. Clique com o botão direito neles, ou use os botões dos detalhes, e escolha um comando no grupo
   dele: **Verificar**, **Pastas**, **Ferramentas administrativas**, **Usuários**, **Impressoras**
   ou **Energia**. Cada linha diz quantos, como em **Reiniciar 12 hosts…**.
3. Reiniciar, desligar, cancelar a reinicialização pendente, fazer logoff de todos, enviar uma
   mensagem e reiniciar o Spooler de Impressão ou um serviço fixado abrem uma janela que lista
   todos os PCs antes de qualquer coisa rodar. Marque aqueles em que ele deve rodar e clique no
   botão âmbar, como em **Reiniciar 12 hosts agora**.

As pastas e os consoles do Windows abrem em cada host: "Só os 10 primeiros abrem de uma vez."; o
**Abrir um caminho em 12 hosts…** pede o caminho uma vez só. O **Despertar 12 hosts** envia na
hora, sem janela.

A janela lista cada PC em **Host**, **Logados** e **Mesmo PC**: primeiro as pessoas na frente da
tela, depois os PCs com alguém conectado, depois os que o CapyPanel não conseguiu confirmar, e o
seu próprio PC por último. De início, todo PC que pode ser marcado está marcado.

![A janela reiniciando cinco hosts: Desk 1 com pessoas conectadas, um host de fora porque responde como outro PC, um que o CapyPanel não conseguiu confirmar, um inacessível, e este PC por último, com Em 5 minutos e uma mensagem](../images/several-hosts-dark-pt-BR.png)

??? note "Mesmo PC: é o PC que você queria?"

    Um endereço pode acabar em outro PC, então, antes de qualquer coisa rodar, o CapyPanel pergunta
    a cada PC o nome dele, sem entrar nele, e compara com o nome do host.

    - **Confirmado**: o nome bate.
    - "O endereço de DESK-02 responde como DESK-09": outro PC tem esse endereço agora. Ele fica de
      fora e o CapyPanel nunca entra nele. Se for o mesmo PC com um segundo nome, selecione-o e
      clique em **É o mesmo PC**: o CapyPanel guarda o nome e lê esse PC de novo.
    - "Não foi possível confirmar que é DESK-02: a rede não deixou o CapyPanel ler o nome dele.":
      ele continua marcado se o CapyPanel consegue ler quem está conectado nele, e a linha de cima
      o conta.
    - Um host dado pelo endereço IP é comparado com o nome que deu da última vez; na primeira
      vez, o nome que ele der é tomado como o dele.

??? note "Mais sobre a janela"

    - O **Reiniciar** e o **Desligar** começam em **Agora**, como num host sozinho. O **Fazer
      logoff** não tem espera nem mensagem: "o que não foi salvo se perde."
    - A partir de 10 marcados, você digita o número para confirmar, como em "Digite 12 para
      confirmar. Depois de enviado, não pode ser interrompido.": no **Desligar** sempre, no
      **Reiniciar** com **Agora**, e no **Fazer logoff**, que conta pessoas. O Fazer logoff marca
      pessoas, não PCs.
    - O **Enviar uma mensagem** tem uma caixa **Mensagem**, e o **Enviar para 12 hosts** fica
      esmaecido até algo ser digitado. "Quem está logado e conectado recebe, mesmo com a tela
      bloqueada: a mensagem fica lá até a pessoa fechar. Quem está desconectado não recebe, nem
      quando voltar." Cada linha diz "Enviada para bruno" ou "Ninguém na frente da tela".
    - O **Desligar** acrescenta uma coluna **Despertar depois**, com **Sim**, **Não: outra
      sub-rede** ou **Não: MAC não lido**, e com **Agora** uma linha como "12 hosts desligam agora.
      9 deles podem ser despertados depois." (veja [Despertar um PC](#commands-wake-a-pc)).
    - Enquanto roda, a linha de cima diz "Executando: 3 de 12 concluídos…", as linhas esperando
      resposta dizem "Aguardando…", e o **Cancelar o restante** para as que não começaram.
    - O **Resultado** de cada linha diz o que aconteceu; um PC deixado de fora diz "Ficou de fora".
      Uma linha conta tudo, como em "9 de 12 reiniciam às 14:37. 2 não responderam; 1 falhou." Uma
      reinicialização ou um desligamento com espera acrescenta "· Cancelar", que o desfaz nesses
      PCs.
    - O **Copiar** copia o resumo e todas as linhas. O **Tentar de novo** roda as linhas que não
      deram certo nos PCs que foram lidos; o **Tentar outra conta…** pede uma conta para os PCs que
      recusaram a sua, ou onde ela não é administradora. Uma conta digitada é tentada num PC por
      vez até um aceitá-la: se um a recusar antes disso, os PCs que faltam não são tentados com ela.
    - Fechar a janela deixa o resumo na barra de status.
    - Hosts selecionados escondidos pela pesquisa ou por um grupo fechado ficam de fora, e uma
      linha diz quantos. Hosts sem endereço são pulados.
    - Todo PC que um comando alcança ganha uma linha no [histórico](#commands-the-history).

## O histórico <a id="commands-the-history"></a>

O **Exibir > Histórico…** (Ctrl+H) abre o histórico da lista aberta: cada reinicialização,
desligamento, reinicialização cancelada, sinal para despertar, logoff, desconexão, mensagem, serviço
ou spooler reiniciado e perfil excluído pelo CapyPanel, por qualquer pessoa que usa a lista, do mais
novo para o mais velho, sob títulos de dia.

![A janela Histórico: dez linhas em três dias sob Hoje, Ontem e uma data, uma com falha por Acesso negado e um perfil ignorado, em Todos os PCs, Todos os comandos e Qualquer data](../images/history-window-dark-pt-BR.png)

1. Leia a **Hora**, o **PC**, o **O quê**, o **Resultado** e o **Por** de cada linha.
2. Filtre com o **Pesquisar no histórico**, um PC (**Todos os PCs**), um comando (**Todos os
   comandos**) ou um período (**Qualquer data**, **Hoje**, **Últimos 7 dias**, **Últimos 30
   dias**). A contagem à direita diz "12 de 340 linhas".
3. O **Copiar** copia as linhas que você escolheu, ou todas as exibidas, prontas para colar no
   Excel.

??? note "Mais sobre o histórico"

    - Cada linha guarda quando, o PC e o endereço dele, o que foi feito e como terminou, e quem: a
      sua conta do Windows, com "como" e a conta usada no PC quando não era a sua. Uma mensagem
      guarda as pessoas que alcançou, nunca as palavras dela. Nada guarda senha.
    - Ele fica numa pasta ao lado da lista, `Clinic.history` ao lado de `Clinic.json`, um arquivo
      por pessoa, então todos que usam a lista veem todas as linhas. Quem pode ler a pasta da lista
      pode lê-lo, com os nomes das pessoas que um comando alcançou.
    - Enquanto você não pode gravar na pasta da lista, o seu fica neste PC, e a janela diz "O
      histórico fica só neste PC: o CapyPanel não consegue gravar na pasta da lista." Ele vai para
      o lado da lista quando você puder.
    - O **Configurações > Hosts > Geral > Histórico > Manter o histórico por** começa em 90 dias,
      de 1 a 3650. O arquivo de cada pessoa descarta as linhas mais antigas na próxima vez que é
      gravado.
    - A janela fica aberta ao lado da principal e fecha quando você troca de lista. As suas linhas
      entram na hora; as dos outros, como estavam quando você a abriu. O **Abrir o histórico** da
      Limpeza de perfis a abre em **Excluir perfis**.

## A janela Comandos <a id="commands-the-commands-window"></a>

![A janela Comandos: Host, Perfil, a engrenagem e Conectar na linha de cima, os grupos à esquerda, todos os comandos no meio, o que o escolhido encontrou à direita](../images/commands-window-dark-pt-BR.png)

A janela Comandos reúne todos os comandos de um PC, com a resposta ao lado. Abra-a pelo botão
**Comandos**, pelo **Todos os comandos…**, ou, para um endereço que não está na sua lista, pelo
**Conectar > Conexão manual…** (Ctrl+M) ou pelo **Conectar a DESK-07…** de uma pesquisa.

1. Escolha ou digite o PC na caixa **Host**, no topo. O **Perfil** e o **Conectar**, na mesma
   linha, abrem uma conexão com ele.
2. Escolha um comando no meio (setas, ou digite para pesquisar) e aperte **Enter** ou
   **Executar**.
3. Leia a resposta à direita.

É uma janela própria, ao lado da principal: você pode voltar à lista de hosts e deixá-la aberta. Um
clique duplo só escolhe, para um comando arriscado nunca rodar por acidente.

??? note "Mais sobre a janela Comandos"

    - A caixa **Host** lista os hosts que o painel de hosts mostra, como "DESK-02 · 192.0.2.12", e
      em **Recentes** os endereços que você digitou antes; `host:porta` funciona. Escolher outro
      host muda a janela inteira para ele, inclusive o **Perfil**. O título diz "Comandos ·
      DESK-02", ou "Conexão manual · 198.51.100.40" para um endereço digitado. O **Adicionar à
      lista de hosts…**, embaixo à esquerda, está sempre ali. Ele fica cinza quando não há nada
      para adicionar, e a dica dele diz o motivo: para um PC que a lista aberta já tem, onde ele
      está, como em "Já está na lista, em “Recepção”".
    - A engrenagem entre o **Perfil** e o **Conectar** ("Perfis de conexão…") abre
      **Configurações > Hosts > Conexão**, onde os perfis são criados. O **Conectar** fica azul quando há um host
      para conectar; com a caixa vazia, um clique nele põe o cursor no **Host**.
    - À esquerda, uma caixa **Pesquisa** e os seis grupos. No meio, cada comando com o atalho em
      cinza; o escolhido cresce para mostrar o que faz.
    - À direita, a resposta apresentada como o painel de detalhes a apresenta. Impressoras,
      programas e unidades mapeadas aparecem como tabelas: botão direito numa impressora para
      limpar a fila dela ou copiar a linha, e num programa para copiar ou exportar, ou abrir a lista
      na própria janela com uma pesquisa.
    - Pedir os Comandos de outro host vira a janela para esse host, e as respostas de cada host
      ficam guardadas enquanto a janela continua aberta.
    - Ela abre em 1120 × 620 na primeira vez e pode ser redimensionada: mais larga, os comandos e as
      respostas dividem o espaço a mais; mais estreita, as respostas mantêm a largura e a lista de
      comandos rola para o lado. Ela abre de novo no tamanho em que você a deixou.

## Mensagens que você pode ver <a id="commands-messages-you-may-see"></a>

![A faixa acima da tabela de hosts depois de um comando falhar, com Tentar outra conta](../images/commands-strip-failed-dark-pt-BR.png)

Um comando que deu certo diz isso em verde acima da tabela de hosts, como em "Mensagem enviada para
bruno em DESK-02.", e a faixa se fecha sozinha. Um que falhou diz isso em vermelho, com o motivo do
próprio Windows, e fica até você fechá-la.

| Mensagem | O que significa | O que fazer |
|---|---|---|
| <a id="command-access-denied"></a>"Não foi possível fazer logoff de bruno em DESK-02: acesso negado. É preciso uma conta de administrador naquele PC." | A conta não é administradora lá | O **Tentar outra conta…** pede uma, e para quais PCs, e executa o comando de novo |
| <a id="command-nobody-signed-in"></a>"… (ninguém conectado)" num comando esmaecido | A última atualização, de menos de 10 minutos atrás, não achou ninguém no PC | Atualize o host se alguém entrou desde então |
| <a id="command-no-folder"></a>"não há uma pasta aí." | O caminho em **Abrir um caminho…** não é uma pasta | Confira o caminho |
| <a id="command-spooler-still-stopping"></a>"O Spooler de Impressão em DESK-02 ainda está parando após 30 segundos, então não foi iniciado de novo. Tente outra vez daqui a um minuto." | O spooler levou mais de 30 segundos para parar, então o CapyPanel não o iniciou de novo. Até o spooler voltar, esse PC não imprime | Daqui a um minuto, use **Reiniciar o Spooler de Impressão…** de novo: ele espera o spooler parar e depois o inicia. Se ainda estiver parando depois disso, reinicie o PC |
| <a id="command-spooler-stayed-stopped"></a>"O Spooler de Impressão parou em DESK-02 e não iniciou de novo: …", ou em vários hosts **Parado: não iniciou de novo** | O spooler parou, mas o Windows se recusou a iniciá-lo de novo. Aquele PC não imprime até ele voltar | Leia o motivo do Windows. Inicie-o pelos **Serviços**, ou reinicie o PC |
| <a id="command-timed-out"></a>"Não foi possível … em DESK-02: demorou demais para responder." | A resposta não chegou a tempo: o PC está ocupado, a rede está lenta, ou o comando travou lá | Tente de novo. Se continuar acontecendo, confira o PC |
| <a id="command-windows-error"></a>"Não foi possível … em DESK-02: Erro do Windows …." | O Windows daquele PC recusou o comando com um código para o qual o CapyPanel não tem palavras | Tente de novo. O código é um dos códigos de erro de sistema do Windows, que a Microsoft lista por número |
