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
