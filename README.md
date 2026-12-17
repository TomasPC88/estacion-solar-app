# Estación solar

Muestra el **porcentaje de batería** de tu estación solar híbrida junto al reloj,
con una ventana de detalles y un aviso cuando la batería baja del 20 %.

![Bandeja](docs/bandeja.png)

## Instalar

1. Descarga el último `estacion-solar_X.Y.Z_all.deb` de
   [Releases](https://github.com/TomasPC88/estacion-solar-app/releases/latest).
2. Dale **doble clic** y pulsa *Instalar* (o `sudo apt install ./estacion-solar_*.deb`).
3. Conecta la estación por USB y cierra e inicia sesión (o abre *Estación solar* desde el menú).

Funciona en Linux Mint, Ubuntu, Debian y derivados.

**En Cinnamon (Linux Mint)** añade el applet al panel una vez: clic derecho en el panel →
*Applets* → *Estación solar* → *+*. Al hacer clic muestra todos los datos en un menú como el de la
Wi-Fi o el sonido. Mientras el applet está en el panel, el icono de bandeja se oculta solo.

También hay un **desklet** para el escritorio, con el % grande, una barra de color y un
resumen en tres líneas: clic derecho en el escritorio → *Añadir desklets* → *Estación solar*.

**En otros escritorios** se usa un icono en la bandeja (AppIndicator) con el mismo menú.

Por debajo, `estacion-solar-servicio` lee la estación en segundo plano (arranca solo al iniciar
sesión) y deja los datos en `$XDG_RUNTIME_DIR/estacion-solar/estado.json`, que el applet y el
indicador solo muestran.

## Windows

1. Descarga `estacion-solar-X.Y.Z-windows.exe` de
   [Releases](https://github.com/TomasPC88/estacion-solar-app/releases/latest) y ábrelo.
   No pide permisos de administrador; Windows puede avisar de «editor desconocido» porque el
   instalador no está firmado (*Más información* → *Ejecutar de todas formas*).
2. Deja marcada la casilla **Instalar el driver del adaptador USB-serie (CH340)**: Windows pedirá
   permiso de administrador solo para ese paso. Muchos Windows no traen este driver.
3. Conecta la estación por USB: debe aparecer como «USB-SERIAL CH340 (COMx)».

El driver es el oficial de WCH (`CH341SER`, versión 4.0, certificado por Microsoft), propiedad de
su fabricante; WCH lo ofrece para distribuirlo junto con los productos que usan sus chips. Al
construir el instalador se descarga de la web de WCH y se comprueba su huella y la firma de
Microsoft. Si usas otro adaptador (CP210x, FTDI, Prolific), desmarca la casilla e instala el suyo.

Aparece un icono en la bandeja con **el número del %** sobre fondo de color (verde, ámbar por
debajo del 40 %, rojo por debajo del 20 %). Clic izquierdo: aviso con el resumen. Clic derecho:
menú con todos los datos, *Iniciar con Windows* y *Salir*. El puerto COM se detecta solo; la
configuración va en `%APPDATA%\estacion-solar\config.ini` (hay un ejemplo en la carpeta del
programa). Solo usa la biblioteca estándar de Python: no instala nada más.

En Windows 11 los iconos nuevos aparecen ocultos tras la flecha **^** de la bandeja: arrástralo a
la barra para tenerlo siempre a la vista. Si algo falla, los errores quedan en
`%LOCALAPPDATA%\estacion-solar\errores.log`.

## Equipos compatibles

Inversores híbridos con mapa de registros tipo **MUST PV1800 / PH1800** por USB
(adaptador CH340, CP210x, PL2303 o FTDI), Modbus RTU. Probado con un equipo de 24 V
en la dirección 4 a 19200 baudios. El programa **solo lee datos**: no cambia ningún ajuste.

## Configuración

Si tu equipo usa otro puerto, dirección, velocidad o tipo de batería, copia
`/usr/share/doc/estacion-solar/config.ini.ejemplo` a `~/.config/estacion-solar/config.ini`
y ajústalo. Tipos de batería: `lifepo4` (por defecto) y `plomo`.

## Desde la terminal

```bash
estacion-solar              # una lectura
estacion-solar --vigilar 10 # cada 10 s
estacion-solar --json       # para otros programas
```

## Sobre el porcentaje

El inversor no informa el % de carga. Hay dos formas de calcularlo:

- **Contando la energía (recomendado).** Pon la capacidad de tu banco en
  `capacidad_ah` (ver *Configuración*). El indicador suma la corriente que entra y sale de la
  batería, así que el % baja y sube de forma continua, sin saltos. Se pone en 100 % cuando la batería
  termina de cargar (voltaje alto con poca corriente de carga); hasta esa primera carga completa parte
  de la estimación por voltaje y lo muestra con `≈`. La cuenta se guarda en
  `~/.local/state/estacion-solar/contador.json`; si el indicador estuvo cerrado más de 10 minutos,
  vuelve a partir del voltaje. Solo el indicador lleva la cuenta: `estacion-solar` en la terminal
  muestra la del indicador.
- **Por voltaje** (si no hay capacidad configurada). En LiFePO4 la curva es casi plana y el
  inversor mide en pasos de 0,1 V, así que cada paso mueve el % entre 4 y 13 puntos y salta con el
  consumo.

## Desarrollo

```bash
python3 -m unittest -v   # pruebas
./empaquetar.sh          # genera dist/estacion-solar_<versión>_all.deb
```

Al subir una etiqueta `vX.Y.Z`, GitHub Actions construye el `.deb` y lo adjunta a la versión.
