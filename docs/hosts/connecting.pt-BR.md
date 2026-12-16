# Conectando

O CapyPanel abre a tela de um host num visualizador VNC que você mesmo instala (UltraVNC ou
RealVNC), ou no cliente de Área de Trabalho Remota do próprio Windows. Ele nunca os distribui,
empacota ou baixa.

## Conectar a um host <a id="connecting-connect-to-a-host"></a>

1. Dê um clique duplo no host, aperte **Enter** ou clique em **Conectar** na barra de ferramentas.
2. Na primeira vez, o CapyPanel encontra o visualizador sozinho. Se ele não estiver instalado, o
   CapyPanel pede para instalá-lo ou localizar o `.exe`.
3. Digite a senha quando ela for pedida. Um perfil em **Pedida pelo** visualizador deixa isso para
   a janela do próprio visualizador. Um perfil em **Salva no CapyPanel** pede a senha no
   CapyPanel e a guarda até o CapyPanel fechar, ou no Gerenciador de Credenciais do Windows se
   você marcar **Lembrar neste computador**.

Selecione vários hosts e aperte **Enter** para abrir cada um na sua própria janela; uma senha que o
CapyPanel guarda é pedida no máximo uma vez por perfil, e mais de cinco hosts de uma vez pergunta
antes.

??? note "As ferramentas, e como elas recebem a senha"

    | Ferramenta | Como a senha chega a ela |
    |---|---|
    | **UltraVNC Viewer** | **Pedida pelo UltraVNC Viewer** (o perfil de uma instalação nova): o CapyPanel não passa nada, e a janela do próprio visualizador pede. **Salva no CapyPanel**: pela linha de comando, o único jeito que o UltraVNC aceita. Programas de segurança costumam registrar linhas de comando, e outros administradores do seu PC podem vê-las. O log do próprio CapyPanel nunca mostra a senha |
    | **RealVNC Viewer** | **Salva no CapyPanel** (como o perfil dele começa): por um pipe privado que só a sua conta do Windows pode abrir, lido uma vez. Nada é gravado em disco nem vai para a linha de comando. **Pedida pelo RealVNC Viewer**: a janela do próprio visualizador pede |
    | **Remote Desktop Connection** | Não entrega: o próprio cliente de Área de Trabalho Remota pede a senha |

    O Remote Desktop Connection vem com o Windows, então o CapyPanel o encontra na `System32`. Um
    visualizador VNC é encontrado onde o Windows registrou a instalação, nas pastas de Arquivos de
    Programas de costume e depois no seu PATH; uma cópia portátil descompactada em outro lugar não
    é. O caminho é salvo uma vez para todos no PC, como em **Configurações > Hosts > Conexão >
    Ferramentas remotas**.

??? note "Senhas"

    - Num perfil VNC em **Salva no CapyPanel**, o CapyPanel pede a senha na primeira vez que você
      conecta com ele e a lembra, por perfil, até fechar. Hosts com outro perfil nunca a recebem.
    - A janela que pede diz "Usada só nos hosts com este perfil de conexão." e depois como o
      visualizador a recebe: "O UltraVNC Viewer recebe a senha pela linha de comando, que
      programas de segurança costumam registrar e outros administradores deste PC podem ver.",
      ou "O RealVNC Viewer recebe a senha de forma privada, nunca pela linha de comando."
    - Toda janela que pede uma senha tem o **Lembrar neste computador**, desmarcado: "O Windows a
      guarda no Gerenciador de Credenciais para a sua conta do Windows. Senão, o CapyPanel a
      esquece ao fechar e pede uma vez na próxima." Em nenhum dos dois casos o CapyPanel grava uma
      senha num arquivo próprio. Uma janela começa marcada: quando um PC recusa uma conta cuja senha
      você tinha lembrado e o CapyPanel a pede de novo, para que digitá-la de novo a mantenha salva.
    - Senhas VNC clássicas têm no máximo 8 caracteres, então a caixa de senha de um perfil UltraVNC
      em **Só a senha** para em 8.

??? note "A verificação de login, antes de o UltraVNC mandar uma senha"

    O login VNC clássico por senha usa só os 8 primeiros caracteres da senha, e sua troca pode ser
    quebrada offline. Por isso, antes de um perfil UltraVNC que salva **usuário e senha** no
    CapyPanel conectar, o CapyPanel pergunta a cada servidor quais tipos de login ele oferece: ele
    lê a saudação do servidor e desliga sem fazer login. Cada servidor é consultado uma vez enquanto
    o CapyPanel está aberto, e de novo só quando não deu para ler. Um servidor que não aceita
    usuário e senha é pulado, com uma mensagem, e nunca recebe sua senha.

    - A verificação leva poucos milissegundos por host numa rede local.
    - Um servidor que não pode ser consultado (inacessível, ou recusando conexões) ainda abre no
      visualizador, que mostra o erro real.
    - Um servidor com o plugin SecureVNC anuncia só o plugin, então a verificação não consegue
      distinguir os dois tipos de login nesse caso.
    - Servidores UltraVNC até a 1.6.1 recusam um PC depois de seis conexões que não fazem login,
      dizendo que a conexão foi rejeitada depois de tentativas demais. O bloqueio sai na primeira
      conexão que faz login depois de um minuto sem tentativas: espere um minuto e abra o host uma
      vez pelo próprio UltraVNC Viewer, ou reinicie o serviço do UltraVNC nele.

## Escolher como um host conecta <a id="connecting-choose-how-a-host-connects"></a>

Um **perfil de conexão** diz como um host conecta: a **ferramenta**, onde a **senha** é digitada
(no visualizador, ou salva no CapyPanel) e as **opções** da ferramenta, como o **plugin SecureVNC**
do UltraVNC.

- **Para um grupo:** botão direito nele > **Perfil de conexão**. Todos os hosts dentro dele o
  seguem, a menos que definam o próprio.
- **Para um host:** escolha-o em **Conectar com** no painel de detalhes, ou no **Editar
  selecionado…** (F2), que pode cobrir vários hosts de uma vez.
- **Só uma vez:** o menu **Conectar** da barra de ferramentas lista um item por perfil, como
  **Conectar com Remote Desktop**; os hosts selecionados abrem com ele desta vez, sem serem
  alterados.

"Do grupo" significa que o host segue o grupo mais próximo que define um perfil. Hosts sem perfil
em lugar nenhum usam o padrão.

![A seção Conexão do painel de detalhes: endereço, grupo, Conectar com e Comandos como](../images/commands-details-dark-pt-BR.png)

??? note "Mais sobre o Conectar com e o Comandos como"

    - O **Conectar com** abre a mesma lista do menu **Perfil de conexão** de um grupo: a escolha do
      grupo, como "Do grupo “Front desk”: UltraVNC", ou um perfil pelo nome. Uma chavinha ao lado do
      nome quer dizer que há um login guardado para aquele perfil; a dica dela diz o usuário.
    - A lista termina, depois de uma linha, com **Perfis de conexão…**: ele abre **Configurações >
      Hosts > Conexão** nos perfis, como o comando do menu **Conectar**, e nunca muda o perfil do
      host.
    - O **Comandos como** é a conta que lê quem está logado e executa os comandos do host. Ele
      oferece **Seguir as Contas** (o que a tabela Contas dá a este PC), **Sua conta do Windows**,
      cada conta da tabela e **Outra conta…**. Escolher uma a define só para este PC, com um
      alfinete ao lado do nome; o **Seguir as Contas** tira o alfinete. Ele também está no menu do
      botão direito de vários hosts selecionados e no de um grupo.
    - Uma lista guarda só o ID de um perfil. Um host ou grupo que cita um perfil que o seu PC não
      tem segue o perfil do grupo, ou o padrão, e o que falta aparece como "não disponível neste
      PC".

## Configurar os perfis de conexão <a id="connecting-set-up-connection-profiles"></a>

Abra **Configurações > Hosts > Conexão > Perfis de conexão** (ou **Conectar > Perfis de conexão…**)
para adicionar, editar, duplicar, excluir ou restaurar os que vêm com o CapyPanel. Cada perfil tem
um **Nome**, uma **Ferramenta** e uma **Porta** (em branco para a da própria ferramenta), e depois
só as linhas que a ferramenta usa. As colunas da lista são **Perfil**, **Ferramenta** e **Senha**.

![Um perfil novo do UltraVNC: Nome, Ferramenta e Porta, depois a Senha em Pedida pelo UltraVNC Viewer, a lista Usuário e senha em cinza e a opção SecureVNC plugin](../images/profile-password-viewer-dark-pt-BR.png)

- **Senha** (UltraVNC e RealVNC): **Pedida pelo** visualizador, onde um perfil novo começa, ou
  **Salva no CapyPanel**. Pedida pelo visualizador, o CapyPanel não passa nada e a janela do próprio
  visualizador pede. Salva no CapyPanel, o CapyPanel a pede no primeiro Conectar e a repassa. A
  lista embaixo das duas diz **Usuário e senha** ou **Só a senha**; ela fica cinza enquanto o
  visualizador pede.
- **Opções**: o **SecureVNC plugin** do UltraVNC, e as da Área de Trabalho Remota (abaixo). A Área
  de Trabalho Remota não tem a parte da senha.

Escolher **Salva no CapyPanel** no UltraVNC pergunta antes: "Salvar a senha no CapyPanel? O
UltraVNC Viewer recebe a senha pela linha de comando, que programas de segurança costumam
registrar e outros administradores deste PC podem ver." O **Cancelar** é o padrão, e volta a
escolha. A pergunta vem num perfil novo ou duplicado, e num perfil que já existe na primeira vez
que uma mudança poria a senha na linha de comando. O RealVNC nunca pergunta: a senha dele vai
por um pipe privado.

O CapyPanel começa com **UltraVNC**, **RealVNC** e **Remote Desktop**. Numa instalação nova, o do
UltraVNC fica em **Pedida pelo UltraVNC Viewer**, com o **SecureVNC plugin** marcado: um servidor
sem o plugin conecta mesmo assim, depois de o UltraVNC Viewer perguntar se segue sem
criptografia. O do RealVNC fica em **Salva no CapyPanel (usuário e senha)**. Uma atualização deixa
os perfis que já estão num PC como estão. **Hosts sem perfil usam**, a última linha, é o perfil
dos hosts que não têm um próprio.

Na primeira vez que você conecta com um perfil cujo visualizador pede, quando esse visualizador
receberia a senha pela linha de comando (o UltraVNC), um aviso diz isso uma vez por conta do
Windows: "O UltraVNC Viewer pede o usuário e a senha ao conectar. Para salvá-los no CapyPanel,
mude este perfil em Configurações › Hosts › Conexão."

??? note "Onde os perfis ficam, e quem pode alterá-los"

    - Todos os perfis ficam em `C:\ProgramData\CapyPanel\profiles\`, então todos no PC veem os
      mesmos. **As permissões do Windows decidem quem pode alterá-los**: o CapyPanel cria a pasta
      somente leitura para os outros usuários, e um arquivo de perfil criado por outro usuário (que
      não seja administrador) é ignorado. O **Hosts sem perfil usam** também é salvo ali.
    - Um perfil inicial é adicionado uma vez, também num PC que já tinha perfis; um que você exclui
      continua excluído.
    - Excluir um perfil pergunta antes, com quantos hosts e grupos da lista aberta o usam. Eles
      passam a seguir o perfil do grupo, ou o padrão.
    - Um perfil pode indicar um visualizador que não está instalado neste PC (ele aparece marcado).
      O CapyPanel pede o visualizador só na hora de conectar.

??? note "UltraVNC: o arquivo de configurações próprio de um perfil"

    Antes da 0.31.1, um perfil do UltraVNC podia levar um arquivo de configurações `.vnc` salvo
    no UltraVNC Viewer. Um perfil novo não pode mais escolher um. Um perfil que já tem um continua
    a usá-lo: a janela dele mostra **Ajustes:** "Arquivo de configurações próprio", e o **Usar
    padrões** tira o arquivo quando você salva. O **Duplicar…** o copia.

    O arquivo fica junto do perfil (`profiles\<id>.vnc`) e é usado como foi salvo, inclusive o
    plugin de criptografia; só o `host` é esvaziado. Enquanto um perfil tem arquivo, as opções
    dele ficam desligadas: quem decide é o arquivo. Ao conectar, o visualizador recebe uma cópia
    temporária, apagada um minuto depois.

    Uma senha salva dentro do arquivo é apagada: nessa cópia, em todo arquivo que o CapyPanel
    grava e, a cada início, nos arquivos que já estão na pasta de perfis, quando a sua conta do
    Windows pode gravar ali. Um arquivo `.vnc` guarda a senha com a criptografia de chave fixa do
    VNC, que ferramentas gratuitas desfazem, e toda conta do PC pode ler a pasta de perfis. Um
    arquivo que o CapyPanel não consegue ler como configurações do visualizador fica como está, e
    o Conectar diz o motivo (veja [Mensagens que você pode ver](#connecting-messages-you-may-see)).

??? note "Perfis de Área de Trabalho Remota"

    Um perfil de Área de Trabalho Remota abre o host no `mstsc`, na porta 3389, a menos que o host
    ou o perfil defina outra. As opções dele são **Sessão administrativa (só servidores)**, **Tela
    cheia** e **Usar todos os meus monitores**; não há arquivo de configurações. O CapyPanel nunca
    lida com a senha da Área de Trabalho Remota: o cliente a pede. Se você marcar **Lembrar de mim**
    lá, o Windows guarda esse login por conta própria, como `TERMSRV/<endereço>`; remova-o no
    **Painel de Controle > Gerenciador de Credenciais**.

## Usar outra conta em alguns PCs <a id="connecting-use-another-account-on-some-pcs"></a>

Ler quem está logado e executar [comandos](commands.pt-BR.md) precisam de uma conta que seja
administradora naquele PC. Por padrão, é a sua própria conta do Windows. Para usar outra:

1. Abra **Configurações > Hosts > Credenciais > Contas** e clique em **Adicionar…**.
2. Digite o **Usuário** (vazio para a sua conta do Windows) e, se quiser, a **Senha**; senão, ela é
   pedida na primeira vez que precisar.
3. Em **Usar para**, escolha **Todos os PCs**, **Um PC**, **Um grupo** ou **Uma tag**, e depois
   **Adicionar**.

Quando várias linhas servem para um PC, a mais específica vale: "A conta do próprio PC vale mais
que a do grupo, a do grupo mais que a da tag, e essas mais que Todos os PCs." A tabela é só sua,
"guardadas nas suas próprias configurações, nunca nas listas de hosts compartilhadas".

??? note "Mais sobre as contas"

    | Coluna | O que ela mostra |
    |---|---|
    | **Conta** | O usuário, como `DOMÍNIO\usuário` |
    | **Usada para** | **Todos os PCs**, um grupo, como "Grupo Clinic › Front desk", uma tag, ou um PC, como "DESK-02 (198.51.100.20)" |
    | **Guardada em** | Onde a senha está: **Gerenciador de Credenciais**, **Temporária**, ou **Pedida quando precisar** |

    - O **Remover** tira a linha, e a senha salva dela junto. Os grupos e as tags são os da lista
      aberta.
    - Quando PCs respondem **Sem direitos de administrador** ou **Conta recusada**, o CapyPanel
      pede outra conta (depois de um Atualizar, ou com o **Tentar outra conta…** depois de um
      comando que falhou) na **Conta para outros PCs**, com o **Usar para** oferecendo este PC,
      cada grupo e tag que eles têm em comum, ou todos os PCs, do mais específico para o mais
      geral. O **Usar conta** a transforma numa linha da tabela. "Se um computador recusar a conta,
      o CapyPanel para e pergunta de novo em vez de tentá-la nos outros, para a conta não ser
      bloqueada."
    - Em PCs que não estão num domínio, o Administrador interno é a única conta local que o
      Windows aceita remotamente.

## Esquecer uma senha salva <a id="connecting-forget-a-saved-password"></a>

1. **Conectar ▾ > Credenciais salvas…** (ou **Gerenciar…** em **Configurações > Hosts >
   Credenciais**).
2. Escolha o login e clique em **Esquecer**, ou em **Esquecer todas**.

O CapyPanel não consegue saber quando um visualizador recusa uma senha, então é assim que se corrige
um erro de digitação. Um login esquecido aqui também é apagado do Gerenciador de Credenciais.

??? note "Mais sobre as credenciais salvas"

    "Todos os logins que o CapyPanel guarda para você. As senhas nunca aparecem aqui." A janela
    lista **Usada para** (o perfil, ou os PCs para que uma conta é usada), **Ferramenta**,
    **Usuário** ("(só senha)" num perfil que só recebe senha) e **Guardada** (**Gerenciador de
    Credenciais**, ou **Temporária** até o CapyPanel fechar). O Windows os criptografa para a sua
    conta, "então quem usar a sua sessão do Windows pode se conectar com eles."

    O **Esquecer todas** pergunta antes, listando cada login; o Cancelar é o botão padrão. As contas
    SNMP e do Doc360 das impressoras não aparecem: elas são gerenciadas em **Configurações >
    Impressoras > Conexão** (veja
    [Definir a conta SNMP](../printers/checking.pt-BR.md#definir-a-conta-snmp)). Os logins da Área
    de Trabalho Remota também não.

## Conectar a um endereço que não está na lista <a id="connecting-connect-to-an-address-that-isnt-in-the-list"></a>

**Conectar > Conexão manual…** (Ctrl+M) abre a janela Comandos com a caixa **Host** vazia: digite o
endereço, escolha um **Perfil** e clique em **Conectar**. Um endereço com porta, como
`192.0.2.77:5901`, usa aquela porta. O **Adicionar à lista de hosts…**, embaixo à esquerda, põe o
PC na lista aberta (veja [A janela Comandos](commands.pt-BR.md#a-janela-comandos)).

Ou digite-o na caixa de pesquisa acima da tabela de hosts. Enquanto nenhum host da lista tiver
esse nome ou endereço, o **Conectar a DESK-07…** aparece, na tabela vazia ou como a última linha
da lista, embaixo das linhas. Ele abre a mesma janela com o PC já em **Host**; nada se conecta até
você clicar em **Conectar** lá.

## Mensagens que você pode ver <a id="connecting-messages-you-may-see"></a>

| Mensagem | O que significa | O que fazer |
|---|---|---|
| <a id="connect-name-not-address"></a>O nome de um host não pode ser usado como endereço | Ele não tem endereço, e um nome como "Ala 2A - Posto" não é um nome de computador | Edite o host e acrescente o endereço; o CapyPanel oferece isso |
| <a id="connect-login-check-skipped"></a>Um servidor pulado pela verificação de login | Ele não aceita usuário e senha, então nunca recebeu a sua | Use um perfil em **Só a senha** para ele |
| <a id="connect-profile-not-available"></a>"não disponível neste PC" | Um host ou grupo cita um perfil que este PC não tem | Escolha outro perfil, ou adicione esse |
| <a id="connect-viewer-not-found"></a>O visualizador pede para ser instalado ou localizado | O visualizador VNC não foi encontrado | Instale-o, ou mostre ao CapyPanel onde está o `.exe` |
| <a id="connect-password-not-saved"></a>"Não foi possível salvar a senha no Gerenciador de Credenciais do Windows: …", e depois "Ela fica guardada até o CapyPanel fechar." | O Windows recusou salvá-la, então o CapyPanel só a guarda até fechar | Nada por enquanto. Se continuar acontecendo, procure as entradas do CapyPanel em Painel de Controle › **Gerenciador de Credenciais** › **Credenciais do Windows** |
| <a id="connect-password-not-deleted"></a>"Não foi possível apagar a senha salva no Gerenciador de Credenciais do Windows: …" | O Windows recusou apagá-la, então ela continua salva | Apague-a você mesmo lá: Painel de Controle › **Gerenciador de Credenciais** › **Credenciais do Windows**, em "CapyPanel/" |
| <a id="connect-couldnt-start"></a>"Não foi possível iniciar o … para …: …" | O Windows não conseguiu abrir a ferramenta remota, como a Área de Trabalho Remota ou o visualizador VNC, ou o arquivo de configurações próprio de um perfil do UltraVNC não pôde ser lido. O motivo vem depois dos dois-pontos | Confira o caminho da ferramenta em **Ferramentas remotas**, em Configurações › Hosts › Conexão |
| <a id="connect-settings-not-saved"></a>"Não foi possível salvar os perfis de conexão: …", "Não foi possível salvar como os PCs são lidos: …" ou "Não foi possível salvar onde as ferramentas estão: …" | O Windows recusou gravar essa parte de Configurações › Hosts › Conexão. O motivo vem depois dos dois-pontos. Uma parte para todos neste PC precisa de um administrador | Resolva o que o motivo diz e faça a alteração de novo |

### Versões anteriores <a id="connecting-older-versions"></a>

Mensagens que um CapyPanel mais antigo pode mostrar. Elas ficam aqui para os links dele
continuarem caindo nelas.

| Mensagem | O que significa | O que fazer |
|---|---|---|
| <a id="connect-settings-file-unusable"></a>"Não foi possível usar “…”: …" | Até a 0.31.0, um perfil de conexão podia citar um arquivo de configurações do visualizador, e esse arquivo não pode ser lido | Escolha outro arquivo no perfil ou corrija esse, ou atualize o CapyPanel: a partir da 0.31.1 um perfil não escolhe um |
