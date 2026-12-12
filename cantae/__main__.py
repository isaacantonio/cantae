import os

import uvicorn

from cantae.app import create_app
from cantae.remote import PORT, lan_ip


def main() -> None:
    lan = os.environ.get("CANTAE_LAN") == "1"
    host = "0.0.0.0" if lan else "127.0.0.1"
    print(f"Cantaê! rodando em http://127.0.0.1:{PORT}")
    if lan:
        print(f"Celular: abra a página Jogar e clique em 📱 Celular (rede: http://{lan_ip()}:{PORT})")
    uvicorn.run(create_app(lan=lan), host=host, port=PORT)


if __name__ == "__main__":
    main()
