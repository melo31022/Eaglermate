# EaglerMate — servidor local

Esta branch adapta o EaglerMate para entrar em um servidor Eaglercraft dedicado no proprio notebook. O objetivo e um mundo privado com dois jogadores: voce e o bot.

## O que mudou

- O campo de codigo Shared Worlds foi substituido por um endereco WebSocket.
- O endereco padrao e `ws://127.0.0.1:25565/`.
- O cliente oculto recebe o endereco do servidor pela URL de quick join do Eaglercraft.
- O bot continua usando EaglerForge ModAPI para ler estado e chat, e Groq para responder a `@EaglerMate`.
- A branch foi criada a partir de `dev/v1.0.0-preview`. A branch `main` nao foi alterada.

## Preparar o servidor no Windows ARM64

Requisitos:
- Windows 10/11 ARM64.
- [Microsoft OpenJDK 17 para Windows ARM64](https://learn.microsoft.com/pt-br/java/openjdk/download).
- Conexao com a internet apenas durante o primeiro setup e para a API Groq.
- Espaco livre para os arquivos do servidor e do mundo.

1. Instale Java 17 ARM64 e confirme que `java -version` funciona no CMD.
2. Abra o repositorio no Windows.
3. Execute no PowerShell, a partir da pasta do repositorio:

   ```powershell
   powershell -ExecutionPolicy Bypass -File server\setup-server.ps1
   ```

4. Leia a EULA do Minecraft e aceite-a quando o instalador perguntar.
5. Inicie o servidor com `server\start-server.bat`.
6. Aguarde a mensagem de que o Paper terminou de iniciar. Na primeira vez, o mundo sera gerado.
7. Em outra janela, execute `server\open-client.bat`.
8. No Eaglercraft, abra Multiplayer / Direct Connect e conecte a:

   ```
   ws://127.0.0.1:25565/
   ```

9. Abra o EaglerMate, informe a mesma URL e sua Groq API Key e clique em **CONECTAR AO SERVIDOR**.

O servidor guarda o mundo em `%LOCALAPPDATA%\EaglerMate\server\world`. Nao apague essa pasta se quiser preservar seu mundo.

## Limites e seguranca

- O servidor e configurado para escutar em `127.0.0.1`, com porta 25565; nao configure encaminhamento de portas no roteador.
- O instalador nao cria regras de firewall nem publica o servidor na internet.
- O backend usa Paper 1.12.2 e o pacote comunitario Eaglercraft-Server-Paper, que inclui EaglerXServer e plugins de compatibilidade.
- O pacote upstream foi fixado no commit `aa9feab237068076786f8b6268d537c83491ca3c`.
- O cliente EaglercraftX 1.8 e baixado separadamente e verificado por SHA-256.
- A memoria maxima do Java foi reduzida para 640 MB. Em um notebook com 4 GB, feche programas pesados; a combinacao de servidor, cliente visivel e cliente oculto pode ficar limitada.
- O modo `online-mode=false` e necessario para o fluxo Eaglercraft deste pacote. O instalador desativa o AuthMe do pacote para o bot nao precisar de cadastro manual. Isso so e aceitavel porque o servidor foi configurado para uso local; nao abra a porta para redes externas.
- A conexao automatica do bot depende do comportamento de quick join do cliente. Ela ainda precisa de teste real neste hardware antes de ser considerada validada.

## Parar e reiniciar

Digite `stop` no console do servidor para salvar e encerrar corretamente. Depois, feche o EaglerMate. Para voltar, execute `start-server.bat` novamente.
