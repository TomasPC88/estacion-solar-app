# Estación solar

Muestra el **porcentaje de batería** de tu estación solar híbrida junto al reloj,
con una ventana de detalles y un aviso cuando la batería baja del 20 %.

![Bandeja](docs/bandeja.png)

## Instalar

1. Descarga el último `estacion-solar_X.Y.Z_all.deb` de
   [Releases](https://github.com/TomasPC88/estacion-solar-app/releases/latest).
2. Dale **doble clic** y pulsa *Instalar* (o `sudo apt install ./estacion-solar_*.deb`).
3. Conecta la estación por USB y cierra e inicia sesión (o abre *Estación solar* desde el menú).

Funciona en Linux Mint, Ubuntu, Debian y derivados. En Cinnamon se ve el % junto al icono;
en otros escritorios usa la bandeja de AppIndicator.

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

El inversor no informa el % de carga: se **estima a partir del voltaje**, corregido por la
corriente. En LiFePO4 la curva es muy plana, así que puede desviarse unos 10 puntos, y
mientras carga se muestra como aproximado (`≈`).

## Desarrollo

```bash
python3 -m unittest -v   # pruebas
./empaquetar.sh          # genera dist/estacion-solar_<versión>_all.deb
```

Al subir una etiqueta `vX.Y.Z`, GitHub Actions construye el `.deb` y lo adjunta a la versión.
