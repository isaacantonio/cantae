# Cantaê! — Documento de Design

| | |
|---|---|
| **Produto** | Cantaê! — karaokê com pontuação, de execução local |
| **Tipo de documento** | Design funcional e técnico |
| **Versão** | 1.0 |
| **Data** | 11/12/2026 |
| **Status** | Em aprovação |

### Histórico de revisões

| Versão | Data | Descrição |
|---|---|---|
| 1.0 | 11/12/2026 | Versão inicial. |

---

## Sumário

1. [Visão geral](#1-visão-geral)
2. [Objetivos e escopo](#2-objetivos-e-escopo)
3. [Requisitos](#3-requisitos)
4. [Arquitetura](#4-arquitetura)
5. [Captura de áudio: cenários suportados](#5-captura-de-áudio-cenários-suportados)
6. [Fluxos](#6-fluxos)
7. [Sistema de pontuação](#7-sistema-de-pontuação)
8. [Stack tecnológica e licenças](#8-stack-tecnológica-e-licenças)
9. [Riscos e mitigações](#9-riscos-e-mitigações)
10. [Registro de decisões](#10-registro-de-decisões)
11. [Alternativas avaliadas](#11-alternativas-avaliadas)
12. [Critérios de aceite](#12-critérios-de-aceite)
13. [Itens delegados à implementação](#13-itens-delegados-à-implementação)
14. [Glossário](#14-glossário)

---

## 1. Visão geral

### 1.1 Descrição

O Cantaê! é um karaokê com pontuação que roda localmente em um computador conectado a uma caixa de som com microfone, sem depender de serviços externos durante o jogo.

### 1.2 Proposta de valor

O diferencial em relação a um karaokê comum é o **componente de jogo**: cada participante recebe uma pontuação. Como o público é amador e nem todos cantam afinado, a pontuação **privilegia a entrada no tempo certo** em vez da afinação, mantendo a experiência divertida e competitiva para todos.

### 1.3 Modo de uso

| Momento | Quem | O quê |
|---|---|---|
| **Preparação** | Organizador | Prepara o repertório a partir de links do YouTube ou arquivos de áudio. A aplicação gera instrumental, letra sincronizada e melodia de referência. |
| **Sessão de jogo** | Participantes | Escolhem a música, cantam e recebem a pontuação ao final de cada rodada. |

---

## 2. Objetivos e escopo

### 2.1 Objetivos

| ID | Objetivo |
|---|---|
| OBJ-01 | Preparar músicas a partir de link do YouTube ou arquivo de áudio, gerando instrumental, letra sincronizada palavra a palavra e melodia de referência. |
| OBJ-02 | Exibir a letra destacada no ritmo da música, sobre o instrumental. |
| OBJ-03 | Pontuar o participante ao vivo (pré-pontuação), com o tempo pesando mais que a afinação. |
| OBJ-04 | Conceder bônus por letra correta, por meio de uma verificação de palavras ao final da música. |
| OBJ-05 | Suportar dois modos de ligação do microfone (seção 5). |
| OBJ-06 | Operar sem internet durante as sessões de jogo. |

### 2.2 Fora do escopo (versão 1)

- Tela de pós-jogo elaborada (ranking, histórico, animações). Nesta versão o resultado é exibido de forma simples e **registrado em arquivo**, para uso por uma tela futura.
- Dueto ou uso de dois microfones simultâneos.
- Verificação de palavras em tempo real (ocorre apenas ao final da música).
- Geração de instalador e suporte a macOS e Linux.

### 2.3 Anti-objetivos

Situações que caracterizam fracasso do produto, mesmo que tecnicamente funcional:

- Pontuação que penalize a falta de afinação a ponto de desestimular a participação.
- Espera longa entre rodadas (verificação de palavras na ordem de minutos).
- Letra fora de sincronia com o som percebido pelo público.
- Dependência de serviço pago, chave de API, cadastro ou internet durante o jogo.

---

## 3. Requisitos

### 3.1 Requisitos funcionais

| ID | Requisito |
|---|---|
| RF-01 | Importar músicas a partir de link do YouTube ou arquivo (mp3, wav, m4a), com fila de processamento para múltiplas entradas. |
| RF-02 | Separar voz e instrumental de cada música. |
| RF-03 | Obter a letra na ordem: base LRCLIB → inserção manual → transcrição automática. Permitir revisão e edição do texto antes do alinhamento. |
| RF-04 | Alinhar a letra ao áudio com marcação de início e fim de cada palavra. |
| RF-05 | Extrair a melodia de referência a partir da voz isolada. |
| RF-06 | Pré-visualizar a música preparada, com ajuste fino de sincronia por música. |
| RF-07 | Configurar a sessão: dispositivo de entrada, cenário de captura (A ou B), calibração de latência e, no cenário A, calibração de ruído. |
| RF-08 | Executar uma rodada: seleção da música, nome do participante, contagem regressiva e reprodução com letra destacada palavra a palavra, exibição da próxima linha e contagem até a próxima entrada em trechos instrumentais longos. |
| RF-09 | Calcular e exibir a pré-pontuação ao vivo, com indicadores de tempo e afinação. |
| RF-10 | Executar a verificação de palavras ao final da música e conceder o bônus correspondente. |
| RF-11 | Exibir o resultado da rodada (pré-pontuação, bônus, total e percentual de letra acertada) e registrá-lo em arquivo. |
| RF-12 | Oferecer controles por teclado: pausar, pular e sair. |

### 3.2 Requisitos não funcionais

| ID | Categoria | Requisito |
|---|---|---|
| RNF-01 | Custo | Uso exclusivo de software gratuito e de código aberto, incluindo modelos de IA. |
| RNF-02 | Conectividade | Operação 100% offline durante as sessões de jogo. Internet apenas na preparação (YouTube e LRCLIB). |
| RNF-03 | Desempenho | Preparação de uma música em cerca de 1 minuto, na configuração recomendada (seção 3.3). |
| RNF-04 | Desempenho | Verificação de palavras concluída em menos de 15 segundos após o fim da música, na configuração recomendada. |
| RNF-05 | Sincronia | Após calibração, desvio entre letra exibida e som da caixa de até 100 ms. |
| RNF-06 | Privacidade | Gravações de voz usadas apenas para a verificação de palavras, mantidas localmente e descartadas ao final de cada rodada. |
| RNF-07 | Plataforma | Windows 10 ou 11 (64 bits) com Google Chrome, conforme a seção 3.3. |
| RNF-08 | Manutenibilidade | Pesos, tolerâncias e limiares de pontuação definidos em arquivo de configuração. |

### 3.3 Requisitos de sistema

| Item | Mínimo | Recomendado |
|---|---|---|
| Sistema operacional | Windows 10 ou 11, 64 bits | Windows 11, 64 bits |
| Navegador | Google Chrome atualizado | Google Chrome atualizado |
| Processador | 4 núcleos, x64 | 8 núcleos (ex.: Intel Core i7 de 11ª geração ou equivalente) |
| Memória | 8 GB | 16 GB ou mais |
| Placa de vídeo | Não obrigatória (processamento em CPU) | NVIDIA com suporte a CUDA e 6 GB de memória (ex.: GeForce RTX 3060) |
| Armazenamento livre | 10 GB + ~100 MB por música | 20 GB ou mais |
| Áudio | Microfone (embutido ou externo) e saída para caixa de som, por cabo ou Bluetooth | Saída por cabo para a caixa de som (menor latência) |
| Internet | Apenas durante a preparação das músicas | Apenas durante a preparação das músicas |

**Observações**

- As metas de desempenho RNF-03 e RNF-04 referem-se à configuração recomendada, que é também a configuração de referência para validação da versão 1.
- Na configuração mínima, sem placa de vídeo, a aplicação funciona com desempenho reduzido: a preparação de uma música pode levar vários minutos e a verificação de palavras pode exceder 15 segundos.
- Os valores mínimos são estimativas e serão confirmados durante os testes.

---

## 4. Arquitetura

### 4.1 Visão geral

A aplicação é composta por uma **interface no navegador** (jogo e captura de áudio) e um **servidor local em Python** (processamento com IA e armazenamento).

```mermaid
flowchart LR
    MIC((Microfone)) --> AUD
    AUD --> CX((Caixa de som))

    subgraph NAV["Navegador · Chrome"]
        UI[Interface do jogo]
        AUD[Motor de áudio<br/>Web Audio API]
        PTS[Pontuação ao vivo]
        AUD --> PTS --> UI
    end

    subgraph SRV["Servidor local · Python"]
        API[API<br/>FastAPI]
        PREP[Pipeline de<br/>preparação]
        VER[Verificação<br/>de palavras]
        LIB[(Biblioteca<br/>de músicas)]
        RES[(Registro de<br/>resultados)]
    end

    UI <--> API
    AUD -- trechos gravados --> VER
    API --> PREP --> LIB
    API --> LIB
    VER --> API
    API --> RES
```

### 4.2 Componentes

| Componente | Camada | Responsabilidade |
|---|---|---|
| Interface do jogo | Navegador | Telas de preparação, configuração, rodada e resultado. |
| Motor de áudio | Navegador | Reprodução do instrumental, captura do microfone (com ou sem cancelamento de eco), retorno de voz no cenário B, gravação de trechos e calibração. |
| Pontuação ao vivo | Navegador | Detecção de voz e de nota a cada ~20 ms; cálculo da pré-pontuação. |
| API | Servidor | Ponto de comunicação entre navegador e servidor; gestão da fila de preparação. |
| Pipeline de preparação | Servidor | Download, separação de voz, obtenção e alinhamento da letra, extração de melodia. |
| Verificação de palavras | Servidor | Processamento incremental dos trechos gravados e cálculo do bônus. |
| Biblioteca de músicas | Armazenamento | Uma pasta por música com os artefatos gerados. |
| Registro de resultados | Armazenamento | Histórico das rodadas para uso futuro. |

### 4.3 Modelo de dados

**Pasta de cada música:**

| Artefato | Conteúdo |
|---|---|
| `instrumental.wav` | Faixa reproduzida durante o jogo. |
| `voz.wav` | Voz isolada, usada na preparação e para conferência. |
| `song.json` | Título, artista, idioma, linhas e palavras com tempos de início e fim, melodia de referência e ajuste de sincronia. |
| `capa.jpg` | Miniatura do vídeo, quando disponível. |

**Registro de resultados:** uma entrada por rodada, com data e hora, participante, música, pré-pontuação, bônus, total e percentual de letra acertada.

O formato exato dos arquivos é delegado à implementação (seção 13).

---

## 5. Captura de áudio: cenários suportados

A aplicação oferece um seletor **Cenário A / Cenário B** na configuração da sessão. A escolha e os valores de calibração permanecem salvos.

### 5.1 Comparativo

| Aspecto | Cenário A — microfone na caixa | Cenário B — microfone no computador |
|---|---|---|
| **Caminho da voz** | Microfone → caixa de som. | Microfone → computador → caixa de som. |
| **Captura no computador** | Microfone do computador (embutido ou posicionado no ambiente), que ouve instrumental + voz + público. | Microfone do participante, com sinal limpo. |
| **Cancelamento de eco** | Ligado: remove o instrumental tocado pelo navegador. | Desligado: evitaria que a própria voz devolvida à caixa fosse removida. |
| **Retorno da voz à caixa** | Feito pela própria caixa. | Feito pela aplicação ou pelo recurso "Escutar este dispositivo" do Windows (a definir na validação). |
| **Precisão da pontuação** | Moderada: vozes do público também são captadas. | Alta. |
| **Recomendação** | Calibrar ruído antes de iniciar. | Conectar a caixa por cabo, pois o Bluetooth atrasa o retorno da voz em ~0,2 s. |

### 5.2 Limitação aceita (cenário A)

Pessoas cantando junto no ambiente são captadas como voz do participante. A limitação é aceita porque a pontuação prioriza tempo e tem caráter recreativo.

### 5.3 Calibração

| Calibração | Cenário | Procedimento | Uso do resultado |
|---|---|---|---|
| **Latência** | A e B | A aplicação emite um bipe e mede o tempo até captá-lo no microfone (no cenário B, o microfone fica próximo à caixa). | Adianta a letra exibida e desloca as janelas de pontuação. |
| **Ruído** | A | Alguns segundos de música tocando sem ninguém cantando. | Define o limiar a partir do qual o som captado é considerado voz. |
| **Ajuste manual** | A e B | Controle fino em milissegundos. | Correção visual residual de sincronia. |

---

## 6. Fluxos

### 6.1 Pipeline de preparação

| Etapa | Descrição | Ferramenta | Saída |
|---|---|---|---|
| 1. Entrada | Link do YouTube ou arquivo de áudio; múltiplas entradas vão para uma fila. | Interface | Item na fila |
| 2. Aquisição | Download do áudio e conversão para WAV. | yt-dlp, ffmpeg | Áudio original |
| 3. Separação | Isolamento de voz e instrumental, na GPU. | Demucs (`htdemucs`) | `instrumental.wav`, `voz.wav` |
| 4. Letra | Busca no LRCLIB (artista e título pré-preenchidos); alternativas: inserção manual ou transcrição. Revisão pelo usuário. | LRCLIB, faster-whisper | Texto confirmado |
| 5. Alinhamento | Marcação de início e fim de cada palavra. | stable-ts | Tempos por palavra |
| 6. Melodia | Extração da nota cantada a cada ~10 ms. | torchcrepe | Melodia de referência |
| 7. Idioma | Detecção do idioma da música. | faster-whisper | Código de idioma |
| 8. Persistência | Gravação da pasta da música. | — | Pasta na biblioteca |
| 9. Pré-visualização | Reprodução com letra para conferência e ajuste de sincronia. | Interface | Ajuste salvo |

### 6.2 Sessão de jogo

**Configuração (uma vez por sessão):** seleção do microfone → seleção do cenário → calibração de latência → calibração de ruído (cenário A).

**Rodada:**

1. Seleção da música (lista com capa, título e artista).
2. Identificação do participante.
3. Contagem regressiva.
4. Reprodução: letra destacada palavra a palavra, próxima linha visível, contagem até a próxima entrada e indicadores ao vivo (pontuação, "no tempo!", direção da afinação).
5. Tela "Verificando palavras…".
6. Resultado e registro.

### 6.3 Verificação de palavras incremental

A verificação ocorre em segundo plano durante a música, para que ao final reste apenas o último trecho.

```mermaid
sequenceDiagram
    participant N as Navegador
    participant S as Servidor
    loop A cada linha concluída
        N->>S: Trecho gravado da linha (com margem)
        S->>S: Isolar voz (cenário A)
        S->>S: Transcrever e comparar com a letra
    end
    N->>S: Fim da música
    S-->>N: Percentual de acerto e bônus
```

---

## 7. Sistema de pontuação

### 7.1 Composição

| Componente | Pontos | Momento | Natureza |
|---|---|---|---|
| Tempo | 0–700 | Ao vivo | Pré-pontuação |
| Afinação | 0–300 | Ao vivo | Pré-pontuação |
| Palavras | 0–300 | Ao final | Bônus |
| **Total** | **0–1300** | | |

### 7.2 Tempo (700 pontos)

- **Por palavra:** considerada cantada no tempo quando há voz detectada durante a maior parte de sua duração, com tolerância antes e depois.
- **Por linha:** 65% vêm das palavras cantadas e 35% de entrar dentro da janela de início da linha. O peso alto da entrada é o que diferencia quem canta atrasado.
- Cada linha pesa proporcionalmente ao seu número de palavras.

### 7.3 Afinação (300 pontos)

- Avaliada **linha a linha**: dentro de cada linha, conta a precisão média das notas cantadas nos instantes em que a referência tem nota. Linha não cantada vale zero, de modo que cantar metade da música rende metade da afinação, e som contínuo fora das linhas não soma nada.
- A comparação é feita em semitons, **desconsiderando a oitava**. Isso permite, por exemplo, que uma voz masculina cante uma oitava abaixo de uma referência feminina sem penalidade.

### 7.4 Palavras (bônus de 300 pontos)

1. Cada trecho gravado é processado no servidor; no cenário A, a voz é isolada antes da transcrição.
2. A transcrição é feita no idioma da música, **sem fornecer a letra ao modelo**. Fornecê-la induziria o modelo a reproduzir a letra esperada e inflaria a pontuação.
3. As palavras transcritas são comparadas às esperadas com tolerância a pequenas variações de grafia.
4. Bônus = percentual de palavras reconhecidas × 300.

### 7.5 Parâmetros

Valores calibrados com a ferramenta `tools/calibrate.mjs`, que aplica o mesmo detector e placar do navegador à voz original de uma música em cenários simulados (perfeito, atrasado, desafinado, metade das linhas, fala, zumbido, silêncio). Ficam em `config/scoring.json`:

| Parâmetro | Valor |
|---|---|
| Intervalo de análise ao vivo | 20 ms |
| Tolerância por palavra (antes e depois) | 0,1 s |
| Fração mínima de voz na palavra | 60% |
| Janela de entrada da linha | ± 0,3 s |
| Peso da entrada na nota da linha | 35% |
| Afinação — acerto total | até 1 semitom |
| Afinação — acerto parcial (50%) | até 2,5 semitons |
| Peso tempo / afinação | 70% / 30% |
| Bônus máximo de palavras | 300 pontos |

Resultado da calibração (pré-pontuação ao vivo, máximo 1000): perfeito 934; 1 semitom desafinado 865; 2 semitons 800; 0,25 s atrasado 839; 0,5 s atrasado 686; metade das linhas 514; silêncio 0. Som contínuo sem letra ainda pontua alto no tempo (776), mas fica sem o bônus de palavras.

---

## 8. Stack tecnológica e licenças

Todas as dependências são gratuitas e de código aberto, executadas localmente.

| Função | Tecnologia | Licença |
|---|---|---|
| Servidor local | FastAPI + uvicorn | MIT / BSD |
| Download do YouTube | yt-dlp | Unlicense |
| Conversão de áudio | ffmpeg | LGPL / GPL |
| Separação de voz | Demucs (`htdemucs`) + PyTorch (CUDA) | MIT / BSD |
| Letras sincronizadas | LRCLIB (API pública, sem chave) | Serviço gratuito |
| Transcrição | faster-whisper (modelos Whisper) | MIT |
| Alinhamento palavra a palavra | stable-ts | MIT |
| Melodia de referência | torchcrepe | MIT |
| Comparação de texto | rapidfuzz | MIT |
| Detecção de nota no navegador | Web Audio API + pitchy (ou YIN próprio) | Nativo / MIT |
| Ambiente Python | uv + Python 3.11 | MIT-Apache / PSF |

---

## 9. Riscos e mitigações

| ID | Risco | Prob. | Impacto | Mitigação |
|---|---|---|---|---|
| R-01 | Cancelamento de eco insuficiente no cenário A, com caixa em volume alto ou via Bluetooth. | Média | Alto | **Primeira entrega do projeto:** página de teste de microfone, validada com a caixa de som real nos dois cenários. Plano B: usar a energia conhecida do instrumental a cada instante para elevar o limiar de detecção de voz. |
| R-02 | Atraso do Bluetooth no retorno da voz (cenário B). | Alta | Médio | Recomendar conexão por cabo nesse cenário. |
| R-03 | Demucs sem manutenção ativa (última versão em 2023). | Média | Médio | Python 3.11 isolado e versões de dependências fixadas. |
| R-04 | yt-dlp deixar de funcionar após mudanças no YouTube. | Média | Baixo | Atualizar o yt-dlp; alternativa permanente por arquivo de áudio. |
| R-05 | Letra ausente no LRCLIB ou de versão diferente da gravação. | Média | Baixo | Inserção manual; transcrição como último recurso. |
| R-06 | Espaço em disco insuficiente para modelos e repertório. | Baixa | Médio | Requisito de armazenamento definido na seção 3.3; exibir espaço livre na tela de preparação. |
| R-07 | Ruído do ambiente interferindo no cenário A. | Alta | Baixo | Aceito: peso maior no tempo e caráter recreativo. |

---

## 10. Registro de decisões

| ID | Decisão | Origem | Justificativa |
|---|---|---|---|
| D-01 | Nome do produto: **Cantaê!** | Usuário | — |
| D-02 | Tempo pesa mais que afinação. | Usuário | Público amador; nem todos cantam afinado. |
| D-03 | Pré-pontuação ao vivo e verificação de palavras ao final, com bônus. | Usuário | Feedback imediato sem depender de reconhecimento de fala em tempo real. |
| D-04 | Suporte aos cenários A e B de microfone. | Usuário | A forma de ligação depende do equipamento disponível. |
| D-05 | Somente software gratuito, incluindo IA. | Usuário | Restrição de custo. |
| D-06 | Repertório preparado previamente, via YouTube ou arquivo. | Usuário | — |
| D-07 | Tela de pós-jogo adiada para versão futura. | Usuário | Foco no núcleo do jogo. |
| D-08 | Arquitetura navegador + servidor Python local. | Proposta técnica | Cancelamento de eco nativo do Chrome; IA disponível em Python. |
| D-09 | Pesos 70/30 (tempo/afinação) e bônus de até 300 pontos. | Proposta técnica | Materializa D-02 e D-03. |
| D-10 | Afinação sem considerar oitava, com tolerância de 1 semitom. | Proposta técnica | Inclusão de vozes de diferentes tessituras. |
| D-11 | Ordem de obtenção da letra: LRCLIB → manual → transcrição. | Proposta técnica | Prioriza a fonte mais precisa. |
| D-12 | Verificação de palavras incremental, durante a música. | Proposta técnica | Atende RNF-04 (< 15 s). |
| D-13 | Registro de resultados em arquivo. | Proposta técnica | Viabiliza a tela de pós-jogo futura. |
| D-14 | Gravações descartadas ao final de cada rodada. | Proposta técnica | Privacidade dos participantes. |
| D-15 | Alvo de sincronia de até 100 ms. | Proposta técnica | Limite aproximado de percepção de atraso entre imagem e som. |
| D-16 | Python 3.11 isolado via uv. | Proposta técnica | Compatibilidade com Demucs e PyTorch. |

---

## 11. Alternativas avaliadas

| Alternativa | Vantagens | Desvantagens | Decisão |
|---|---|---|---|
| **Navegador + servidor Python local** | Cancelamento de eco nativo; interface flexível em tela cheia; ecossistema de IA em Python. | Dois processos (navegador e servidor). | **Adotada** |
| Aplicação desktop em Python (pygame/Qt) | Processo único. | Cancelamento de eco teria de ser implementado do zero; interface mais trabalhosa. | Descartada |
| Aplicação empacotada (Electron/Tauri) | Distribuição como instalador. | Mesmo resultado da opção adotada, com custo de empacotamento sem benefício para uso local. | Descartada |

---

## 12. Critérios de aceite

| ID | Critério |
|---|---|
| CA-01 | Uma música importada por link do YouTube fica pronta em cerca de 1 minuto, com letra sincronizada palavra a palavra. |
| CA-02 | Com o computador desconectado da internet, uma rodada completa é executada do início ao fim. |
| CA-03 | Nos cenários A e B, testados com a caixa de som real, a pontuação distingue claramente uma rodada cantada de uma rodada em silêncio. |
| CA-04 | Um participante desafinado, porém no tempo, obtém pontuação claramente superior à de um participante afinado e fora do tempo. |
| CA-05 | A verificação de palavras conclui em menos de 15 segundos após o fim da música. |
| CA-06 | Após a calibração, a letra exibida está sincronizada com o som da caixa (desvio de até 100 ms). |
| CA-07 | Nenhuma gravação de voz permanece no disco após o término da rodada. |
| CA-08 | Todas as dependências constam na seção 8 com licença gratuita e de código aberto. |

---

## 13. Itens delegados à implementação

- Estrutura de pastas, formato exato do `song.json` e do registro de resultados.
- Protocolo de comunicação entre navegador e servidor.
- Tamanho do modelo Whisper e parâmetros de detecção de voz, desde que atendam RNF-04.
- Mecanismo de retorno da voz no cenário B (aplicação ou Windows), definido na validação de R-01.
- Identidade visual das telas, seguindo os fluxos da seção 6.2.
- Ajuste fino dos parâmetros da seção 7.5, com base nos testes.

---

## 14. Glossário

| Termo | Definição |
|---|---|
| **Alinhamento forçado** | Técnica que, dado um texto conhecido e um áudio, determina o instante em que cada palavra é pronunciada. |
| **Cancelamento de eco (AEC)** | Processamento que remove da captura do microfone o som reproduzido pelo próprio dispositivo. |
| **Latência de ida e volta** | Tempo entre a emissão de um som pela aplicação e sua captação pelo microfone. |
| **LRC / letra sincronizada** | Formato de letra com marcação de tempo por linha. |
| **Melodia de referência** | Sequência de notas extraída da voz original, usada para avaliar a afinação. |
| **Pré-pontuação** | Pontuação calculada ao vivo (tempo + afinação), antes do bônus de palavras. |
| **Separação de fontes** | Técnica de IA que divide uma música em faixas, como voz e instrumental. |
| **Semitom** | Menor intervalo entre duas notas na música ocidental; uma oitava tem 12 semitons. |
