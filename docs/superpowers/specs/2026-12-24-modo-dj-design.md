# Modo DJ

**Para quê:** deixar a biblioteca tocando sozinha, sem ninguém cantar (entre uma rodada e outra, por exemplo).

**O que faz:** página própria (`/dj.html`) com o reprodutor no meio e as faixas ao lado. Toca em ordem ou aleatoriamente (sem repetir até todas tocarem), recomeça no fim, pausa, volta, avança, vai para qualquer ponto e aceita clicar numa faixa. Toca com a voz original ou só o instrumental. Músicas novas entram na lista sozinhas.

**O que não faz:** não pontua, não usa microfone, não é controlado pelo celular. Um pedido feito no celular fica guardado e só começa quando a tela Jogar for aberta.

**Caminhos considerados**
- *Página nova, só no navegador (escolhido):* o servidor não muda; sair da página para o som.
- *Tela dentro de Jogar:* o DJ poderia seguir tocando ao navegar, mas mistura dois donos do som na parte mais delicada do jogo.
- *Servidor entregar voz e instrumental já somados:* um áudio só, mas exige mudar o servidor e perde o liga/desliga da voz.

**Partes:** `dj-queue.js` (o que toca agora e depois), `dj-player.js` (som: voz e instrumental começam no mesmo instante; a próxima é carregada 25 s antes do fim), `dj.js` (tela).

**Falhas:** faixa que não abre é pulada com aviso; três seguidas param o DJ com mensagem.
