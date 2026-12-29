# 🎤 Cantaê!

**Karaokê com pontuação que roda 100% no seu computador.** Prepare o repertório a partir de um link do YouTube ou de um arquivo de áudio, e a IA local separa a voz do instrumental, sincroniza a letra palavra a palavra e extrai a melodia. Na hora de cantar, o Cantaê! pontua cada participante ao vivo, valorizando principalmente **entrar no tempo certo**, e no fim confere se a letra foi cantada corretamente.

> Status: em desenvolvimento (versão 1.1).

---

## ✨ Funcionalidades

- **Preparação automática de músicas**: link do YouTube ou arquivo (mp3, wav, m4a), com fila de processamento que continua de onde parou se o computador for desligado.
- **Separação de voz e instrumental** com IA (Demucs).
- **Letra sincronizada palavra a palavra**: busca no [LRCLIB](https://lrclib.net) a partir do nome do vídeo, inserção manual ou, em último caso, transcrição por IA, com alinhamento por IA. Linhas que a IA joga para longe são refeitas com a ajuda dos tempos do site, e a página avisa quando vale conferir o tempo. Na revisão, a página diz de onde a letra veio e permite corrigir o artista e o título e buscar de novo.
- **Pontuação ao vivo, até 1000 pts**: tempo (700 pts) + afinação (300 pts). A afinação ignora a oitava e tolera pequenas variações.
- **Ranking com biblioteca de jogadores**: quem volta a cantar soma pontos no ranking geral (vale a melhor nota de cada música). O ranking pode ser zerado a qualquer momento; o histórico anterior fica arquivado.
- **Resultado festivo**: contagem animada, confete, frases e medalhas engraçadas (Relógio suíço, Cantor(a) de chuveiro…).
- **Versão curta**: na hora de cantar, escolha Completa ou Curta. A curta começa normalmente e termina no fim do refrão que deixa cerca de 2 minutos de canto, com a música sumindo aos poucos. O refrão é achado pela própria letra (o trecho que mais se repete), e dá para mudar o ponto final com ✂ na página Músicas.
- **Modo treino**: canta sem valer ranking, com a voz original de guia (liga/desliga e volume).
- **Modo DJ**: toca a biblioteca inteira, em ordem ou aleatoriamente, com ou sem a voz original. Dá para pausar, voltar, avançar e escolher a faixa.
- **Linha de afinação no palco**: mostra a melodia e onde a sua voz está (tecla `L`).
- **Letra no tempo certo**: na preparação, o início de cada linha é conferido com o momento em que a voz original começa. Na página Músicas dá para deslocar a letra toda, ajustar cada linha em décimos de segundo, marcar no ritmo com a barra de espaço, usar **✨ Acertar pela voz**, refazer o alinhamento ou apagar a música.
- **Celular como controle**: escolha quem canta e a música pelo celular via QR code; dá para trocar o celular que controla a qualquer momento.
- **Tema claro e escuro.**
- **Dois modos de microfone**: microfone ligado só na caixa de som (o computador ouve o ambiente, com cancelamento de eco) ou microfone ligado no computador.
- **Calibração de latência** para compensar atrasos de caixas Bluetooth.
- **Offline durante o jogo**: internet só é usada para preparar as músicas.
- **Privacidade**: a voz de quem canta é analisada na hora, no próprio navegador, e nunca é gravada.

## 🧱 Arquitetura

```
┌──────────────── Navegador (Chrome) ────────────────┐      ┌────────── Servidor local (Python) ──────────┐
│ Interface do jogo · Web Audio API                  │ ◄──► │ FastAPI                                      │
│ Reprodução · captura do microfone · pontuação      │      │ Preparação: yt-dlp, Demucs, stable-ts,       │
│ ao vivo                                            │ ───► │ faster-whisper, torchcrepe                   │
└────────────────────────────────────────────────────┘      └──────────────────────────────────────────────┘
```

Todo o processamento de IA roda localmente, com modelos gratuitos e de código aberto.

## 💻 Requisitos de sistema

| Item | Mínimo | Recomendado |
|---|---|---|
| Sistema operacional | Windows 10 ou 11 (64 bits), macOS 14 ou mais novo com chip Apple | Windows 11, 64 bits |
| Navegador | Google Chrome atualizado | Google Chrome atualizado |
| Processador | 4 núcleos, x64 ou Apple M1 | 8 núcleos |
| Memória | 8 GB | 16 GB ou mais |
| Placa de vídeo | Não obrigatória (CPU) | NVIDIA com CUDA e 6 GB |
| Armazenamento livre | 10 GB + ~100 MB por música | 20 GB ou mais |
| Áudio | Microfone e saída para caixa de som | Saída por cabo |

Sem placa de vídeo NVIDIA (o caso dos Macs) tudo funciona, porém a preparação das músicas fica mais lenta.

## 🚀 Instalação

### Jeito fácil (Windows)

Dê dois cliques em **`Instalar Cantae.bat`**. Ele instala o [uv](https://docs.astral.sh/uv/) e o [ffmpeg](https://ffmpeg.org/) pelo `winget`, baixa o Python e as bibliotecas de IA (cerca de 4 GB, de 10 a 30 minutos na primeira vez) e cria na Área de Trabalho os atalhos **Cantae** e **Cantae (com celular)**. Pode rodar de novo quando quiser: o que já estiver instalado é mantido.

### Jeito fácil (Mac)

Dê dois cliques em **`Instalar Cantae.command`**. Ele instala o [uv](https://docs.astral.sh/uv/), baixa o Python, as bibliotecas, o ffmpeg e os modelos de IA (cerca de 3 GB, de 10 a 30 minutos na primeira vez) e cria na Mesa os atalhos **Cantae** e **Cantae (com celular)**. Não precisa de Homebrew nem de senha de administrador.

Se o Mac disser que não pode abrir o arquivo, abra o **Terminal**, digite `bash `, arraste o arquivo para a janela e aperte Enter. Na primeira rodada, permita o uso do **microfone** no Chrome.

### Levar para outro computador, com as músicas

Copie a pasta do projeto inteira, incluindo `data/`, com o Cantaê! fechado, e rode o instalador do sistema no computador novo. As músicas são as mesmas no Windows e no Mac. A pasta do Python (`~/.cantae`) não serve em outro computador: quem a monta é o instalador.

### Manual

Pré-requisitos: [uv](https://docs.astral.sh/uv/), [ffmpeg](https://ffmpeg.org/) no `PATH` e Google Chrome.

```powershell
git clone https://github.com/isaacantonio/cantae.git
cd cantae

# Núcleo (servidor e testes)
uv sync

# Modelos de IA (necessário para preparar músicas)
uv sync --extra ai
```

> **Windows e caminhos longos:** as bibliotecas da GPU do PyTorch não carregam se o caminho do ambiente Python passar de 260 caracteres. Mantenha o projeto em uma pasta de caminho curto (ex.: `C:\dev\cantae`) ou defina um ambiente fora dele:
>
> ```powershell
> $env:UV_PROJECT_ENVIRONMENT = "$env:USERPROFILE\.cantae\venv"
> ```

Na primeira preparação, os modelos de IA (~1 GB) são baixados automaticamente e ficam em cache.

## ▶️ Uso

No Windows, dê dois cliques em **`Iniciar Cantae.bat`**: ele inicia o servidor numa janela própria e abre o Chrome. Feche essa janela para parar. No Mac, o equivalente é o **`Iniciar Cantae.command`**.

Ou, pelo terminal:

```powershell
uv run python -m cantae
```

Para controlar pelo celular, use **`Iniciar Cantae (com celular).bat`** e clique em **📱 Celular** na página Jogar. Aponte a câmera do celular para o QR code (o celular precisa estar no mesmo Wi-Fi; na primeira vez, o Windows pergunta sobre o Firewall: permita em **Redes privadas**). O celular só escolhe cantor e música, pausa, encerra e vê o ranking; preparar e apagar músicas continua sendo feito no computador. **🔄 Trocar celular** gera um QR novo e o celular anterior perde o controle.

### Antes da primeira festa

Faça o roteiro de [docs/validacao-microfone.md](docs/validacao-microfone.md) com o microfone e a caixa que serão usados: ele confere ruído, atraso e qual modo de microfone funciona melhor.

### Dicas de uso

- **Uma música por link**: áudios com mais de 15 minutos (shows, coletâneas) são recusados.
- **Fila de preparação**: músicas que você não quer mais podem ser descartadas na página Músicas; letras não revisadas em 30 dias são descartadas sozinhas.
- **Preparar enquanto alguém canta**: pode, a preparação espera a música acabar para o computador não engasgar.

### Onde ficam os dados

Tudo fica na pasta `data/` do projeto: `library/` (músicas preparadas), `results.jsonl` (rodadas), `players.json` (jogadores) e `archive/` (rankings limpos, recuperáveis). Para fazer backup ou levar para outro computador, copie a pasta `data/` inteira com o Cantaê! fechado.

Se o servidor parar durante o uso, a página mostra um aviso vermelho; o placar que não pôde ser salvo fica guardado no navegador e é enviado na próxima rodada.

Abra no Chrome:

| Página | Endereço | Para quê |
|---|---|---|
| Jogo | http://127.0.0.1:8765/ | Sessões de karaokê |
| Músicas | http://127.0.0.1:8765/prep.html | Adicionar músicas, ajustar a letra, refazer ou apagar |
| Modo DJ | http://127.0.0.1:8765/dj.html | Deixar as músicas tocando sozinhas, em ordem ou aleatório |
| Ranking | http://127.0.0.1:8765/ranking.html | Pódio, ranking geral, recordes por música e limpar ranking |
| Teste de microfone | http://127.0.0.1:8765/mictest.html | Conferir captura, ruído e atraso |

### Modos de microfone

| Modo | Quando usar | Configuração |
|---|---|---|
| **A — microfone na caixa** | O microfone está ligado direto na caixa de som | Captura pelo microfone do computador, com cancelamento de eco. Faça a calibração de ruído. |
| **B — microfone no computador** | O microfone está ligado no computador (USB ou P2) | Captura direta, voz devolvida para a caixa. Prefira caixa ligada por cabo. |

## 🏆 Pontuação

| Componente | Pontos | Quando |
|---|---|---|
| Tempo | 0–700 | Ao vivo |
| Afinação | 0–300 | Ao vivo |
| Palavras (bônus) | 0–300 | Ao final da música |

Na **versão curta**, a nota vai até 500 pontos em todas as músicas (na completa, até 1000), para ninguém ganhar vantagem pela música que escolheu. As medalhas e o comentário do resultado olham só a qualidade do canto.

Os parâmetros ficam em [`config/scoring.json`](config/scoring.json). Para testar uma mudança, a ferramenta de calibração simula cantores (perfeito, atrasado, desafinado, metade da música, silêncio…) usando a voz original de uma música preparada:

```powershell
node tools/calibrate.mjs <id-da-musica> [config.json]
```

O ícone dos atalhos (`web/cantae.ico`) é gerado a partir do mesmo desenho de `web/favicon.svg`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\make-icon.ps1
```

## 🧪 Desenvolvimento

```powershell
uv run pytest            # testes do servidor
node --test "web/tests/*.test.mjs"   # testes do navegador
```

Estrutura:

```
cantae/      servidor (API, biblioteca, preparação, ranking)
config/      parâmetros de pontuação
tools/       ferramenta de calibração da pontuação
web/         interface (HTML + ES modules, sem build)
tests/       testes Python
docs/        design e planos
```

Documentação de design: [docs/2026-12-11-cantae-design.md](docs/2026-12-11-cantae-design.md).

## 📦 Tecnologias

FastAPI · yt-dlp · ffmpeg · Demucs · faster-whisper · stable-ts · torchcrepe · rapidfuzz · PyTorch · Web Audio API · LRCLIB

## ⚖️ Aviso

Use apenas conteúdos que você tem direito de baixar e reproduzir. O Cantaê! é destinado a uso pessoal e local.

## 📄 Licença

[MIT](LICENSE).
