# Verificando hosts

O CapyPanel pode verificar se os seus PCs estão ligados, quem está logado neles e o que cada PC é.
As respostas aparecem nas colunas **Status** e **Usuário** e no painel de detalhes. O status e os
usuários ficam só na memória e somem quando o CapyPanel fecha; para guardá-los, exporte-os pelo
**Relatório** (veja
[Exportar hosts para uma planilha](host-lists.pt-BR.md#exportar-hosts-para-uma-planilha)). Os dados
do PC ficam guardados num arquivo ao lado da lista, então continuam lá da próxima vez (veja
[Ler os dados de um PC](#hosts-checking-read-a-pcs-facts)). Editar o endereço de um host apaga
tudo isso.

## Verificar os seus hosts <a id="hosts-checking-check-your-hosts"></a>

1. Clique em **Atualizar todos** na barra de ferramentas (**F5**). Ele verifica todos os hosts que
   a tabela mostra: o grupo escolhido com seus subgrupos, uma tag, Todos os hosts, Sem grupo ou os
   resultados de uma pesquisa.
2. Para verificar só alguns, use o botão direito num host para **Atualizar host**, em vários para
   **Atualizar 3 hosts**, ou num grupo para **Atualizar grupo**.
3. A barra de status mostra o andamento, 8 hosts por vez, com um botão **Parar**.

??? note "Mais sobre o Atualizar"

    - O **Atualizar todos** e o **F5** sempre verificam o status e os usuários logados de todos os
      hosts exibidos. O F5 é ignorado enquanto uma verificação já está rodando.
    - O **Atualizar host** lê o status, os usuários logados e os dados do PC de um host. Todo outro
      Atualizar que você roda, inclusive o do Relatório, também lê a **Última reinicialização** e o
      **Livre em C:** de cada PC online, seja o que for que estiver marcado. Os outros dados do PC
      vêm do **Ler dados dos PCs** (veja
      [Ler os dados de vários PCs](#hosts-checking-read-the-facts-of-many-pcs)).
    - Para esses dois dados, o CapyPanel entra em cada PC com a conta que já usa nele, e nunca pede
      uma: um PC cuja senha ele ainda não tem fica só com o status, e depois que um PC recusa uma
      conta que você digitou, os PCs que faltam também. Cada PC em que ele entra registra isso no
      log de segurança como um logon de rede, como já acontecia com os usuários logados marcados. O
      status verificado sozinho não lê nenhum dos dois.
    - Verificar quem está logado em mais de 50 hosts pergunta antes.
    - Um host sem endereço, cujo nome não é um nome de computador, é pulado com um aviso na barra de
      status.

## Ler o status de um host <a id="hosts-checking-read-a-hosts-status"></a>

| Status | O que significa |
|---|---|
| **Online** | Um ping, ou uma das portas em que o CapyPanel conecta, respondeu |
| **Offline** | Nada respondeu em 2 segundos |
| **Host não encontrado** | O nome ou endereço não existe |
| **Não verificado** (cinza) | Ninguém o atualizou ainda. Esses hosts ficam por último na ordenação |

Passe o mouse sobre um status para ver quando ele foi verificado e qual endereço respondeu. O painel
de detalhes diz isso embaixo do nome do host, como "Online · verificado em 10:41". O status não usa
conta nenhuma e não precisa de direitos de administrador. Toda leitura de um PC, dos usuários
logados ou dos dados do PC, verifica o status antes: um PC que não responde aparece como **Offline**
e não é lido.

??? note "Como o status é verificado"

    As portas são a 445 (compartilhamento de arquivos do Windows), a 22 (SSH) e a porta de cada
    ferramenta, como a 3389 da Área de Trabalho Remota, mas nunca a de uma ferramenta VNC:
    servidores UltraVNC até a 1.6.1 contam cada conexão que não faz login como um login que falhou,
    e recusam o PC depois de seis. Uma conexão recusada conta como resposta. Todos os endereços do
    nome são tentados, cabo e Wi-Fi: um PC que só responde no endereço do Wi-Fi pode estar com o
    cabo solto.

    Quando um PC não respondeu, os detalhes dizem isso uma vez embaixo do nome, como "Offline ·
    verificado em 10:41", e **Logados** e **Dados do PC** mostram um só traço ou uma linha com o
    motivo.

## Verificar o status sozinho <a id="hosts-checking-have-status-checked-on-its-own"></a>

**Configurações > Hosts > Geral > Atualizar o status sozinho** verifica o status dos hosts exibidos
**a cada minuto**, a cada **5**, **15** ou **30 minutos**, ou num intervalo **Personalizado…** de 1 a
120. Começa **Desligado**. "Só ping e portas: nenhuma conta é usada. O Atualizar da barra sempre
funciona."

## Ver quem está logado <a id="hosts-checking-see-who-is-logged-on"></a>

A coluna **Usuário** mostra quem está logado, como `DOMÍNIO\usuário`, com "(desconectado)" para
uma sessão desconectada, ou **Ninguém**. O painel de detalhes lista cada sessão em **Logados**: o
usuário, uma etiqueta **Ativo** ou **Desconectado**, se a pessoa está no computador (**Console**) ou
na **Área de Trabalho Remota**, de qual PC ela veio e desde quando.

É preciso uma conta de administrador em cada host. Nada é instalado nos hosts, e funciona qualquer
que seja o idioma deles.

??? note "Mais sobre os usuários logados"

    - As sessões ativas vêm primeiro. Antes de qualquer verificação a seção diz **Não verificado**;
      sem ninguém logado, **Ninguém logado**; e quando a verificação falha, o motivo (veja a tabela
      no fim), com a explicação completa na dica.
    - **Exibir > Mostrar domínio dos usuários** vem ligado e é lembrado. Desligue para ver só
      `usuário` na coluna, no painel de detalhes e nas pesquisas; ao passar o mouse, o
      `DOMÍNIO\usuário` completo continua aparecendo, então um "admin" local não passa pelo do
      domínio.
    - Depois que alguém faz logoff, a pessoa pode aparecer como desconectada por um tempo ou sumir,
      como na aba Usuários do Gerenciador de Tarefas. É assim que o Windows informa.
    - O CapyPanel lê isso pelo próprio serviço de sessões remotas do Windows.

## Quando um host recusa a sua conta <a id="hosts-checking-when-a-host-refuses-your-account"></a>

Por padrão o CapyPanel usa a sua própria conta do Windows. Quando hosts respondem **Sem direitos de
administrador** ou **Conta recusada**:

1. Quando o Atualizar termina, o CapyPanel pede outra conta em **Conta para outros PCs**, dizendo
   os hosts a que ela se refere (os cinco primeiros, e depois quantos mais).
2. Digite-a. Ela é tentada num host por vez até um aceitar; se um host a recusar antes disso, o
   CapyPanel para e pergunta de novo, para uma senha digitada errada não bloquear a conta.
3. Esses hosts são verificados de novo, e a conta vira uma linha de **Configurações > Hosts >
   Credenciais > Contas**.

Depois que um host aceitou a conta, um host que ainda a recusa mostra o erro dele e o Atualizar
continua. Os hosts que recusaram da última vez são tentados por último, para não pararem o próximo
Atualizar antes de ele começar.

Para o CapyPanel parar de pedir para um PC, selecione-o e marque **Comandos ▾ > Verificar > Não
pedir outra conta**, ou clique em **Não pedir** para ele na [janela
Comandos](commands.pt-BR.md#commands-the-commands-window). Para vários hosts, clique com o botão
direito neles para **Não pedir outra conta para 3 hosts**; em hosts todos marcados, ele volta a
pedir. Um PC marcado continua sendo lido a cada Atualizar: quando ele responde **Sem direitos de
administrador**, a coluna Usuário diz isso, mas a **Conta para outros PCs** o deixa de fora. Uma
senha recusada ainda pede, e os comandos rodados nele também. A marca fica só neste computador.

O **Comandos como** do painel de detalhes diz qual conta cada host acaba usando. Veja
[Contas para outros PCs](connecting.pt-BR.md#usar-outra-conta-em-alguns-pcs) para dar uma conta própria a um
PC, um grupo, uma tag ou a todos os PCs.

## Ler os dados de um PC <a id="hosts-checking-read-a-pcs-facts"></a>

![A seção Dados do PC no painel de detalhes: última reinicialização, espaço livre, Windows, modelo, número de série, memória e BIOS](../images/commands-pc-facts-dark-pt-BR.png)

Selecione um host e fique nele por um instante: o painel de detalhes termina com os **Dados do PC**,
o que o PC diz sobre si mesmo. São a **Última reinicialização**, **Livre em C:**, **Windows** (como
em "Windows 11 Pro 25H2 · 26200.9168"), **Modelo**, **Número de série**, **Memória** e **BIOS**. O
**Ler de novo** lê tudo outra vez. Um PC que não responde aparece como **Offline**, e os dados dele
dizem **Inacessível**.

O CapyPanel os guarda, então eles estão lá da próxima vez que ele abrir, com a hora em que foram
lidos no título, como em "Dados do PC · 17:40". Todo Atualizar mantém a **Última reinicialização** e
o **Livre em C:** em dia.

Para vê-los na tabela, marque-os em **Exibir > Colunas**, ou clique com o botão direito nos títulos
das colunas. São oito, desligadas até você marcar: **Número de série**, **Modelo**, **Windows**,
**Memória**, **BIOS**, **Livre em C:**, **Última reinicialização** e **Dados lidos em**. A dica de
cada célula diz quando ela foi lida. **Memória**, **Livre em C:**, **Última reinicialização** e
**Dados lidos em** ordenam por tamanho e por hora, com os PCs nunca lidos por último, e a pesquisa
procura nas que estão à mostra.

??? note "Mais sobre os dados do PC"

    - Até serem lidos, a seção diz "Ainda não lido", com um botão **Ler**. O espaço livre e a última
      reinicialização chegam primeiro, enquanto o título diz "Dados do PC · lendo…"; o resto vem
      alguns segundos depois.
    - Cada dado é lido à parte, então um que falha não leva os outros junto: um dado que não pôde
      ser lido diz o motivo em âmbar no lugar dele. Clique nessa linha para copiá-la. O log do
      aplicativo diz qual parte falhou.
    - O **Atualizar host**, e o **Comandos ▾ > Verificar > Dados do PC** da barra de ferramentas ou
      da janela Comandos, também os leem (veja [Comandos em um host](commands.pt-BR.md)).
    - Uma leitura que falha mantém os dados da última que deu certo. Os detalhes dão o motivo, depois
      "Mostrando o que foi lido em 17:40.", com os dados guardados embaixo.
    - A hora do título é a da leitura mais antiga entre os dados mostrados. As horas de hoje vêm só
      com a hora; as de outro dia trazem também a data.
    - Os dados ficam guardados só para o endereço de onde foram lidos. Um host que você remove, ou
      cujo endereço você muda, os perde. Um PC reiniciado pelo CapyPanel aparece como **Offline**
      quando para de responder, e quando responde o status, quem está logado, a **Última
      reinicialização** e o **Livre em C:** são lidos de novo.

## Ler os dados de vários PCs <a id="hosts-checking-read-the-facts-of-many-pcs"></a>

1. Clique em **Ler dados dos PCs** na barra de ferramentas para ler todos os hosts que a tabela
   mostra.
2. Para ler só alguns, selecione-os e use o botão direito para **Ler dados do PC de 3 hosts**, ou
   o botão direito num grupo para **Ler dados do PC do grupo**. Os dois ficam logo abaixo do
   Atualizar.
3. A barra de status mostra o andamento, como em "Lendo dados dos PCs: 3 de 12…", 8 hosts por vez,
   com um botão **Parar**.

Quando termina, a barra de status diz quantos foram lidos, "Dados do PC lidos em 11 hosts.", e
nomeia os que não foram, como em "1 host não pôde ser lido: DESK-07." Um PC que não respondeu à
verificação de status aparece como **Offline**. Cada um deles diz o motivo nos detalhes e mantém os
dados que já tinha.

??? note "Mais sobre ler vários PCs"

    - Mais de 50 hosts pergunta antes: "Ler os dados do PC de 120 hosts?"
    - Ele entra com a conta que cada PC usa, como um comando. Quando um PC recusa uma conta que você
      digitou, essa conta não é tentada nos outros, e o CapyPanel pede outra em **Conta para outros
      PCs**, como o Atualizar faz.
    - O **Ler dados dos PCs** começa sem tecla. Dê uma a ele em **Configurações > CapyPanel >
      Atalhos de teclado** (veja
      [Atalhos de teclado](../settings-and-files.pt-BR.md#settings-capypanel-keyboard-shortcuts)).
    - O arquivo em que os dados ficam guardados está em
      [Onde o CapyPanel guarda os arquivos](../settings-and-files.pt-BR.md#settings-where-capypanel-keeps-its-files).

??? note "Como o CapyPanel lê outros PCs"

    O status usa ping e portas, e os usuários logados usam o serviço de sessões remotas do Windows.
    Os dados do PC, os programas instalados, as unidades mapeadas e a
    [Limpeza de perfis](../profiles/user-profiles.pt-BR.md) leem o PC pelo **WMI**, o serviço de
    gerenciamento do próprio Windows, que todo PC com Windows responde. Nada é instalado nem aberto
    no outro PC.

    No seu próprio PC, o CapyPanel fala com o WMI sozinho, pelos objetos de script do Windows. Ele
    só abre o PowerShell para isso quando não consegue fazer isso no seu PC de jeito nenhum, e nunca
    porque a leitura de um PC falhou. O log do aplicativo diz, a cada início, de que jeito ele lê.

    As **Configurações > Hosts > Conexão > Ler outros PCs com** definem o jeito para todos no seu
    PC:

    | Opção | O que faz |
    |---|---|
    | **Automático (recomendado)** | WMI direto, e pelo PowerShell só quando isso não dá neste PC. O "em uso:" ao lado diz o jeito que ele está usando |
    | **WMI direto** | Sempre fala com o WMI sozinho e nunca abre o PowerShell, mesmo quando não consegue; nesse caso as leituras falham e dizem por quê |
    | **WMI pelo PowerShell** | Abre o PowerShell no seu PC para falar com o WMI, como o CapyPanel fazia antes da 0.24. Um caminho de volta, caso a leitura direta dê problema na sua rede |

    Os dois jeitos fazem as mesmas perguntas ao outro PC e recebem as mesmas respostas; só muda o que
    abre no seu próprio PC.

## Ver vários hosts de uma vez <a id="hosts-checking-see-several-hosts-at-once"></a>

Selecione vários hosts e o painel de detalhes os resume com o que o CapyPanel já sabe, para você ver
o que um comando vai alcançar antes de rodá-lo:

- "12 hosts selecionados", com os grupos deles embaixo, como em "Em 2 grupos: Lab A, Sem grupo".
- Quando foram verificados, como em "Verificados entre 09:02 e 09:20.": "Do último Atualizar de
  cada host. A janela de um comando lê de novo antes de rodar qualquer coisa."
- **Status**: "9 online, 2 offline, 1 não verificado". Cada host conta uma vez, então as contagens
  somam o número do título. Uma linha âmbar conta os hosts com reinicialização pendente.
- **Logados**: "7 pessoas em 5 hosts: 5 ativas, 2 desconectadas.", depois "Ninguém em 4 hosts; 3
  não lidos." Um host cujos usuários não foram lidos conta como não lido, nunca como ninguém.
- **Hosts**: todos os hosts selecionados, um por linha, com o status, o nome, quem está conectado,
  ou "não lido", e a hora de uma reinicialização pendente. As pessoas na frente da tela vêm
  primeiro, depois os hosts com alguém conectado, depois os offline ou não verificados, e então o
  resto. Um clique numa linha deixa a seleção como está.

Os botões de cima são os de um host, nos mesmos lugares: **Atualizar**, **Comandos**, **Usuários** e
**Energia**, e depois os seus comandos rápidos, cada um rodando em todos os hosts selecionados (veja
[Executar um comando em vários hosts](commands.pt-BR.md#commands-run-a-command-on-several-hosts)).
Um comando rápido que funciona em um host por vez fica esmaecido: "Um host por vez: selecione só um
para usar."

??? note "Mais sobre vários hosts"

    - Selecionar não lê nada dos PCs: o **Atualizar** põe tudo em dia. Enquanto um Atualizar roda,
      o painel acompanha mais ou menos uma vez por segundo.
    - Antes de qualquer verificação, ele diz "Não verificados: use Atualizar".
    - De mais de três grupos, a linha dá só quantos, como em "Em 5 grupos".

## Mensagens que você pode ver <a id="hosts-checking-messages-you-may-see"></a>

| Mensagem | O que significa | O que fazer |
|---|---|---|
| <a id="pc-unreachable"></a>**Inacessível**, ou depois de um comando: "ele não respondeu. Está desligado, fora da rede, ou um firewall bloqueia o compartilhamento de arquivos." | A porta 445 (compartilhamento de arquivos do Windows) não respondeu: o PC está desligado, fora da rede, bloqueia o compartilhamento de arquivos ou não é Windows | Confira se o PC está ligado e na rede |
| <a id="pc-no-admin-rights"></a>**Sem direitos de administrador** | A conta não é administradora nesse host | Use outra conta (veja acima) |
| <a id="pc-account-rejected"></a>**Conta recusada**, ou depois de um comando: "ele não aceitou a conta: senha errada, conta bloqueada ou uma conta em que ele não confia." | O host recusou a conta | Confira a conta, ou use outra |
| <a id="pc-couldnt-read"></a>**Não foi possível ler** | O host respondeu, mas as sessões não puderam ser lidas | Passe o mouse para ver o motivo; tente de novo mais tarde |
| <a id="pc-no-access"></a>"Sem acesso: precisa de uma conta de administrador neste PC" | Um dado do PC precisa de uma conta de administrador | Use uma conta de administrador para esse host |
| <a id="pc-powershell-blocked"></a>"Não foi possível ler: o Windows não deixou o PowerShell abrir no seu PC (um antivírus pode bloqueá-lo)", ou depois de um comando: "o Windows não deixou o PowerShell abrir no seu PC. Um antivírus pode bloqueá-lo." | Foi o seu próprio PC que recusou abrir o PowerShell, não o que você estava lendo | Confira o antivírus do seu PC, ou ponha o **Ler outros PCs com** em **WMI direto** |
