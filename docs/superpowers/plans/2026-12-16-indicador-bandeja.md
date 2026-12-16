# Indicador de la estación solar — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Icono en la bandeja de Cinnamon con el % de batería y una ventana con todos los datos de la estación.

**Architecture:** `lector.py` habla Modbus y devuelve un `dict` de lectura (sin GTK, probado con un
transporte falso). `app.py` lo llama en un hilo cada 10 s y actualiza un AppIndicator, una ventana GTK3 y
avisos de libnotify. `instalar.sh` lo deja en `~/.local` con autoarranque.

**Tech Stack:** Python 3.12, PyGObject (Gtk 3.0, AyatanaAppIndicator3 0.1, Notify 0.7), `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-16-indicador-bandeja-design.md`

## Global Constraints

- Solo lectura: función Modbus 3, esclavo 4, `/dev/ttyUSB0`, 19200 8N1.
- Sin dependencias nuevas (nada de pip ni apt).
- Umbrales: ámbar < 40 %, rojo < 20 %; aviso al cruzar por debajo del 20 %.
- Sondeo cada 10 s, nunca en el hilo de la interfaz.
- Textos de la interfaz en español.

## Review Focus

1. Cable desconectado o puerto inexistente → icono «sin datos», ventana lo dice; al volver, se recupera solo.
2. Respuesta con CRC malo o incompleta → se reintenta y, si falla, cuenta como «sin respuesta», no se cuelga.
3. Batería cargando → el % lleva la marca de aproximado («≈»), no un valor engañoso.
4. Batería oscilando alrededor del 20 % → un solo aviso; se rearma al volver por encima del 25 %.
5. Permiso denegado en el puerto → mensaje claro que menciona el grupo `dialout`.

---

### Task 1: Lector Modbus y CLI

**Files:**
- Create: `estacion_solar/__init__.py`, `estacion_solar/lector.py`, `bin/estacion-solar`
- Test: `tests/test_lector.py`

**Interfaces:**
- Produces:
  - `crc16(data: bytes) -> bytes` (Modbus, little-endian)
  - `porcentaje_lifepo4(v_celda: float) -> float` — curva del script actual (2.50→0 … 3.40→100), interpolada.
  - `decodificar(inv: list[int], bat: list[int], car: list[int]) -> dict` — `inv` = 40 regs desde 25201,
    `bat` = 4 desde 25273, `car` = 10 desde 15201. Claves: `bateria_pct` (int), `bateria_v`, `bateria_a`
    (negativa = descarga, según signo de 25276), `bateria_w`, `estado` (texto), `paneles_v`, `salida_v`,
    `salida_hz`, `consumo_w`, `consumo_pct`, `temperatura_c`, `estimacion_fiable` (False si carga).
  - `class ErrorLectura(Exception)` — mensaje listo para mostrar.
  - `medir(puerto: str = "/dev/ttyUSB0") -> dict` — abre, lee los tres bloques (3 reintentos), cierra.
    `PermissionError` → `ErrorLectura` que menciona `dialout`; `FileNotFoundError` → «Estación no conectada».

- [ ] **Step 1: Tests que fallan** en `tests/test_lector.py`:
  - `crc16(bytes([4,3,0,0,0,2]))` coincide con lo calculado por el script actual.
  - `porcentaje_lifepo4(3.40) == 100`, `(2.40) == 0`, `(3.26) == 50`, `(3.31) == 75`.
  - `decodificar` con los registros reales medidos el 2026-12-16 (25205=265, 25274=6, 25276=65530,
    25273=189, 25206=1199, 25225=6000, 25215=155, 25216=9, 25233=42, 25201=2, 15205=0) da
    `bateria_v == 26.5`, `bateria_a == -6`, `estado == "con batería (sin red)"`, `estimacion_fiable is True`,
    `salida_hz == 60.0`.
  - Mismos registros con 25276=6 → `bateria_a == 6` y `estimacion_fiable is False`.
  - `medir("/dev/no-existe")` lanza `ErrorLectura` con «no conectada».
- [ ] **Step 2:** `python3 -m unittest -v` → FAIL (módulo no existe).
- [ ] **Step 3:** Implementar `lector.py` moviendo la lógica de `~/.local/bin/estacion-solar`; validar
  función y CRC de cada respuesta. `bin/estacion-solar` = CLI actual (`--json`, `--vigilar`) importando el módulo.
- [ ] **Step 4:** `python3 -m unittest -v` → PASS; `bin/estacion-solar` contra el equipo imprime una lectura.
- [ ] **Step 5:** Commit «Lector Modbus y CLI».

### Task 2: Indicador de bandeja y ventana

**Files:**
- Create: `estacion_solar/app.py`, `estacion_solar/presentacion.py`, `bin/estacion-solar-indicador`
- Test: `tests/test_presentacion.py`

**Interfaces:**
- Consumes: `medir`, `ErrorLectura` de Task 1.
- Produces:
  - `presentacion.etiqueta(d: dict | None) -> str` — «93 %», «≈95 %» si no fiable, «sin datos» si `None`.
  - `presentacion.nivel(pct: int) -> str` — `"bien" | "medio" | "bajo"` (≥40, 20–39, <20).
  - `presentacion.class Avisador` con `debe_avisar(pct: int) -> bool` — True al bajar de 20, se rearma ≥25.
  - `app.main()` — arranca indicador.

- [ ] **Step 1: Tests que fallan:** `etiqueta` en los tres casos; `nivel(40)=="bien"`, `nivel(39)=="medio"`,
  `nivel(19)=="bajo"`; `Avisador` con secuencia 30,19,18,21,19,26,19 → avisa en 19, no en 18/21/19, avisa tras 26→19.
- [ ] **Step 2:** `python3 -m unittest -v` → FAIL.
- [ ] **Step 3:** Implementar `presentacion.py`; luego `app.py`: `AyatanaAppIndicator3.Indicator` con
  `set_label`, icono temático por nivel (`battery-full-symbolic` / `battery-low-symbolic` /
  `battery-caution-symbolic`, `battery-missing-symbolic` sin datos); menú con «Ver detalles» y «Salir»;
  ventana `Gtk.Window` con una cuadrícula de etiquetas (Batería, Paneles, Salida, Consumo, Estado,
  Temperatura, Última lectura) y línea de error; hilo `threading` que llama a `medir` cada 10 s y entrega
  con `GLib.idle_add`; `Notify` cuando `Avisador.debe_avisar`.
- [ ] **Step 4:** Tests PASS; lanzar `bin/estacion-solar-indicador`, ver el % junto al reloj y la ventana con datos reales.
- [ ] **Step 5:** Commit «Indicador de bandeja».

### Task 3: Instalación, README y GitHub

**Files:**
- Create: `instalar.sh`, `estacion-solar.desktop`, `README.md`, `.gitignore`

- [ ] **Step 1:** `instalar.sh` copia el paquete a `~/.local/share/estacion-solar`, enlaza los dos `bin/` en
  `~/.local/bin`, instala el `.desktop` en `~/.local/share/applications` y `~/.config/autostart`.
- [ ] **Step 2:** Ejecutarlo; `~/.local/bin/estacion-solar` sigue funcionando; el `.desktop` valida con
  `desktop-file-validate`.
- [ ] **Step 3:** README en español: qué hace, requisitos (`dialout`), instalar, límites de la estimación.
- [ ] **Step 4:** Commit; `gh repo create TomasPC88/estacion-solar-app --private --source . --push`.
