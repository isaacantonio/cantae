#!/bin/bash
# Instala tudo o que o Cantaê! precisa no Mac e cria os atalhos na Mesa.
# Pode ser executado de novo sem problema: o que já estiver instalado é mantido.
cd "$(dirname "$0")" || exit 1
PASTA="$(pwd)"

falhou() {
  echo
  echo "[ERRO] $1"
  echo "A instalação não terminou. Nada foi apagado; corrija o problema acima e rode de novo."
  [ -t 0 ] && read -r -p "Aperte Enter para fechar."
  exit 1
}

echo "============================================"
echo "  Cantaê! - instalação no Mac"
echo "============================================"
echo
echo "Isso pode levar de 10 a 30 minutos na primeira vez"
echo "(baixa cerca de 3 GB: Python, PyTorch e modelos de IA)."
echo

versao="$(sw_vers -productVersion)"
principal="${versao%%.*}"
[ "$(uname -m)" = "arm64" ] || falhou "O Cantaê! funciona nos Macs com chip Apple (M1 ou mais novo); este tem processador Intel."
[ "$principal" -ge 14 ] || falhou "Este Mac tem o macOS $versao; o Cantaê! precisa do macOS 14 ou mais novo."

# Arquivos vindos da internet ficam "em quarentena"; libera os desta pasta.
xattr -dr com.apple.quarantine "$PASTA" 2>/dev/null
chmod +x "$PASTA"/*.command

export PATH="$HOME/.cantae/bin:$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
export UV_PROJECT_ENVIRONMENT="$HOME/.cantae/venv"
PY="$UV_PROJECT_ENVIRONMENT/bin/python"

echo "[1/5] uv (gerenciador do Python)..."
if command -v uv >/dev/null; then
  echo "      já instalado."
else
  curl -LsSf https://astral.sh/uv/install.sh | sh || falhou "Não foi possível instalar o uv. Verifique a internet."
  command -v uv >/dev/null || falhou "O uv foi instalado, mas não foi encontrado."
fi

echo "[2/5] Python, servidor e bibliotecas de IA..."
uv sync --extra ai || falhou "A instalação das bibliotecas falhou. Verifique a internet."
uv cache prune >/dev/null 2>&1

echo "[3/5] ffmpeg (leitura e conversão de áudio)..."
if command -v ffmpeg >/dev/null; then
  echo "      já instalado."
else
  mkdir -p "$HOME/.cantae/bin"
  origem="$("$PY" -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')" || falhou "Não foi possível preparar o ffmpeg."
  ln -sf "$origem" "$HOME/.cantae/bin/ffmpeg"
  ffmpeg -version >/dev/null 2>&1 || falhou "O ffmpeg não abriu."
fi

echo "[4/5] Modelos de IA (cerca de 1 GB)..."
"$PY" -c '
from cantae.prep.lyrics_ai import _faster_whisper, _stable_ts
from cantae.prep.separate import _model
_faster_whisper(); _stable_ts(); _model()
' >/dev/null || echo "      não foi possível baixar agora; eles serão baixados no primeiro uso."

echo "[5/5] Atalhos na Mesa..."
# CANTAE_ATALHOS permite escolher outra pasta para os atalhos (usado nos testes).
MESA="${CANTAE_ATALHOS:-$HOME/Desktop}"
for nome in "Cantae" "Cantae (com celular)"; do
  atalho="$MESA/$nome.command"
  if printf '#!/bin/bash\nexec %q\n' "$PASTA/Iniciar $nome.command" > "$atalho" && chmod +x "$atalho"; then
    echo "      criado: $nome"
  else
    echo "      não foi possível criar \"$nome\"; abra o \"Iniciar $nome.command\" desta pasta."
  fi
done

if [ ! -d "/Applications/Google Chrome.app" ] && [ ! -d "$HOME/Applications/Google Chrome.app" ]; then
  echo
  echo "[AVISO] O Google Chrome não foi encontrado. O Cantaê! funciona melhor nele:"
  echo "        https://www.google.com/chrome/"
fi

echo
echo "============================================"
echo "  Pronto! Abra o atalho \"Cantae\" na Mesa."
echo "============================================"
[ -t 0 ] && read -r -p "Aperte Enter para fechar."
exit 0
