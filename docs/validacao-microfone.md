# Validação com a caixa de som real

Roteiro para validar o risco R-01 e os critérios de aceite. Preencha os resultados.

## Preparação

1. `uv run python -m cantae` e abrir `http://127.0.0.1:8765/mictest.html` no **Google Chrome**.
2. Preparar ao menos uma música real em **Músicas**.

## Cenário A — microfone ligado na caixa

| Teste | Como | Esperado | Resultado |
|---|---|---|---|
| Atraso | "Medir atraso" com volume alto | Valor estável (± 30 ms) em 3 medições | |
| Música sem voz | Tocar a música, ninguém canta | Indicador **Voz** em "não" na maior parte do tempo | |
| Voz | Cantar no microfone da caixa | **Voz** em "sim" e nota acompanhando | |
| Ruído | "Medir ruído" em **Configuração** | Limiar acima do nível da música sozinha | |
| Rodada em silêncio | Iniciar rodada e não cantar | Pré-pontuação baixa (CA-03) | |
| Rodada cantada | Cantar a música toda | Pré-pontuação alta e bônus de palavras > 0 | |

## Cenário B — microfone ligado no computador

| Teste | Como | Esperado | Resultado |
|---|---|---|---|
| Atraso | Microfone perto da caixa, "Medir atraso" | Valor estável | |
| Retorno da voz | Marcar "Devolver voz para a caixa" e falar | Voz sai na caixa com atraso aceitável | |
| Rodada em silêncio | Iniciar rodada e não cantar | Pré-pontuação ~0 (CA-03) | |
| Rodada cantada | Cantar a música toda | Pré-pontuação alta e bônus > 0 | |

## Gerais

| Critério | Resultado |
|---|---|
| CA-01: música por link pronta em ~1 min | |
| CA-02: rodada completa sem internet | |
| CA-04: desafinado no tempo > afinado fora do tempo | |
| CA-05: verificação de palavras < 15 s | |
| CA-06: letra sincronizada com o som da caixa | |

## Ajustes feitos em `config/scoring.json`

-
