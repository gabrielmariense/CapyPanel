# Segurança

Esta página é para a equipe de segurança que decide se o CapyPanel pode entrar. Ela lista cada
porta que o CapyPanel usa e para quê, cada função do Windows que ele chama em outro PC, cada
arquivo que ele grava, o que ele guarda no Gerenciador de Credenciais do Windows, como chegam as
atualizações e o que ele nunca faz. Cada "nunca" cita o teste ou o código que o garante, para você
conferir no [código-fonte](https://github.com/gabrielmariense/CapyPanel).

Ela descreve o CapyPanel 0.32.1 e é conferida a cada versão. Ela cobre o que o próprio CapyPanel
faz: os visualizadores que ele abre (UltraVNC, RealVNC, Área de Trabalho Remota, o ssh.exe do
Windows) são programas à parte.

## Em resumo <a id="security-in-short"></a>

- O CapyPanel roda no PC do próprio administrador. Ele não escuta em nenhuma porta de rede, e não
  instala nem roda nada nos PCs que gerencia: ele chama as funções remotas do próprio Windows, como
  as ferramentas do Windows fazem.
- Ele usa a conta do Windows do administrador, ou outra conta que o administrador digita para
  aqueles PCs.
- Ele não envia dados de uso. Ele fala com o GitHub para as atualizações e, só se você acrescentar
  uma conta para isso, com o Doc360 MPS. Todo o resto com que ele fala está nas suas listas.
- As senhas ficam no Gerenciador de Credenciais do Windows: a de um login só quando **Lembrar
  neste computador** está marcado, as contas de impressora digitadas nas Configurações sempre.
  Nenhum arquivo do CapyPanel guarda senha.

## Rede <a id="security-network"></a>

Tudo sai do PC do administrador. Nada escuta: os únicos servidores são dois pipes nomeados locais,
um para uma segunda abertura achar a primeira, e um que entrega a senha ao RealVNC Viewer (veja
[Contas e senhas](#security-accounts-and-passwords)).

| O quê | Protocolo e porta | Quando |
|---|---|---|
| Resolução de nome | O resolvedor do Windows | Cada verificação de um host dado pelo nome |
| Ping | Eco ICMP, IPv4 | Status, e antes de cada leitura dos usuários logados ou dos dados de um PC; depois de uma reinicialização pelo CapyPanel, quando o PC para de responder e quando responde de novo |
| Batida de status | Conexão TCP, depois fechada sem dados, nas portas 445, 22 e na de cada ferramenta de conexão (3389 com as ferramentas embutidas). Nunca numa porta VNC: o UltraVNC pode contar uma batida como login com falha | Como o Ping |
| Verificação de alcance | Conexão TCP na 445, depois fechada | Antes de cada leitura ou comando num PC; a cada 15 segundos depois de um Despertar (por até 5 minutos) ou de uma reinicialização (até 20 minutos), até o PC responder |
| Sessões, energia, serviços, impressoras, Última reinicialização | RPC do Windows, pelos pipes nomeados do SMB na 445 | Usuários logados, comandos, dados do PC |
| WMI | DCOM: 135, depois uma porta que o Windows escolhe. O WMI usado direto pede packet privacy (criptografado); pelo PowerShell, o Windows escolhe o nível | Dados do PC, programas instalados, serviços, unidades mapeadas, Limpeza de perfis |
| O compartilhamento administrativo C$ | SMB, 445 | Livre em C:, tamanhos e exclusões de pastas da Limpeza de perfis |
| Verificação de mesmo PC | TCP 445: uma negociação SMB2, depois um session setup com uma mensagem de negociação NTLM, e o CapyPanel lê o nome no desafio. Nunca uma autenticação, então não há logon. Senão, UDP 137, uma consulta de status de nó NetBIOS | A janela de vários hosts, antes de ler quem está conectado |
| ARP | A tabela ARP do Windows, senão uma requisição ARP do Windows | Status de um PC numa das sub-redes do próprio PC do administrador |
| Despertar | UDP 9, um pacote mágico para 255.255.255.255, e para o broadcast direcionado da sub-rede quando a sub-rede é conhecida | **Despertar**, sem pergunta antes |
| SNMP | UDP 161, v2c (comunidade em texto aberto, `public` de início) ou v3 (assinado quando a conta tem um protocolo de autenticação, criptografado com AES-128 quando tem um protocolo de privacidade) | O Atualizar das Impressoras |
| Doc360 MPS | HTTPS para `mps.doc360.com.br` | O Atualizar das Impressoras, uma vez, quando uma impressora sendo atualizada tira as contagens de páginas do Doc360. Ele baixa a exportação de contagens da conta |
| Verificação de atualização | HTTPS GET para `api.github.com` | A cada início (e uma vez por dia enquanto o CapyPanel fica aberto), uma vez por dia, uma vez por semana, ou **Desligado**, como diz **Configurações > CapyPanel > Geral > Novas versões > Procurar nova versão** |
| Download de atualização | HTTPS só dos servidores do GitHub | Só depois de **Instalar e reiniciar** |
| Tipos de login do VNC | TCP na porta VNC: lê a saudação do servidor, responde com a própria versão, lê a lista de tipos de login e fecha, sem fazer login | Conectar com um perfil UltraVNC que salva usuário e senha, uma vez por servidor enquanto o CapyPanel está aberto |
| Status do SSH | Conexão TCP na porta SSH | O Atualizar da ferramenta SSH |

- O Windows decide quais portas as chamadas RPC e o WMI usam além da 135 e da 445, e se um logon
  passa por Kerberos ou NTLM. O CapyPanel não define nenhum dos dois.
- O **Atualizar** entra em cada PC online que tem uma conta que o CapyPanel pode usar sem
  perguntar, para o **Livre em C:** e a **Última reinicialização**.
  Aquele PC registra um logon de rede daquela conta a cada vez. O **Atualizar o status sozinho**
  não entra.
- A página web de uma impressora e o **Relatar um problema** abrem no seu navegador. O CapyPanel
  não envia nada por conta própria.
- Quando o WMI não pode ser usado direto do PC do administrador, o CapyPanel abre o
  powershell.exe nesse mesmo PC para ler pelo WMI, ainda por DCOM. O **Configurações > Hosts >
  Conexão > Ler outros PCs com** escolhe entre **Automático (recomendado)**, **WMI direto** e
  **WMI pelo PowerShell** (`test_auto_falls_back_to_powershell_only_when_wmi_cant_be_used_here`,
  em `tests/core/remote/test_wmi.py`).
- Não usados em lugar nenhum: o serviço Registro Remoto, o WinRM ou a comunicação remota do
  PowerShell, o PsExec, o Win32_Process, tarefas agendadas.

## Em outro PC <a id="security-on-another-pc"></a>

Nada é instalado, copiado ou rodado lá (`test_nothing_runs_a_program_on_the_pc`, em
`tests/core/hosts/test_commands.py`). A maior parte disto precisa de uma conta de administrador
naquele PC; o Windows decide qual.

O que o CapyPanel lê:

- **Quem está conectado:** `WTSEnumerateSessions` e `WTSQuerySessionInformation`.
- **Dados do PC:** as classes Win32_ComputerSystem, Win32_BIOS, Win32_OperatingSystem e
  Win32_NetworkAdapterConfiguration do WMI; a versão do Windows no registro, pelo StdRegProv do
  WMI; o `NetStatisticsGet` para a **Última reinicialização**; o `GetDiskFreeSpaceEx` no C$ para o
  **Livre em C:**.
- **Programas instalados:** as chaves Uninstall, pelo StdRegProv, nunca o Win32_Product, que faz
  o Windows verificar cada programa que ele lista (`src/capypanel/core/remote/inventory.py`).
- **Serviços:** o Win32_Service do WMI. **Impressoras:** `EnumPrinters`. **Unidades mapeadas:**
  as chaves de cada pessoa conectada, pelo StdRegProv.
- **Perfis:** o Win32_UserProfile e o Win32_UserAccount do WMI, a chave ProfileList, os tamanhos
  das pastas pelo C$, e o `LookupAccountSid` para dar nome ao dono de uma pasta.

O que o CapyPanel muda, só quando alguém roda o comando. Os arriscados perguntam antes:

| Comando | Função do Windows |
|---|---|
| Fazer logoff, Desconectar, uma mensagem | `WTSLogoffSession`, `WTSDisconnectSession`, `WTSSendMessage` |
| Reiniciar, Desligar, cancelar a reinicialização pendente | `InitiateSystemShutdownEx`, `AbortSystemShutdown` |
| Reiniciar um serviço, iniciar um parado | O Gerenciador de Controle de Serviços: parar e iniciar. O Reiniciar um serviço também para e inicia os serviços que dependem dele. Um serviço desativado nunca é parado (`test_a_disabled_service_is_never_stopped`, em `tests/core/remote/test_services.py`) |
| Reiniciar o Spooler de Impressão | O Gerenciador de Controle de Serviços: parar e iniciar só o Spooler de Impressão |
| Limpar fila | `SetPrinter` com purge: exclui os documentos esperando naquela impressora |
| Excluir um perfil de usuário | O `Win32_UserProfile.Delete` do WMI, o `DeleteKey` do StdRegProv nas entradas ProfileList e ProfileGuid do perfil, e a pasta que sobrou em `C$\Users`. Ele nunca segue um link (`test_a_folder_that_is_a_link_itself_is_never_removed`, em `tests/core/remote/test_user_profiles.py`) |

As pastas e os consoles abrem no PC do administrador, apontados para aquele PC: o Explorador de
Arquivos no C$ dele ou numa pasta, o Gerenciamento do Computador, os Serviços e o Visualizador de
Eventos.

O [histórico](hosts/commands.pt-BR.md#commands-the-history) guarda uma linha para cada comando que
muda outro PC, mas o **Limpar fila** ainda não é registrado.

## Contas e senhas <a id="security-accounts-and-passwords"></a>

- **A própria conta do Windows do administrador** é usada por padrão.
- **Outra conta** é um logon só de rede (`LOGON32_LOGON_NEW_CREDENTIALS`): só as chamadas a outros
  PCs a usam, e cada PC confere a senha, não o PC do administrador
  (`test_another_account_only_changes_the_network_identity`, em
  `tests/core/remote/test_sessions.py`).
- **Uma senha digitada** fica na memória até o CapyPanel fechar, a não ser que **Lembrar neste
  computador** esteja marcado, e toda janela de login começa com ele desmarcado
  (`test_every_login_window_has_remember_unticked`, em `tests/ui/test_saved_passwords.py`).
- **Uma conta nova é tentada num PC de cada vez** até um aceitá-la. Depois que um PC a recusa, os
  outros PCs não são tentados (`test_a_rejected_typed_account_is_never_tried_on_the_other_hosts`,
  em `tests/ui/test_refresh.py`).
- **Como um visualizador recebe uma senha salva:**
    - RealVNC Viewer: por um pipe nomeado que só a conta do Windows do administrador pode abrir,
      lido uma vez, nunca no disco nem na linha de comando
      (`test_a_password_file_comes_through_a_pipe_never_the_command_line`, em
      `tests/core/tools/test_connect.py`).
    - UltraVNC Viewer: na linha de comando dele, o único jeito que o UltraVNC aceita. Programas de
      segurança costumam registrar linhas de comando, e outros administradores do PC podem vê-las.
      O perfil UltraVNC com que uma instalação nova começa deixa a senha para a janela do próprio
      visualizador; um perfil num PC de antes da 0.31.1 mantém o que tinha, então ainda pode
      salvá-la. A janela do perfil avisa antes de você salvar uma (veja
      [Conectando](hosts/connecting.pt-BR.md)).
    - Área de Trabalho Remota: o CapyPanel não passa senha nenhuma.
- **Um visualizador abre com uma lista de argumentos**, nunca uma linha de texto de shell: um
  endereço como `pc1 & calc.exe` continua um argumento só, inofensivo
  (`test_an_address_is_one_argument_never_split_into_more`, em
  `tests/core/tools/test_definitions.py`).
- **O SSH** usa o ssh.exe do próprio Windows, que pede as senhas ele mesmo. Um endereço ou login
  que o ssh.exe poderia tomar como opção, como `-oProxyCommand=…` (CVE-2023-51385), ou com um
  caractere que o ssh.exe 9.5 recusa, é recusado antes de qualquer coisa abrir
  (`test_an_address_ssh_exe_would_misread_is_refused`,
  `test_an_address_with_a_character_ssh_exe_9_5_refuses_is_refused`, em
  `tests/core/test_ssh_launch.py`).
- O arquivo de configurações do visualizador de um perfil é copiado para
  `%TEMP%\capypanel-*.vnc` com a senha apagada, e excluído depois de 60 segundos.
- Uma senha para outros PCs vai só para eles, pelo logon do próprio Windows. Os segredos do SNMP
  vão só para o endereço da impressora, e o login do Doc360 só para o Doc360 MPS.

O Gerenciador de Credenciais do Windows guarda os logins que o **Lembrar neste computador**
mantém, e as contas de impressora digitadas em **Configurações > Impressoras > Conexão**, que
sempre vão para lá. São credenciais genéricas do usuário do Windows, só neste PC (elas não
acompanham o usuário em outros PCs):

| Nome | Guarda |
|---|---|
| `CapyPanel/account/<usuário>` | A senha de uma conta para outros PCs |
| `CapyPanel/profile/<id>` | O login de visualizador de um perfil de conexão |
| `CapyPanel/printers/snmp-community` | A comunidade SNMP v2c |
| `CapyPanel/printers/snmp-v3` | As senhas e os protocolos do usuário SNMP v3 |
| `CapyPanel/printers/doc360` | O login do Doc360 MPS |

## Arquivos <a id="security-files"></a>

Tudo fica em `C:\ProgramData\CapyPanel`, ou em `userdata` ao lado do aplicativo no
[modo portátil](settings-and-files.pt-BR.md#settings-portable-mode). A lista completa está em
[Onde o CapyPanel guarda os arquivos](settings-and-files.pt-BR.md#settings-where-capypanel-keeps-its-files).

| Onde | Guarda | Quem pode ler |
|---|---|---|
| `users\<você@DOMÍNIO>\` | As suas configurações, que conta vai com que hosts (sem senha), as suas próprias listas; em `facts\` e `history\`, os dados do PC e o histórico de uma lista cuja pasta você não pode gravar, e `history\no list.history` para comandos rodados sem lista aberta | Você, os administradores e o Windows. O CapyPanel recusa uma pasta que outra pessoa criou no seu nome (`test_a_user_folder_made_by_someone_else_is_refused`, em `tests/core/test_settings.py`) |
| `lists\`, `profiles\`, `tools\` | Listas compartilhadas, perfis de conexão, onde cada visualizador está instalado, como os outros PCs são lidos, a configuração de atualizações | Todos no PC. Só quem criou e os administradores podem mudar um arquivo, e um arquivo criado por outro usuário que não é administrador é ignorado |
| Uma lista, onde quer que você a guarde | Hosts: nome, endereço, grupo, tags, notas, porta e login SSH, endereço MAC. Impressoras: também marca, modelo, nº de série, patrimônio e de onde vêm as contagens de páginas. O Atualizar preenche marca, modelo ou nº de série vazios com o que a impressora informa, marca esses campos e os mantém em dia; valores digitados ficam | Quem pode ler a pasta da lista |
| `<Lista>.facts` ao lado da lista | Os dados do PC de cada host, o endereço MAC e a sub-rede, o nome que o PC deu, e quando perfis foram excluídos ali pela última vez. Nenhum nome de pessoa | Quem pode ler a pasta da lista |
| `<Lista>.history\` ao lado da lista | Um arquivo por administrador: a hora de cada comando, o PC, o endereço, o resultado, a conta do Windows do administrador, a conta usada no PC, as pessoas que um comando alcançou, o prazo de uma reinicialização ou desligamento, o nome do serviço, o motivo e o texto de erro do Windows, e um id da execução. Nunca uma senha nem as palavras de uma mensagem. Linhas com mais de 90 dias são descartadas (1 a 3650) | Quem pode ler a pasta da lista |
| `logs\` | O log de cada administrador e o log da Limpeza de perfis dele: de quem foi o perfil excluído, o SID e o caminho dele, e os valores de registro excluídos junto. Nenhuma senha | Todos os usuários daquele PC: a pasta herda as permissões da pasta acima dela |
| `%LOCALAPPDATA%\CapyPanel\update\` | O download de uma atualização e a cópia antiga, excluídos quando a nova versão roda | Você |

O CapyPanel não grava nada no registro do PC do administrador, e nada abre junto com o Windows.

## Atualizações <a id="security-updates"></a>

- **A verificação** é uma requisição HTTPS ao `api.github.com` pela versão mais nova, sem enviar
  mais nada. Uma configuração vale para o PC inteiro; um arquivo dessa configuração criado por
  outro usuário que não é administrador é ignorado. Uma cópia rodando do código-fonte nunca
  verifica por conta própria.
- **O Windows confere o certificado do GitHub**, com o nome do servidor, como o Edge faz, então as
  autoridades certificadoras da empresa também valem
  (`test_github_s_certificate_is_checked_by_windows_with_the_host_name`, em
  `tests/core/test_updates.py`).
- **O download** só começa quando você clica em **Instalar e reiniciar**. Ele vem por HTTPS só dos
  servidores do GitHub, e o SHA-256 dele precisa bater com o arquivo `.sha256` da mesma versão. A
  nova versão se testa antes de substituir a antiga, que volta se o teste falhar.
- **As versões ainda não têm assinatura de código** (veja a [política de assinatura de
  código](code-signing.pt-BR.md)). O SHA-256 vem da mesma versão, então prova que o arquivo chegou
  inteiro, não quem o gerou. O CapyPanel não confere assinatura.
- **Qualquer pessoa cuja conta pode gravar na pasta do aplicativo pode atualizá-lo**, sem direitos
  de administrador: não há instalador nem serviço.

## O que o CapyPanel nunca faz <a id="security-never"></a>

| Nunca | Garantido por |
|---|---|
| Instala ou roda um programa em outro PC | `test_nothing_runs_a_program_on_the_pc` (`tests/core/hosts/test_commands.py`) |
| Envia dados de uso | O código: só `src/capypanel/core/updates.py` (GitHub) e `src/capypanel/core/printers/doc360.py` (Doc360 MPS) fazem requisições web |
| Altera algo numa impressora pelo SNMP | `test_the_client_can_only_build_read_requests` (`tests/core/printers/test_snmp.py`) |
| Faz logon num PC para conferir o nome dele | `test_the_name_is_read_over_file_sharing_without_any_account` (`tests/core/remote/test_identity.py`) |
| Bate numa porta VNC para o status | `test_status_never_connects_to_a_vnc_port` (`tests/ui/test_refresh.py`), `test_the_tools_ports_join_the_usual_ones_but_never_a_vnc_port` (`tests/core/remote/test_checks.py`) |
| Envia uma senha do Windows a um servidor que quer uma senha VNC | `test_a_windows_password_is_never_sent_to_a_server_that_wants_a_vnc_password` (`tests/ui/test_connect.py`) |
| Guarda uma senha num arquivo do CapyPanel | `test_passwords_are_kept_in_memory_only_unless_remember_is_ticked` (`tests/ui/test_saved_passwords.py`), `test_settings_keeps_the_community_in_the_vault_only` (`tests/ui/test_printer_status.py`), `test_settings_keeps_the_doc360_account_in_the_vault_only` (`tests/ui/test_printer_doc360.py`), `test_links_never_go_in_the_shared_list` (`tests/ui/test_accounts.py`); para as contas nas suas configurações, o código (`src/capypanel/core/hosts/accounts.py`, `dump`) |
| Grava uma senha ou as palavras de uma mensagem num log | `test_the_password_never_reaches_the_log` (`tests/core/tools/test_connect.py`), `test_redacted_hides_the_password_everywhere` (`tests/core/tools/test_definitions.py`), `test_the_log_has_no_secrets` (`tests/core/printers/test_doc360.py`), `test_each_power_command_leaves_a_log_line_with_the_host_but_never_the_message` (`tests/core/remote/test_power.py`) |
| Grava as palavras de uma mensagem no histórico | `test_commands_that_change_a_pc_leave_a_line_the_history_window_shows` (`tests/ui/test_history.py`), `test_one_message_reaches_everyone_at_their_screen_with_each_pcs_result` (`tests/ui/test_several_hosts.py`) |
| Põe uma senha na linha de comando do PowerShell ou do RealVNC Viewer | `test_the_host_and_password_go_in_through_standard_input` (`tests/core/remote/test_inventory.py`), `test_a_password_file_comes_through_a_pipe_never_the_command_line` (`tests/core/tools/test_connect.py`). O UltraVNC Viewer é a exceção (veja [Contas e senhas](#security-accounts-and-passwords)) |
| Pede uma senha durante um Atualizar de status | `test_a_host_whose_password_isnt_known_is_never_asked_for_by_a_status_refresh` (`tests/ui/test_fact_refresh.py`) |
| Grava por cima das mudanças de outra pessoa numa lista | `test_save_refuses_when_someone_else_changed_the_file` (`tests/core/hosts/test_listfile.py`) |
| Usa um arquivo compartilhado criado por outro usuário que não é administrador | `test_a_shared_list_made_by_another_user_is_untrusted` (`tests/core/hosts/test_locations.py`), `test_a_paths_file_another_user_made_is_ignored` (`tests/core/tools/test_catalog.py`), `test_files_another_user_made_are_ignored` (`tests/core/tools/test_profile_store.py`) |
| Baixa uma atualização de fora do GitHub, ou uma cujo SHA-256 não bate | `test_downloads_come_only_from_github_and_stop_when_asked`, `test_the_downloaded_zip_is_checked_against_its_sha256` (`tests/core/test_updates.py`) |
| Lê o Win32_Product | O código: `src/capypanel/core/remote/inventory.py` |
| Põe o seu nome de usuário ou o nome do computador num relato de problema | `test_a_problem_report_carries_no_user_or_computer_name` (`tests/ui/test_about.py`) |
| Para um serviço desativado | `test_a_disabled_service_is_never_stopped` (`tests/core/remote/test_services.py`) |
| Passa um endereço ou login SSH que o ssh.exe leria como opção | `test_an_address_ssh_exe_would_misread_is_refused`, `test_a_login_or_port_ssh_exe_would_misread_is_refused` (`tests/core/test_ssh_launch.py`) |
| Grava no log o que você digita num terminal SSH | `test_typed_pasted_and_shown_text_never_reaches_the_log` (`tests/ui/test_ssh_terminal.py`) |
| Divide um endereço em mais de um argumento do visualizador | `test_an_address_is_one_argument_never_split_into_more` (`tests/core/tools/test_definitions.py`) |
| Procura um visualizador na pasta atual: nem um registro de instalação sem pasta nem a busca no PATH do Windows podem apontar para lá | `test_an_uninstall_command_without_a_folder_never_means_the_current_one` (`tests/core/tools/test_detect.py`) |

## Não medido <a id="security-not-measured"></a>

- Quantos logons de rede um Atualizar faz em cada PC.
- Se o UltraVNC conta a leitura dos tipos de login como senha errada. Até a 1.6.1 ele conta toda
  conexão que não faz login, e essa leitura é uma, uma vez por servidor enquanto o CapyPanel está
  aberto.
- Quais portas as chamadas RPC do Windows usam, e se um logon passa por Kerberos ou NTLM: o
  Windows decide.
- Quais funções do Windows precisam de uma conta de administrador: o Windows decide, e o CapyPanel
  não tem um teste para cada uma.
- O SNMP v3 ainda não foi testado numa impressora de verdade.

## Novo na 0.32.1 <a id="security-new-in-0-32-1"></a>

- Antes de ler os usuários logados ou os dados do PC de um PC, o CapyPanel verifica o status dele
  (o Ping e a batida de status). Depois de uma reinicialização pelo CapyPanel, ele verifica de novo
  quando o PC para de responder e quando responde de novo.
- O CapyPanel lê só as definições de visualizador que vêm com ele. Um `.json` em
  `ProgramData\CapyPanel\tools` não é mais lido, e nada o apaga; o `_paths.json` e o
  `_reads.json` dali continuam valendo, cada um só quando um administrador o criou.
- O CapyPanel não copia mais, ao iniciar, arquivos de versões anteriores à 0.26.0.

## Novo na 0.32 <a id="security-new-in-0-32"></a>

- Cada **Atualizar** que você roda entra em cada PC online que tem uma conta que o CapyPanel pode
  usar sem perguntar, para o **Livre em C:** e a **Última reinicialização**. O **Atualizar o
  status sozinho** não entra.
- Os dados do PC também leem a placa de rede (Win32_NetworkAdapterConfiguration).
- O CapyPanel lê a lista de serviços de cada PC (o Win32_Service do WMI) e pode reiniciar ou
  iniciar qualquer um deles, com os serviços que dependem dele. A 0.31.1 só podia reiniciar o
  Spooler de Impressão.
- O arquivo `.facts` e a pasta `.history` ao lado de cada lista de hosts.
- Os pacotes do **Despertar**, a leitura ARP durante o status, e a verificação de mesmo PC antes
  de um comando em vários hosts.
- O Atualizar das Impressoras grava a marca, o modelo e o nº de série na lista de impressoras.
