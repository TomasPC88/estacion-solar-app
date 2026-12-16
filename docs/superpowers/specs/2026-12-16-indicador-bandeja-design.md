# Indicador de la estación solar en la bandeja — diseño

## Para qué

Ver de un vistazo el estado de la batería de la estación solar híbrida (inversor tipo MUST PV1800,
24 V, LiFePO4) sin abrir una terminal. Siempre visible junto al reloj (decidido por Tomás).

## Objetivos

- Icono en la bandeja de Cinnamon con el % de batería al lado («93 %»).
- Color según nivel: verde, ámbar < 40 %, rojo < 20 %.
- Clic → ventana pequeña con todos los datos: batería (% · V · A · W · carga/descarga),
  paneles, salida (V y Hz), consumo (W y %), estado, temperatura y hora de la última lectura.
- Lectura cada 10 s; si el equipo no responde, se indica en el icono y la ventana sin cerrarse.
- Aviso del escritorio al bajar del 20 % (una vez por cruce).
- Arranque automático al iniciar sesión.

## Fuera de alcance

- Cambiar ajustes del inversor (solo lectura, función Modbus 3).
- Contar amperios-hora: el % sigue siendo estimación por voltaje, como el script `estacion-solar`.
- Historial y gráficas.

## Restricciones

- Linux Mint 22.3 Cinnamon, X11. Sin dependencias nuevas: Python 3 + PyGObject (GTK 3,
  AyatanaAppIndicator3, Notify) ya instalados.
- Equipo en `/dev/ttyUSB0`, Modbus RTU esclavo 4, 19200 8N1. El usuario está en `dialout`.
- La lectura del puerto no debe bloquear la interfaz: se hace en un hilo.

## Enfoques considerados

1. **Python + GTK3 + AppIndicator (elegido, decisión de Claude).** Todo instalado, el icono con
   etiqueta de texto funciona en la bandeja de Cinnamon, reutiliza la lógica del script.
2. Applet nativo de Cinnamon (JavaScript). Integración más fina en el panel, pero solo vale
   para Cinnamon y la lectura serie desde JS exige un proceso auxiliar igualmente.
3. Script con `notify-send` periódico. Trivial, pero no está «siempre a la vista».

## Estructura (decisión de Claude)

- `estacion_solar/lector.py` — Modbus, decodificación y cálculo del %. Sin GTK; con pruebas.
- `estacion_solar/app.py` — indicador, ventana, sondeo en hilo, avisos.
- `bin/estacion-solar` — CLI (lo mismo que el script actual) usando `lector.py`.
- `instalar.sh` — copia a `~/.local`, crea el `.desktop` y el autoarranque.
- Repo privado `TomasPC88/estacion-solar-app`.
