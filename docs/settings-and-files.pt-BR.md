# Configurações e arquivos

As Configurações são a engrenagem embaixo na barra lateral, e **Arquivo > Configurações…**
(Ctrl+,). **Cada escolha vale assim que você a faz**: não há botão Salvar, e o **×** da janela ou o
**Esc** a fecham. Esta página lista cada configuração, página por página, e onde o CapyPanel guarda
os arquivos.

![As Configurações em CapyPanel > Geral: a lista de páginas à esquerda, com Atalhos de teclado embaixo de Geral; Aparência, Inicialização e fechamento, e Novas versões, marcada Todos neste PC, à direita](images/settings-dark-pt-BR.png)

## Encontrar uma configuração <a id="settings-find-a-setting"></a>

Digite três letras ou mais em **Pesquisar configurações**, no alto à esquerda. O lado direito
mostra todas as seções que as mencionam, de todas as páginas, com as palavras encontradas marcadas
em amarelo, e as configurações funcionam ali mesmo.

??? note "Mais sobre a janela"

    - As páginas são agrupadas: **CapyPanel** (Geral, Atalhos de teclado), **Hosts** (Geral,
      Conexão, Credenciais), **Impressoras** (Geral, Avisos e suprimentos, Conexão) e **SSH**
      (Geral). **Sobre**
      fica à parte, no fim da lista. As Configurações abrem em **CapyPanel > Geral**.
    - Cada página é feita de seções: um título com as configurações dele num cartão arredondado. Uma
      tabela é igual em todo lugar: uma linha fina embaixo de cada linha, divisores para arrastar e
      alargar uma coluna, as ações principais como botões embaixo, **todas as ações de uma linha no
      botão direito dela** e um clique duplo para a mais óbvia. O botão direito nos títulos das
      colunas oferece **Ajustar colunas ao conteúdo**.
    - A pesquisa procura as palavras pelo começo, e a lista de páginas fica só com as que têm alguma
      correspondência. Um menu cuja correspondência é uma das opções recebe a marca na setinha.
      Limpar a caixa põe tudo de volta.
    - A janela abre em 960 × 740 na primeira vez, ou menor numa tela pequena, como a de um notebook
      em escala de 125 %. Você pode deixá-la de qualquer tamanho: uma página maior que a janela
      rola, para baixo e para o lado. Ela abre de novo no tamanho e no lugar em que você a deixou.

??? note "Configurações para todos neste PC"

    A maioria das configurações é só sua. Algumas são as mesmas para todos que usam o CapyPanel
    neste PC, e as seções delas dizem **Todos neste PC**, com um pequeno computador, ao lado do
    título:

    - **CapyPanel > Geral > Novas versões**
    - **Hosts > Conexão**: **Perfis de conexão** (com **Hosts sem perfil usam**) e **Ferramentas
      remotas** (com **Ler outros PCs com**)

    Embaixo do título, uma linha diz "Uma mudança aqui vale para todos neste PC." Se o Windows não
    deixa a sua conta alterá-las, a linha diz "Somente leitura para você. Um administrador deste PC
    pode alterar." e os controles ficam apagados. Elas ficam na pasta compartilhada (veja [Onde o
    CapyPanel guarda os arquivos](#onde-o-capypanel-guarda-os-arquivos)), que só os
    administradores e quem a criou podem alterar.

    As listas de hosts e de impressoras compartilhadas também são de todos: as tabelas de listas
    dizem qual lista é **Compartilhada** e qual é **Pessoal**.

## CapyPanel > Geral <a id="settings-capypanel-general"></a>

| Configuração | O que faz | De início |
|---|---|---|
| **Tema** | O visual: Windows (seguir o sistema, escuro, claro), CapyPanel (escuro, claro), Graphite ou Paper | Windows, seguir o tema do sistema |
| **Linhas** | **Normais** ou **Compactas**. "Compactas tiram cerca de um quarto da altura das linhas das tabelas e aproximam as linhas do painel de detalhes, para caber mais na tela. Botões e campos mantêm o tamanho." Hosts, Impressoras, SSH e Limpeza de perfis | Normais |
| **Idioma** | English ou Português (Brasil). "O idioma do aplicativo. Muda na hora.", inclusive nas Configurações | O idioma em que o Windows aparece: Português (Brasil) para qualquer português, English para os outros |
| **Abrir ao iniciar** | O que a janela mostra ao iniciar: a **Página inicial**, **A última ferramenta usada** ou uma ferramenta pelo nome | Página inicial |
| **Ao fechar** | O que o **✕** da janela faz: **Perguntar sempre**, **Manter aberto na bandeja** ou **Sair** (veja [Primeiros passos](getting-started.pt-BR.md#fechar-o-capypanel-ou-deixa-lo-na-bandeja)) | Perguntar sempre |

??? note "Mais sobre os temas"

    "Os temas do Windows seguem a aparência e a cor do Windows; os do CapyPanel são iguais em todo
    lugar." Os temas mudam as cores. Cada um tem os seus tons das cores de aviso (âmbar, vermelho,
    verde e cinza), então os avisos e os pontos e as barras de suprimentos do Impressoras ficam
    legíveis também nos temas claros. A fonte e o tamanho dela são os mesmos em todos, e um tema
    nunca muda o que o app faz. Os temas do Windows seguem a sua cor de destaque (**Configurações >
    Personalização > Cores**), e tudo o que vem dela continua legível.

### Novas versões <a id="settings-updates"></a>

**Todos neste PC**: "Uma mudança aqui vale para todos neste PC: uma nova versão substitui o
CapyPanel para todos eles."

| Configuração | O que faz | De início |
|---|---|---|
| **Procurar nova versão** | **A cada início**, **Uma vez por dia**, **Uma vez por semana** ou **Desligado**. "Pergunta ao GitHub (api.github.com) qual é a versão mais nova do CapyPanel. Nada é baixado até você escolher Instalar. Ajuda › Procurar nova versão funciona com qualquer opção." | A cada início |

## CapyPanel > Atalhos de teclado <a id="settings-capypanel-keyboard-shortcuts"></a>

![As Configurações em CapyPanel > Atalhos de teclado: os comandos sob Arquivo, Exibir e Ajuda, cada um com a tecla dele, e Limpar e Restaurar padrão embaixo da lista](images/settings-shortcuts-dark-pt-BR.png)

Aqui está cada comando que uma tecla pode rodar, sob **Arquivo**, **Exibir**, **Ajuda**, **Hosts**,
**Impressoras** e **SSH**, na ordem em que você os encontra no app. **Tecla** mostra a tecla que
ele tem agora; a maioria dos comandos começa sem nenhuma.

1. Dê dois cliques num comando, ou escolha-o e aperte **Enter**. A tecla dele passa a dizer
   "Pressione a nova tecla…".
2. Pressione a nova tecla, com Ctrl, Alt ou Shift se quiser. O **Esc** deixa a tecla como estava.

A tecla nova vale na hora, e os menus a mostram. O **Limpar** tira a tecla do comando escolhido, e
o **Restaurar padrão** devolve a que ele tinha de início.

??? note "Mais sobre as teclas"

    - Uma tecla que outro comando já tem só muda depois de uma pergunta: o **Passar** a move, e o
      outro comando fica sem tecla.
    - F1, Esc, Ctrl+F, Tab e Ctrl+Shift+W ficam reservadas ao próprio CapyPanel, como diz a linha
      embaixo da lista: "Num terminal SSH, todas menos Ctrl+Shift+W vão para o servidor." O **Ajuda
      desta tela** mostra a F1 em cinza: "F1 fica reservada à ajuda e não pode ser alterada." Uma
      tecla que sozinha digita texto, como uma letra, um número ou o Ç, também: use-a com Ctrl ou
      Alt. Pressione uma delas e o campo fica vermelho e diz "Tecla não aceita", o motivo aparece em
      vermelho embaixo da lista, e ele continua esperando outra tecla.
    - Cada ferramenta tem linhas próprias, mesmo para um comando que outra também tem, como
      **Editar…** ou **Remover**: uma tecla dada a uma deixa a das outras como estava.
    - **Conectar** e **Abrir página web** dizem "Enter (na lista)": a tecla deles só vale na lista
      de hosts ou de impressoras.
    - A lista termina com **Terminal SSH**, embaixo de "Dentro de um terminal, todas as teclas vão
      para o servidor, menos as abaixo e as que trocam de ferramenta ou abrem as Configurações.": as
      teclas do próprio terminal (Copiar, Copiar com texto selecionado, Colar, Pesquisar, Texto
      maior e menor, Próxima aba e Aba anterior, Fechar aba), em cinza, porque "As teclas do próprio
      terminal não podem ser alteradas." (veja [Trabalhar no
      terminal](ssh/ssh.pt-BR.md#trabalhar-no-terminal)).
    - Reiniciar, Desligar, Cancelar a reinicialização pendente, Reiniciar o Spooler de Impressão,
      e fazer logoff ou desconectar alguém não estão na lista.
    - As dicas e os guias de primeiro uso dizem a tecla que o comando tem agora: uma tecla que
      você troca aparece ali na hora, e um comando sem tecla não mostra nenhuma.
    - As suas teclas são só suas, guardadas no seu arquivo de configurações. Outra pessoa neste PC
      guarda as dela.

## Hosts > Geral <a id="settings-hosts-general"></a>

| Configuração | O que faz | De início |
|---|---|---|
| **Listas de hosts** | A tabela de todas as listas, com **Nova…**, **Adicionar existente…** e **Remover** (veja [Trocar, criar e compartilhar listas](hosts/host-lists.pt-BR.md#trocar-criar-e-compartilhar-listas)) | A lista padrão e a pessoal |
| **Lista ao iniciar** | Qual lista de hosts abre com a ferramenta: **A última lista usada**, ou uma lista da tabela acima, pelo nome. "Se essa lista não abrir: a lista padrão, depois a sua lista pessoal." Uma lista tirada da tabela sai desse menu e, se era a escolhida, a escolha volta para **A última lista usada** | A última lista usada |
| **Mostrar primeiro** | O que a lista escolhida acima mostra: **Todos os hosts**, **Onde parei** ou **Um grupo escolhido ▸** com os grupos dessa lista, mesmo com outra lista aberta. "O que essa lista mostra sempre que abre." Com **A última lista usada** fica esmaecido, como **A escolha de cada lista**: "Cada lista abre na sua própria escolha. Para abrir num grupo, clique com o botão direito nele › Mostrar este grupo primeiro." | A escolha de cada lista |
| **Atualizar o status sozinho** | Verifica o status dos hosts exibidos **a cada minuto**, a cada **5**, **15** ou **30 minutos**, ou num intervalo **Personalizado…** de 1 a 120 (veja [Verificando hosts](hosts/checking.pt-BR.md#verificar-o-status-sozinho)) | Desligado |
| **Comandos rápidos > Escolher…** | "Os botões no topo do painel de detalhes de um host; os quatro primeiros também ficam no menu do botão direito. Seus, neste PC." (veja [Escolher os seus comandos rápidos](hosts/commands.pt-BR.md#escolher-os-seus-comandos-rapidos)) | Compartilhamento C$, Pasta do usuário, Gerenciamento do Computador, Enviar uma mensagem… |
| **Histórico > Manter o histórico por** | De 1 a 3650 dias. "O histórico de cada pessoa descarta as linhas mais antigas que isso. Quem pode ler a pasta da lista pode lê-lo, com os nomes das pessoas que um comando alcançou." (veja [O histórico](hosts/commands.pt-BR.md#commands-the-history)) | 90 dias |

## Hosts > Conexão <a id="settings-hosts-connecting"></a>

![Configurações > Hosts > Conexão: Perfis de conexão com a coluna Senha, e Ferramentas remotas, cada uma marcada Todos neste PC, e o Ler outros PCs com em Automático](images/settings-hosts-connecting-dark-pt-BR.png)

**Todos neste PC**: as duas seções, **Perfis de conexão** e **Ferramentas remotas**, têm a marca,
com "Uma mudança aqui vale para todos neste PC." embaixo do título.

| Configuração | O que faz | De início |
|---|---|---|
| **Perfis de conexão** | A tabela **Perfil \| Ferramenta \| Senha**, com **Adicionar…**, **Editar…**, **Excluir…** e **Restaurar originais…** (veja [Configurar os perfis de conexão](hosts/connecting.pt-BR.md#configurar-os-perfis-de-conexao)) | UltraVNC, RealVNC, Remote Desktop |
| **Hosts sem perfil usam** | "O perfil com que um host conecta quando não tem um próprio." | UltraVNC |
| **Ferramentas remotas** | A tabela **Ferramenta \| Status \| Onde**, com **Alterar caminho…** e **Baixar**: onde cada ferramenta está instalada | Encontradas sozinhas |
| **Ler outros PCs com** | Como o CapyPanel lê os dados do PC, os programas, as unidades mapeadas e os perfis de usuário de outros PCs: **Automático (recomendado)**, **WMI direto** ou **WMI pelo PowerShell** (veja [Como o CapyPanel lê outros PCs](hosts/checking.pt-BR.md#ler-os-dados-de-um-pc)) | Automático |

??? note "Mais sobre perfis e ferramentas"

    - O botão direito numa linha acrescenta **Duplicar…**, e um clique duplo edita. A coluna
      **Senha** diz "Pedida pelo" e o nome do visualizador, "Salva no CapyPanel (usuário e
      senha)" ou "Salva no CapyPanel (só a senha)".
    - **Restaurar originais…** traz de volta os perfis que vêm com o CapyPanel, e fica apagado
      enquanto não falta nenhum. Ele pergunta antes, dizendo os nomes, e acrescenta "Os perfis que
      você alterou ou criou continuam como estão." Cancelar é o botão padrão.
    - As alterações são gravadas para todos no instante em que você as faz. Onde o Windows não deixa
      você alterá-las, a linha embaixo do título diz "Somente leitura para você. Um administrador
      deste PC pode alterar."
    - O CapyPanel enche a pasta de perfis no primeiro início, com um arquivo de configurações,
      `_profiles.json`, que registra o **Hosts sem perfil usam** e quais perfis de fábrica já foram
      adicionados. Onde a pasta não pôde ser criada, a página mostra os perfis de fábrica e avisa.
    - Uma ferramenta remota diz **✓ Encontrado** quando o CapyPanel a achou sozinho, **✓ Sua
      escolha** quando um caminho foi definido aqui, ou **✗ Não encontrado** ("Instale-o ou localize
      o .exe dele."). Depois do **Alterar caminho…**, o botão direito na linha oferece **Usar o
      caminho automático**. O **Baixar** abre o site da ferramenta, só para uma que não foi
      encontrada.
    - Embaixo das duas tabelas, uma linha diz quais arquivos o CapyPanel não está usando e por quê,
      como "2 arquivos ignorados: broken.json (não pode ser lido), clinicas.json (feito por outro
      usuário)"; passe o mouse para ver os caminhos inteiros.
    - Com o **Automático**, o "em uso:" ao lado diz o jeito que ele usa neste PC.

## Hosts > Credenciais <a id="settings-hosts-credentials"></a>

![Configurações > Hosts > Credenciais: a tabela Contas, e Credenciais salvas em Senhas](images/settings-hosts-credentials-dark-pt-BR.png)

| Configuração | O que faz | De início |
|---|---|---|
| **Contas** | A tabela **Conta \| Usada para \| Guardada em**: qual conta entra em quais PCs, para os usuários logados e os comandos. "guardadas nas suas próprias configurações, nunca nas listas de hosts compartilhadas" (veja [Usar outra conta em alguns PCs](hosts/connecting.pt-BR.md#usar-outra-conta-em-alguns-pcs)) | Vazia: a sua conta do Windows em todo lugar |
| **Credenciais salvas** | Quantos logins o CapyPanel guarda e onde, como "2 guardados: 1 no Gerenciador de Credenciais, 1 temporário.", com **Gerenciar…** (veja [Esquecer uma senha salva](hosts/connecting.pt-BR.md#esquecer-uma-senha-salva)) | Nenhum guardado |

## Impressoras <a id="settings-printers"></a>

| Página | Configuração | O que faz | De início |
|---|---|---|---|
| Geral | **Listas de impressoras**, **Lista ao iniciar**, **Mostrar primeiro** | Como no Hosts (veja [Manter impressoras em listas, grupos e tags](printers/printers.pt-BR.md#manter-impressoras-em-listas-grupos-e-tags)) | Como no Hosts |
| Avisos e suprimentos | **Atualizar sozinho** | Lê todas as impressoras da lista aberta a cada **5**, **15**, **30** ou **60 minutos** (veja [Verificando impressoras](printers/checking.pt-BR.md#atualizar-as-impressoras-sozinho)) | Desligado |
| Avisos e suprimentos | **Avisos** | Uma linha por motivo (Erro da impressora, Offline, Papel atolado, Parada, Sem papel, Sem toner, Suprimento baixo), marcada para **No CapyPanel** e para **Notificação do Windows** (veja [Escolher quais problemas avisam](printers/checking.pt-BR.md#escolher-quais-problemas-avisam)) | Offline, Papel atolado, Sem toner, Erro da impressora e Suprimento baixo, nas duas |
| Avisos e suprimentos | **Nível baixo de suprimento** | Quando um suprimento conta como baixo, de 1 a 50 % | 10 % |
| Avisos e suprimentos | **Marcas das barras** | Traços nas barras de suprimento, com **Alterar…** | O traço do nível baixo |
| Avisos e suprimentos | **Coluna Toner** | Texto ou uma barra | Texto |
| Conexão | **Versão do SNMP** e **Conta SNMP** | v2c ou v3, e a conta dela (veja [Definir a conta SNMP](printers/checking.pt-BR.md#definir-a-conta-snmp)) | v2c, "public" |
| Conexão | **Conta do Doc360 MPS** | O login do portal para as impressoras cujos contadores de páginas vêm dele (veja [Contar páginas pelo Doc360 MPS](printers/checking.pt-BR.md#contar-paginas-pelo-doc360-mps)) | Não definida |

A Limpeza de perfis não tem configurações próprias: ela usa as listas e as contas do
Hosts.

## SSH > Geral <a id="settings-ssh-general"></a>

| Configuração | O que faz | De início |
|---|---|---|
| **Atualizar o status sozinho** | Verifica a porta SSH dos hosts exibidos **a cada minuto**, a cada **5**, **15** ou **30 minutos**, ou num intervalo **Personalizado…**. "Só a porta SSH, sem fazer login. Um servidor com fail2ban num modo rígido pode contar cada verificação como uma tentativa de login que falhou e bloquear este PC." (veja [Ver quais hosts respondem](ssh/ssh.pt-BR.md#ver-quais-hosts-respondem)) | Desligado |
| **Terminal > Tamanho do texto** | O texto do terminal em todas as conexões, de 8 a 20 pt. "Em todas as conexões. Ctrl+= e Ctrl+- num terminal também o mudam." | 10 pt |
| **Terminal > Histórico de rolagem** | "Linhas que cada conexão guarda acima da tela, para rolar de volta, pesquisar e salvar. Mais linhas ocupam mais memória." De 1.000 a 50.000; um menor deixa as linhas mais antigas irem embora | 10.000 linhas |
| **Janelas separadas > Abrir em** | Onde o **Conectar numa janela separada** abre o ssh.exe: **Uma janela de console**, o **Windows Terminal** quando ele está neste PC, ou **Outro programa…** (veja [Conectar numa janela separada](ssh/ssh.pt-BR.md#ssh-connect-in-a-separate-window)) | Uma janela de console |

O SSH usa as listas do Hosts, então elas são configuradas em **Hosts > Geral**.

## Sobre <a id="settings-about"></a>

**Ajuda > Sobre o CapyPanel** abre esta página, no fim da lista. Ela tem quatro cartões:

| Cartão | O que tem |
|---|---|
| **CapyPanel** | A versão (clique nela para copiá-la com o commit), os direitos autorais e a licença, links para a documentação, o código-fonte e a [página de segurança](security.pt-BR.md), uma linha **Build**, e os botões **Procurar nova versão**, **Relatar um problema** e **Abrir pasta de logs** |
| **Créditos** | Quem fez o CapyPanel e os ícones que ele usa |
| **Licenças** | Cada biblioteca que vem com o CapyPanel, com a licença dela; **Ler licença** abre o texto que vem com o app |
| **Pastas** | Onde o CapyPanel guarda tudo, com um botão **Abrir pasta** |

??? note "Os cartões Licenças e Pastas por inteiro"

    **Licenças** é a tabela **Software | Versão | Licença | Aviso**: CapyPanel (GPL-3.0), Qt e Qt
    for Python (LGPL-3.0), Python (PSF License), cryptography (BSD-3-Clause, e a licença do OpenSSL,
    Apache-2.0, no mesmo aviso, porque o build dela para Windows leva o OpenSSL), cffi (MIT-0) e
    pycparser (BSD-3-Clause), de que a cryptography precisa, pywin32 (BSD-3-Clause), pelo qual o
    CapyPanel lê outros PCs, truststore (MIT), que faz o Windows conferir o certificado do GitHub,
    pyte (LGPL-3.0), sobre o qual o terminal SSH é construído, ConPTY (MIT), o motor de console do
    Windows Terminal, em que o terminal SSH roda antes do Windows 11, e Tabler Icons (MIT). O **Ler
    licença** também funciona num clique duplo ou no botão direito da linha, e o **Abrir pasta**
    abre a pasta em que todas vêm. O
    "Software livre sob a GPL-3.0, sem garantia: veja Licenças." do cartão CapyPanel rola até elas.

    **Pastas** é a versão curta da seção abaixo:

    | Pasta | O que ela guarda |
    |---|---|
    | **Compartilhada** | "Para todos neste PC: perfis de conexão, ferramentas remotas e as listas compartilhadas em “lists”, uma pasta para cada tipo de lista." |
    | **Pessoal** | "Só para você e os administradores: suas configurações e suas listas em “lists”, uma pasta para cada tipo de lista." |
    | **Logs** | "Um por usuário, com o nome da conta." |

    No modo portátil ela acrescenta "Modo portátil: tudo fica na própria pasta do aplicativo."

## Onde o CapyPanel guarda os arquivos <a id="settings-where-capypanel-keeps-its-files"></a>

Tudo de todos os usuários de um PC fica numa só pasta, `C:\ProgramData\CapyPanel`, com uma pasta
privada por usuário:

| O quê | Onde |
|---|---|
| Listas compartilhadas com todos no PC, uma pasta por tipo | `lists\hosts\`, `lists\printers\` |
| Perfis de conexão, seus arquivos de configurações, e qual deles os hosts usam sem um próprio | `profiles\` |
| Definições de visualizadores adicionadas pela sua empresa, onde cada visualizador está instalado, como os outros PCs são lidos, e de quanto em quanto tempo procurar nova versão | `tools\` |
| Suas configurações, entre elas as suas contas para outros PCs | `users\<você@DOMÍNIO>\` |
| Suas próprias listas, uma pasta por tipo | `users\<você@DOMÍNIO>\lists\hosts\`, `…\lists\printers\` |
| Os dados do PC de uma lista de hosts | Ao lado da lista, com o nome dela e `.facts` (`Clinic.facts` ao lado de `Clinic.json`); em `users\<você@DOMÍNIO>\facts\` enquanto você não pode gravar na pasta da lista |
| O histórico de uma lista de hosts, um arquivo por usuário | Ao lado da lista, numa pasta com o nome dela e `.history` (`Clinic.history\<você@DOMÍNIO>.history`); em `users\<você@DOMÍNIO>\history\` enquanto você não pode gravar na pasta da lista |
| Logs, um arquivo por usuário | `logs\<você@DOMÍNIO>.log` |
| Todo perfil de usuário que você excluiu, ou tentou excluir | `logs\<você@DOMÍNIO>.user-profiles.log` |
| Definições de visualizadores embutidas e os perfis iniciais | Dentro do app |

Enquanto uma atualização roda, os arquivos de trabalho dela ficam em
`%LOCALAPPDATA%\CapyPanel\update`, e são apagados assim que a versão nova está rodando (veja
[Atualizar o CapyPanel](download.pt-BR.md#atualizar-o-capypanel)).

??? note "Quem pode ler o quê"

    - **Sua pasta é privada:** só você, os administradores e o próprio Windows podem abri-la. O
      CapyPanel se recusa a usar uma pasta que outra pessoa criou antes em seu nome.
    - **Arquivos compartilhados precisam vir de alguém confiável.** Qualquer usuário pode criar
      arquivos no ProgramData, então o CapyPanel ignora um arquivo compartilhado (uma lista, um
      perfil, uma definição de visualizador da empresa) criado por outro usuário que não seja
      administrador, e registra isso no log.
    - **Os logs nunca contêm senhas.** Eles registram qual visualizador abriu para qual endereço, o
      resultado de cada verificação de login e, a cada início, o jeito como o CapyPanel lê outros
      PCs. O log de perfis de usuário guarda, para cada exclusão, quando, em qual PC, de quem era o
      perfil e como terminou. A pasta `logs` herda as permissões da pasta acima dela, então todo
      usuário do PC pode ler os logs de todos (veja [Segurança](security.pt-BR.md#security-files)).
    - **O arquivo .facts não tem nome de ninguém nem erros.** Para cada host: o endereço de onde
      os dados foram lidos, o espaço livre e o total em C:, a última reinicialização, Windows,
      modelo, número de série, BIOS e memória, cada um com a hora em que foi lido; o endereço MAC
      e a sub-rede da placa de rede; o nome que o PC deu quando perguntado, e qualquer segundo
      nome confirmado com **É o mesmo PC**; e quando o CapyPanel excluiu perfis nele pela última
      vez. Uma lista em cuja pasta você não pode gravar, como uma compartilhada, guarda as suas
      leituras na sua própria pasta, e elas vão para o lado da lista quando você puder.
    - **O histórico tem nomes de pessoas.** Cada linha guarda a conta do Windows que rodou um
      comando, a conta usada no PC e as pessoas que um comando alcançou; nunca uma senha nem as
      palavras de uma mensagem. Quem pode ler a pasta da lista pode lê-lo, e as linhas mais antigas
      que o **Manter o histórico por** são descartadas.
    - O CapyPanel cria essas pastas no primeiro início. Listas de uma versão anterior são copiadas
      para dentro delas uma vez, sozinhas: os arquivos `hosts.json` de antes da 0.19 e as listas que
      a 0.19 guardava direto em `lists\`. Os arquivos antigos ficam onde estão, para uma versão mais
      antiga ainda rodar.

### Modo portátil <a id="settings-portable-mode"></a>

Um arquivo vazio chamado `capypanel.portable` ao lado do app guarda tudo (configurações, listas,
logs) numa pasta `userdata` ao lado dele, para rodar de um pendrive ou de uma pasta compartilhada.
Quando você roda pelo código-fonte, "ao lado do app" significa a pasta do repositório.

No primeiro início de uma cópia portátil, o guia do Início termina com mais um cartão, **Uma cópia
portátil**: o que ela guarda na `userdata`, que as senhas salvas ficam no Gerenciador de
Credenciais do Windows daquele PC, e que listas e configurações de outra cópia não são trazidas.
O **Abrir a pasta userdata** abre a pasta. Para usar uma lista de outra cópia, abra-a com o
**Abrir lista…** embaixo do nome da lista, no topo do painel de grupos.

![O cartão Uma cópia portátil no fim do guia do Início, com Abrir a pasta userdata](images/guide-portable-dark-pt-BR.png)

## Mensagens que você pode ver <a id="settings-messages-you-may-see"></a>

| Mensagem | O que significa | O que fazer |
|---|---|---|
| <a id="settings-read-only"></a>"Somente leitura para você. Um administrador deste PC pode alterar." | As configurações dessa seção são as mesmas para todos neste PC, e o Windows não deixa a sua conta alterá-las | Peça a um administrador do PC para alterá-las |
| <a id="settings-files-skipped"></a>"2 arquivos ignorados: broken.json (não pode ser lido), clinicas.json (feito por outro usuário)" | Embaixo da tabela de perfis ou de ferramentas: arquivos na pasta compartilhada que o CapyPanel não está usando. Passe o mouse para ver os caminhos inteiros | Corrija ou remova um arquivo que não pode ser lido. Um arquivo feito por outro usuário que não é administrador é ignorado de propósito: peça a um administrador para colocá-lo lá |
| <a id="settings-updates-not-saved"></a>"Não foi possível salvar de quanto em quanto tempo procurar: …" | O Windows recusou gravar a configuração de Novas versões, que vale para todos neste PC. O motivo vem depois dos dois-pontos | Resolva o que o motivo diz, ou peça a um administrador para alterá-la |
