#!/bin/sh
# Construye dist/estacion-solar_<versión>_all.deb
set -e
cd "$(dirname "$0")"
VERSION=$(python3 -c 'import estacion_solar; print(estacion_solar.__version__)')
RAIZ=$(mktemp -d)
trap 'rm -rf "$RAIZ"' EXIT
chmod 755 "$RAIZ"
LIB="$RAIZ/usr/lib/estacion-solar"

install -d "$LIB/estacion_solar" "$LIB/bin" "$RAIZ/usr/bin" "$RAIZ/DEBIAN" \
    "$RAIZ/usr/share/applications" "$RAIZ/etc/xdg/autostart" \
    "$RAIZ/usr/lib/udev/rules.d" "$RAIZ/usr/share/doc/estacion-solar" \
    "$RAIZ/usr/share/cinnamon/applets/estacion-solar@tomaspc88" \
    "$RAIZ/usr/share/cinnamon/desklets/estacion-solar-desklet@tomaspc88"
install -m 644 estacion_solar/*.py "$LIB/estacion_solar/"
install -m 755 bin/estacion-solar bin/estacion-solar-indicador bin/estacion-solar-servicio "$LIB/bin/"
ln -s ../lib/estacion-solar/bin/estacion-solar "$RAIZ/usr/bin/estacion-solar"
ln -s ../lib/estacion-solar/bin/estacion-solar-indicador "$RAIZ/usr/bin/estacion-solar-indicador"
ln -s ../lib/estacion-solar/bin/estacion-solar-servicio "$RAIZ/usr/bin/estacion-solar-servicio"
install -m 644 packaging/cinnamon/applet/estacion-solar@tomaspc88/* "$RAIZ/usr/share/cinnamon/applets/estacion-solar@tomaspc88/"
install -m 644 packaging/cinnamon/desklet/estacion-solar-desklet@tomaspc88/* "$RAIZ/usr/share/cinnamon/desklets/estacion-solar-desklet@tomaspc88/"
install -m 644 packaging/estacion-solar-servicio.desktop "$RAIZ/etc/xdg/autostart/"
install -m 644 packaging/estacion-solar.desktop "$RAIZ/usr/share/applications/"
install -m 644 packaging/estacion-solar.desktop "$RAIZ/etc/xdg/autostart/"
install -m 644 packaging/70-estacion-solar.rules "$RAIZ/usr/lib/udev/rules.d/"
install -m 644 README.md packaging/config.ini.ejemplo "$RAIZ/usr/share/doc/estacion-solar/"
install -m 644 LICENSE "$RAIZ/usr/share/doc/estacion-solar/copyright"
install -m 755 packaging/postinst packaging/postrm "$RAIZ/DEBIAN/"
printf '%s\n' /etc/xdg/autostart/estacion-solar.desktop \
    /etc/xdg/autostart/estacion-solar-servicio.desktop > "$RAIZ/DEBIAN/conffiles"

cat > "$RAIZ/DEBIAN/control" <<CONTROL
Package: estacion-solar
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Depends: python3 (>= 3.8), python3-gi, gir1.2-gtk-3.0, gir1.2-ayatanaappindicator3-0.1 | gir1.2-xapp-1.0
Recommends: gir1.2-notify-0.7
Installed-Size: $(du -sk "$RAIZ/usr" | cut -f1)
Maintainer: TomasPC88 <https://github.com/TomasPC88>
Homepage: https://github.com/TomasPC88/estacion-solar-app
Description: Porcentaje de batería de la estación solar junto al reloj
 Lee por USB (Modbus RTU) los inversores solares híbridos con mapa de
 registros tipo MUST PV1800/PH1800 y muestra el porcentaje estimado de la
 batería en la bandeja del sistema, con una ventana de detalles y un aviso
 cuando la batería baja del 20 %. Solo lee datos; no cambia ningún ajuste.
CONTROL

mkdir -p dist
fakeroot dpkg-deb --build --root-owner-group "$RAIZ" "dist/estacion-solar_${VERSION}_all.deb" >/dev/null 2>&1 \
  || dpkg-deb --build --root-owner-group "$RAIZ" "dist/estacion-solar_${VERSION}_all.deb"
echo "dist/estacion-solar_${VERSION}_all.deb"
