# 🎤 Cantaê!

**Karaokê com pontuação que roda 100% no seu computador.** Prepare o repertório a partir de um link do YouTube ou de um arquivo de áudio, e a IA local separa a voz do instrumental, sincroniza a letra palavra a palavra e extrai a melodia. Na hora de cantar, o Cantaê! pontua cada participante ao vivo, valorizando principalmente **entrar no tempo certo**, e no fim confere se a letra foi cantada corretamente.

> Status: em desenvolvimento (versão 1).

---

## ✨ Funcionalidades

- **Preparação automática de músicas**: link do YouTube ou arquivo (mp3, wav, m4a), com fila de processamento.
- **Separação de voz e instrumental** com IA (Demucs).
- **Letra sincronizada palavra a palavra**: busca no [LRCLIB](https://lrclib.net), inserção manual ou transcrição automática, com alinhamento por IA.
- **Pré-pontuação ao vivo**: tempo (700 pts) + afinação (300 pts). A afinação ignora a oitava e tolera pequenas variações.
- **Verificação de palavras ao final**: bônus de até 300 pts conforme a letra cantada.
- **Dois modos de microfone**: microfone ligado só na caixa de som (o computador ouve o ambiente, com cancelamento de eco) ou microfone ligado no computador.
- **Calibração de latência** para compensar atrasos de caixas Bluetooth.
- **Offline durante o jogo**: internet só é usada para preparar as músicas.
- **Privacidade**: gravações de voz são temporárias e apagadas ao fim de cada rodada.

## 🧱 Arquitetura

```
┌──────────────── Navegador (Chrome) ────────────────┐      ┌────────── Servidor local (Python) ──────────┐
│ Interface do jogo · Web Audio API                  │ ◄──► │ FastAPI                                      │
│ Reprodução · captura do microfone · pontuação      │      │ Preparação: yt-dlp, Demucs, stable-ts,       │
│ ao vivo · gravação de trechos                      │ ───► │ torchcrepe · Verificação: faster-whisper     │
└────────────────────────────────────────────────────┘      └──────────────────────────────────────────────┘
```

Todo o processamento de IA roda localmente, com modelos gratuitos e de código aberto.

## 💻 Requisitos de sistema

| Item | Mínimo | Recomendado |
|---|---|---|
| Sistema operacional | Windows 10 ou 11, 64 bits | Windows 11, 64 bits |
| Navegador | Google Chrome atualizado | Google Chrome atualizado |
| Processador | 4 núcleos, x64 | 8 núcleos |
| Memória | 8 GB | 16 GB ou mais |
| Placa de vídeo | Não obrigatória (CPU) | NVIDIA com CUDA e 6 GB |
| Armazenamento livre | 10 GB + ~100 MB por música | 20 GB ou mais |
| Áudio | Microfone e saída para caixa de som | Saída por cabo |

Sem placa de vídeo NVIDIA tudo funciona, porém a preparação e a verificação de palavras ficam mais lentas.

## 🚀 Instalação

Pré-requisitos: [uv](https://docs.astral.sh/uv/), [ffmpeg](https://ffmpeg.org/) no `PATH` e Google Chrome.

```powershell
git clone <url-do-repositorio> cantae
cd cantae

# Núcleo (servidor e testes)
uv sync

# Modelos de IA (necessário para preparar músicas e verificar palavras)
uv sync --extra ai
```

> **Windows e caminhos longos:** as bibliotecas da GPU do PyTorch não carregam se o caminho do ambiente Python passar de 260 caracteres. Mantenha o projeto em uma pasta de caminho curto (ex.: `C:\dev\cantae`) ou defina um ambiente fora dele:
>
> ```powershell
> $env:UV_PROJECT_ENVIRONMENT = "$env:USERPROFILE\.cantae\venv"
> ```

Na primeira preparação, os modelos de IA (~1 GB) são baixados automaticamente e ficam em cache.

## ▶️ Uso

No Windows, dê dois cliques em **`Iniciar Cantae.bat`**: ele inicia o servidor numa janela própria e abre o Chrome. Feche essa janela para parar.

Ou, pelo terminal:

```powershell
uv run python -m cantae
```

Se o servidor parar durante o uso, a página mostra um aviso vermelho; o placar que não pôde ser salvo fica guardado no navegador e é enviado na próxima rodada.

Abra no Chrome:

| Página | Endereço | Para quê |
|---|---|---|
| Jogo | http://127.0.0.1:8765/ | Sessões de karaokê |
| Preparação | http://127.0.0.1:8765/prep.html | Adicionar e revisar músicas |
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

Os parâmetros ficam em [`config/scoring.json`](config/scoring.json).

## 🧪 Desenvolvimento

```powershell
uv run pytest            # testes do servidor
node --test "web/tests/*.test.mjs"   # testes do navegador
```

Estrutura:

```
cantae/      servidor (API, biblioteca, preparação, verificação)
config/      parâmetros de pontuação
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

MIT.
