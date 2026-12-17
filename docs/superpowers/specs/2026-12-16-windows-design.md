# Versión para Windows — diseño

## Para qué

La misma utilidad que en Linux para quien use Windows 10/11 con la estación conectada por USB:
ver el % de batería de un vistazo en la bandeja, y poder repartirla con un instalador de doble clic.

## Objetivos

- Icono en la bandeja con **el número del % dibujado dentro** (Windows no admite texto junto al icono;
  decidido por Tomás) y fondo de color: verde, ámbar < 40 %, rojo < 20 %, gris sin datos.
- Texto al pasar el ratón: «Estación solar: 60 % · 26,0 V · descargando».
- Clic izquierdo → ventana de detalles con los mismos datos que en Linux; clic derecho → menú con
  *Ver detalles*, *Iniciar con Windows* (casilla) y *Salir*.
- Aviso de Windows al bajar del 20 %, una vez por cruce (mismo `Avisador`).
- Puerto COM detectado solo por modelo de adaptador; se puede fijar en `%APPDATA%\estacion-solar\config.ini`.
- Instalador `.exe` construido por GitHub Actions y adjuntado a cada versión junto al `.deb`.

## Fuera de alcance

- Firmar el instalador (Windows SmartScreen avisará de «editor desconocido»).
- Instalar el driver del CH340 (Windows Update suele hacerlo; el README lo explica).
- Cambiar nada de la versión Linux salvo separar el acceso al puerto.

## Restricciones

- Mismo repositorio; `lector` compartido. Lo exclusivo de Windows no debe romper Linux (sin
  `import termios` en Windows, sin `pyserial` obligatorio en Linux).
- Solo lectura (función Modbus 3), como en Linux.
- No hay Windows aquí: las pruebas de Windows corren en GitHub Actions; la prueba con la estación
  real la hará Tomás en un PC con Windows.

## Enfoques considerados

1. **Python compartido + pyserial + pystray + Tkinter, empaquetado con PyInstaller e Inno Setup
   (elegido, decisión de Claude).** Reutiliza el cálculo ya probado; un solo sitio para corregir.
2. App nativa en C#/.NET (NotifyIcon). Integración y tamaño mejores, pero duplica la lógica del lector.
3. Mini ventana flotante en lugar del icono con número — descartada por Tomás.

## Decisiones de Claude

- Acceso al puerto separado en `estacion_solar/puerto.py`: implementación termios en Linux,
  pyserial en Windows. En Windows el puerto es exclusivo del sistema: si está ocupado por otro
  programa se reintenta abrir durante ~3 s antes de dar error.
- `puerto = auto` (por defecto en Windows): primer puerto cuyo VID:PID esté en la lista de la regla udev.
- Autoarranque con la clave `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.
- El instalador no pide administrador (instala en el perfil del usuario).

## Ajustes al retomarlo (2026-12-17, decisiones de Claude)

La app de Linux cambió desde este diseño: ahora un `Servicio` lee la estación, lleva la cuenta de
Ah y prepara la `vista` (etiqueta, icono, filas, resumen), y Tomás prefirió un menú a una ventana.

- **Sin ventana de Tkinter.** Clic derecho → menú nativo de Windows con una fila por dato (como el
  applet de Cinnamon), «Iniciar con Windows» y «Salir». Clic izquierdo → notificación de Windows
  con el % y el resumen de tres líneas (pystray no deja abrir el menú con el clic izquierdo).
- **Un solo proceso.** La app de bandeja ejecuta el mismo `Servicio` en un hilo; no hace falta un
  servicio aparte. Una sola instancia con un cerrojo de archivo (`msvcrt.locking` en Windows).
- **Puerto.** `lector` elige el transporte según el sistema: termios en Linux (sin cambios),
  pyserial en Windows. `puerto = auto` (por defecto en Windows) busca el primer COM cuyo VID:PID
  esté en la lista de adaptadores de la regla udev. Si el COM está ocupado, se reintenta ~3 s.
- **Rutas en Windows.** Configuración en `%APPDATA%\estacion-solar\config.ini`; cuenta de Ah y
  vista en `%LOCALAPPDATA%\estacion-solar\`.
- **Icono.** 64×64 dibujado con Pillow: cuadrado redondeado del color del nivel y el número en
  blanco; «?» en gris sin datos.

## Sin dependencias (2026-12-17, petición de Tomás)

Tomás pidió usar las menos librerías posibles. Sustituye a lo anterior donde lo contradiga:
**en tiempo de ejecución solo la biblioteca estándar** — nada de pyserial, pystray, Pillow ni
Tkinter.

- Puerto COM: API Win32 con `ctypes` (`CreateFileW`, `SetCommState`, `ReadFile`…), en
  `estacion_solar/win32/serie.py`. Adaptadores buscados en el registro con `winreg`
  (`Enum\USB` y `Enum\FTDIBUS`, cruzado con `HARDWARE\DEVICEMAP\SERIALCOMM`).
- Icono: dibujado con GDI (`win32/icono.py`). Bandeja, menú y notificaciones con
  `Shell_NotifyIconW` y una ventana oculta (`win32/bandeja.py`). Autoarranque con `winreg`.
- Errores inesperados a `%LOCALAPPDATA%\estacion-solar\errores.log`; si el sondeo se atasca más
  de 3 intervalos el icono pasa a «?».
- PyInstaller e Inno Setup solo se usan para construir el instalador en GitHub Actions.
