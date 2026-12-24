<p align="center">
  <img src="docs/images/readme-banner-pt-BR.png" width="900" alt="CapyPanel: Todos os computadores sob seus cuidados, em uma só janela.">
</p>

<p align="center">
  <a href="README.md"><img src="https://flagcdn.com/40x30/us.png" width="40" height="30" alt="English" title="English"></a>
  &nbsp;
  <a href="README.pt-BR.md"><img src="https://flagcdn.com/40x30/br.png" width="40" height="30" alt="Português (Brasil)" title="Português (Brasil)"></a>
</p>

O CapyPanel é um app de desktop para Windows feito para equipes de TI: organize em listas os
computadores que você administra, veja quais estão ligados e quem está logado neles, e abra a tela
remota de qualquer um pela Área de Trabalho Remota ou pelo visualizador VNC que você já usa. Ele
guarda também as suas impressoras, com os detalhes de que você precisa e a página web delas a um
clique, e encontra num PC os perfis de usuário do Windows que ninguém usa mais, para você
excluí-los. Para os seus servidores e switches, abre um terminal SSH ao lado da lista deles.

> **Situação: beta (0.32.1).** [Baixe o zip](https://github.com/gabrielmariense/CapyPanel/releases/latest),
> descompacte e rode o CapyPanel.exe. Ele se atualiza quando você manda.

![A página inicial do CapyPanel: a barra lateral, a capivara e um bloco para Hosts, Impressoras, Limpeza de perfis e SSH](docs/images/home-dark-pt-BR.png)

## O que ele faz

- Hosts
  - Conexão remota: UltraVNC, RealVNC, Área de Trabalho Remota
  - Perfis de conexão
  - Contas para outros PCs, por PC, grupo ou tag
  - Listas compartilhadas, grupos e tags
  - Status, usuários logados, dados do PC e unidades mapeadas
  - Comandos num PC: as pastas e os consoles dele, os usuários, a energia e as impressoras, com os seus comandos rápidos
  - Pesquisa, importação e exportação
- Impressoras
  - Listas com marca, modelo, nº de série e patrimônio
  - Status, toner e suprimentos por SNMP, v2c ou v3
  - Contadores de páginas do Doc360 MPS
  - Avisos quando uma impressora requer atenção
  - Páginas web e relatórios
  - Importação de um Relatório ou da lista de impressoras do Windows
- Limpeza de perfis
  - Os perfis do Windows de um PC: de quem, último uso, tamanho
  - Quais podem ser excluídos, e por que os outros não
  - Excluir os que você marcar, em vários PCs ao mesmo tempo
- SSH
  - Servidores, switches e outros aparelhos, nas mesmas listas do Hosts
  - Quais respondem na porta SSH
  - Um terminal numa aba, pelo próprio ssh.exe do Windows, ou numa janela própria

## Documentação

Também online, com busca: **[gabrielmariense.github.io/CapyPanel/pt-BR](https://gabrielmariense.github.io/CapyPanel/pt-BR/)**.

- [Baixar e atualizar](docs/download.pt-BR.md): o zip, como conferi-lo, as novas versões, e rodar
  pelo código-fonte
- [Primeiros passos](docs/getting-started.pt-BR.md): rode o CapyPanel, adicione seus primeiros
  hosts, verifique e conecte
- [Novidades](docs/whats-new.pt-BR.md): as mudanças de cada versão
- [Política de assinatura de código (Code signing policy)](docs/code-signing.pt-BR.md): como as
  versões são assinadas, quem as aprova, e o que o CapyPanel envia pela rede
- [Segurança](docs/security.pt-BR.md): para a equipe de segurança, cada porta, cada função do
  Windows usada em outro PC, cada arquivo gravado, e o que o CapyPanel nunca faz
- [Problemas conhecidos](docs/known-issues.pt-BR.md): o que o CapyPanel faz errado hoje, pelo que
  você vê, e o que ele não faz de propósito, com o motivo
- [Listas de hosts](docs/hosts/host-lists.pt-BR.md): grupos e tags, encontrar um host, e hosts
  entrando e saindo de uma planilha
- [Conectando](docs/hosts/connecting.pt-BR.md): visualizadores VNC, Área de Trabalho Remota, perfis
  de conexão, contas e senhas
- [Verificando hosts](docs/hosts/checking.pt-BR.md): status, usuários logados e dados do PC
- [Comandos em um host](docs/hosts/commands.pt-BR.md): pastas e consoles, mensagens, logoff,
  reinicialização, impressoras, programas instalados e unidades mapeadas
- [A ferramenta Impressoras](docs/printers/printers.pt-BR.md): impressoras, as listas delas, como
  importá-las, os detalhes e as páginas web
- [Verificando impressoras](docs/printers/checking.pt-BR.md): status, toner e suprimentos por SNMP
- [A ferramenta Limpeza de perfis](docs/profiles/user-profiles.pt-BR.md): os perfis do Windows
  de um PC, e excluir os que ninguém usa
- [A ferramenta SSH](docs/ssh/ssh.pt-BR.md): servidores e switches, quais respondem, e um
  terminal em qualquer um deles
- [Configurações e arquivos](docs/settings-and-files.pt-BR.md): cada configuração, e onde o
  CapyPanel guarda os arquivos
- [Contribuindo](CONTRIBUTING.pt-BR.md): compilar, testar e traduzir

## Início rápido

No Windows 10 22H2 ou 11, baixe o `CapyPanel-<versão>-windows-x64.zip` da
[versão mais recente](https://github.com/gabrielmariense/CapyPanel/releases/latest), descompacte
onde quiser e rode o **CapyPanel.exe**. Sem instalador, sem direitos de administrador. Ele ainda não
é assinado, então o SmartScreen pode perguntar na primeira vez: **Mais informações**, depois
**Executar assim mesmo**. Veja a
[Política de assinatura de código (Code signing policy)](docs/code-signing.pt-BR.md).

Pelo código-fonte, com o [uv](https://docs.astral.sh/uv/), que instala o Python e todo o resto:

```
git clone https://github.com/gabrielmariense/CapyPanel.git
cd CapyPanel
uv run capypanel
```

A Área de Trabalho Remota usa o cliente que já vem no Windows. Para o VNC, instale o
[UltraVNC](https://uvnc.com) ou o
[RealVNC Viewer](https://www.realvnc.com/en/connect/download/viewer/).

## Licença

[GPL-3.0](LICENSE).

Ícones: [Tabler Icons](https://tabler.io/icons) (MIT), aviso em
`src/capypanel/ui/tabler/LICENSE`.
