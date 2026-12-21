# <img src="../../docs/imagenes/iconos/uno.svg" alt="" width="44" height="44" align="absmiddle"> uno

Módulo de ejemplo uno

## Qué hace

![Captura de uno con datos de ejemplo](docs/captura.png)

Ejemplo.

## Qué NO hace
Nada más.

## Dónde corre
En la prueba.

## Depende de
<!-- dependencias:inicio -->
| Qué | Tipo | Obligatorio | Versión | Para qué |
|---|---|---|---|---|
| avisos | módulo | sí | — | para recibir avisos |
| python3 | runtime | sí | ≥ 3.9 | correr el script |
| ffmpeg | apt | no | — | video |
| pytest | pip | sí | 8.3.4 | tests |
| ws | npm | sí | 8.18.0 | sockets |
| nginx | docker | sí | 1.27.3 | servir |
| lib | cdn | sí | 1.0.0 | https://cdn.ejemplo/lib@1.0.0.js |
<!-- dependencias:fin -->

## Instalar
```
<!-- instalacion:inicio -->
**A mano, paso a paso** (es lo que hace `bash instalar.sh uno`, sobre una Debian 13 recién instalada):

```bash
# Primero el módulo 'avisos', que este necesita:
bash instalar.sh avisos
# apt
sudo apt-get update && sudo apt-get install -y --no-install-recommends python3 ca-certificates curl xz-utils python3-pip python3-venv gnupg
# node
case "$(uname -m)" in
  x86_64)  F=node-v22.24.0-linux-x64.tar.xz; S=d97f6cf3dcda8aac8401ffc168b0e6b6debb387a10816752e40e4bc88de33fa2 ;;
  aarch64) F=node-v22.24.0-linux-arm64.tar.xz; S=2c80687029b236cb3db838be270e061391b6cee0bf32ac9aa303a3f15c405152 ;;
  *) F=; S= ;;
esac
T="$(mktemp)" && [ -n "$F" ] && curl -fsSL "https://nodejs.org/dist/v22.24.0/$F" -o "$T" && echo "$S  $T" | sha256sum -c - && sudo mkdir -p /usr/local && sudo tar -xJf "$T" -C /usr/local --strip-components=1 --no-same-owner && rm -f "$T" || { echo "No se instaló Node: falló la arquitectura, la descarga o el sha256." >&2; rm -f "$T"; false; }
# docker
if docker compose version 2>/dev/null | grep -Eq "version v?[2-9]"; then
  echo "docker compose v2 ya está instalado"
else
  K="$(mktemp)" && curl -fsSL https://download.docker.com/linux/debian/gpg -o "$K" \
  && G="$(mktemp -d)" && gpg --batch --quiet --homedir "$G" --import "$K" && gpg --batch --quiet --homedir "$G" --export 9DC858229FC7DD38854AE2D88D81803C0EBFCD88 > "$K.gpg" && [ "$(gpg --show-keys --with-colons "$K.gpg" | grep -c "^pub:")" = 1 ] && [ "$(gpg --show-keys --with-colons "$K.gpg" | awk -F: '/^fpr:/ {print $10; exit}')" = "9DC858229FC7DD38854AE2D88D81803C0EBFCD88" ] \
  && sudo install -m 0755 -d /etc/apt/keyrings \
  && sudo install -m 0644 "$K.gpg" /etc/apt/keyrings/docker.gpg \
  && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null \
  && sudo apt-get update && sudo apt-get install -y --no-install-recommends docker-ce docker-ce-cli containerd.io docker-compose-plugin \
  && rm -rf "$K" "$K.gpg" "$G" \
  || { echo "No se instaló Docker: la clave no coincide con la huella fijada o falló un paso." >&2; rm -rf "$K" "$K.gpg" "$G"; false; }
fi
sudo systemctl enable --now docker
sudo usermod -aG docker $USER
# pip
sudo mkdir -p /opt/ayunka/uno && sudo python3 -m venv /opt/ayunka/uno/venv && sudo /opt/ayunka/uno/venv/bin/pip install pytest==8.3.4
# npm
(cd modulos/uno && npm ci)
# imagen
sudo docker pull nginx:1.27.3
# el instalador del módulo
sudo bash modulos/uno/instalar.sh
```
<!-- instalacion:fin -->

## esto es código, no un encabezado
```

## Configurar
Sin configuración.

## Probar que funciona
Correr los tests.

## Desinstalar
Borrar la carpeta.

## Problemas conocidos
Ninguno.
