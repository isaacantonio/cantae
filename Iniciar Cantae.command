#!/bin/bash
# Inicia o servidor do Cantaê! no Mac e abre o navegador. Feche esta janela para parar.
cd "$(dirname "$0")" || exit 1

URL="http://127.0.0.1:8765"
export PATH="$HOME/.cantae/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
PY="$HOME/.cantae/venv/bin/python"
[ -x "$PY" ] || PY="$(pwd)/.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "O Cantaê! ainda não foi instalado: abra antes o \"Instalar Cantae.command\" desta pasta."
  [ -t 0 ] && read -r -p "Aperte Enter para fechar."
  exit 1
fi

no_ar() { curl -fs -o /dev/null --max-time 1 "$URL/api/config"; }
abrir() { open -a "Google Chrome" "$URL" 2>/dev/null || open "$URL"; }

if no_ar; then
  echo "O Cantaê! já está rodando."
  [ "$CANTAE_LAN" = "1" ] && echo "Para usar o celular, feche a janela do servidor que está aberta e abra este atalho de novo."
  abrir
  exit 0
fi

# Abre o navegador quando o servidor responder.
( for _ in $(seq 60); do no_ar && break; sleep 0.5; done; abrir ) &

echo "Cantaê! rodando em $URL  (feche esta janela para parar)"
[ "$CANTAE_LAN" = "1" ] && echo "Modo celular: se o Mac perguntar sobre conexões de entrada ou rede local, permita."
# caffeinate: o Mac não dorme nem apaga a tela enquanto o Cantaê! está aberto.
exec caffeinate -di "$PY" -m cantae
