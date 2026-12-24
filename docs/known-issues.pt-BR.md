# Problemas conhecidos

Esta página lista o que o CapyPanel sabidamente faz errado hoje, pelo que você vê, e o que ele não
faz de propósito, com o motivo.

Ela descreve o CapyPanel 0.33.0 e é conferida a cada versão. Um problema sai da página quando a
correção dele sai, e as Novidades dizem isso. Só entram problemas que alguém mediu ou relatou,
então um problema que não está aqui pode só não ter sido encontrado ainda: por favor,
[relate-o](getting-started.pt-BR.md#start-get-help-or-report-a-problem). Um aparelho configurado
errado num lugar não é um problema do CapyPanel e não entra aqui.

## Algo está errado <a id="issues-somethings-wrong"></a>

### O Windows diz que o editor é desconhecido <a id="issues-windows-says-the-publisher-is-unknown"></a>

Na primeira vez que você roda o CapyPanel, o SmartScreen do Windows pode dizer que protegeu o
computador e que o editor é desconhecido. As versões do CapyPanel ainda não são assinadas: o
CapyPanel está pedindo assinatura de código gratuita, como diz a
[Política de assinatura de código](code-signing.pt-BR.md). Até lá, clique em **Mais informações**
e depois em **Executar assim mesmo**, e
[confira o SHA-256 do download](download.pt-BR.md#download-get-capypanel) para saber que o zip é o
que o GitHub gerou. Desde a 0.26.0; aberto até o pedido de assinatura ser aceito.

### Um servidor UltraVNC recusa o seu PC <a id="issues-an-ultravnc-server-refuses-your-pc"></a>

Servidores UltraVNC até a 1.6.1 recusam um PC depois de seis conexões que não fazem login, dizendo
que a conexão foi rejeitada depois de tentativas demais. O UltraVNC corrigiu isso a partir da
1.8.2.6. Desde a 0.30.0 as verificações do próprio CapyPanel não fazem mais essas conexões, mas um
servidor ainda pode recusar o seu. O bloqueio sai na primeira conexão que faz login depois de um
minuto sem tentativas: espere um minuto e abra o host uma vez pelo próprio UltraVNC Viewer, ou
reinicie o serviço do UltraVNC nele. Veja
[Conectando](hosts/connecting.pt-BR.md#connecting-connect-to-a-host).

### O Despertar não liga um PC que foi desligado <a id="issues-wake-doesnt-turn-on-a-pc-that-was-shut-down"></a>

O **Despertar** envia o pacote mágico, mas o Windows só desperta da suspensão e da hibernação. De
um desligamento completo, que é o que o **Desligar** faz, um PC só desperta se o firmware dele
mantiver a placa de rede ligada: o Wake on LAN ligado na BIOS dele e, em alguns PCs, uma opção de
sono profundo desligada. Um PC em outra sub-rede só desperta se os roteadores no caminho
repassarem o sinal. Nada está planejado no CapyPanel para isso, e o Despertar ainda não foi
conferido num PC de verdade. Veja [Despertar um PC](hosts/commands.pt-BR.md#commands-wake-a-pc).
Desde a 0.32.0.

### O Desligar diz "Não: outra sub-rede" quando não sabe <a id="issues-shut-down-says-no-another-subnet-when-it-cant-tell"></a>

Quando você desliga vários hosts, a coluna **Despertar depois** pode dizer **Não: outra sub-rede**
para um host listado pelo nome cujo único MAC veio de uma lista importada. O CapyPanel não sabe a
sub-rede desse host, então não tem como saber de verdade, e o PC pode despertar. A correção é uma
terceira resposta que diz que ele não sabe; ela espera o Despertar ser conferido num PC de verdade.
Um bug desde a 0.32.0, aberto.

### O Limpar fila não entra no histórico <a id="issues-clear-queue-isnt-in-the-history"></a>

Todo comando que muda outro PC deixa uma linha no
[histórico](hosts/commands.pt-BR.md#commands-the-history), menos o **Limpar fila…**, que exclui os
documentos esperando numa impressora e não deixa nenhuma. A correção é uma linha no histórico para
ele. Desde a 0.32.0, aberto.

### Um leitor de tela não lê o terminal do SSH <a id="issues-a-screen-reader-cant-read-the-ssh-terminal"></a>

Leitores de tela não leem o terminal da ferramenta SSH, e os temas de contraste do Windows não
mudam a aparência dele. O
[Conectar numa janela separada](ssh/ssh.pt-BR.md#ssh-connect-in-a-separate-window) abre o host no
terminal do próprio Windows para isso. Desde a 0.29.0, aberto.

## O que o CapyPanel não faz, e por quê <a id="issues-what-capypanel-doesnt-do-and-why"></a>

### Manter uma senha do UltraVNC salva fora da linha de comando <a id="issues-keep-a-saved-ultravnc-password-off-the-command-line"></a>

O UltraVNC Viewer só aceita senha pela linha de comando, então um perfil que salva a senha no
CapyPanel a põe lá: outros administradores do seu PC podem vê-la enquanto o visualizador roda, e
programas de segurança e a auditoria do próprio Windows podem registrá-la. Desde a 0.31.1 o perfil
UltraVNC de uma instalação nova deixa a senha para a janela do próprio visualizador, salvá-la no
CapyPanel pergunta antes, e o RealVNC Viewer recebe a senha por um pipe privado. Os perfis que já
estão num PC ficam como estavam, porque uma atualização nunca muda o que uma pessoa fez. Nada mais
está planejado enquanto o UltraVNC não aceitar senha de outro jeito. Veja
[Conectando](hosts/connecting.pt-BR.md#connecting-connect-to-a-host).

### Mostrar uma mudança na atualização na mesma atualização <a id="issues-show-a-change-to-updating-in-the-same-update"></a>

Quem roda a atualização é a versão que você já tem, então uma mudança no jeito como o CapyPanel se
atualiza vale a partir da atualização seguinte à que a traz.

### Conectar por Telnet ou cabo serial <a id="issues-connect-over-telnet-or-a-serial-cable"></a>

A [ferramenta SSH](ssh/ssh.pt-BR.md) roda o ssh.exe do próprio Windows, então ela conecta só por
SSH.
