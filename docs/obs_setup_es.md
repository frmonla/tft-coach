# Guía de Configuración: OBS por Red (PC Gamer → Laptop) y Discord Bot

Esta guía configura la captura **sin tocar el proceso de TFT/Riot**, conviviendo limpiamente con **Vanguard**.

---

## 1. En tu PC Gamer (OBS Studio + TFT)

### A. Configuración de TFT
1. Abre TFT y entra en **Configuración → Video**.
2. Pon el modo de pantalla en **Sin bordes** (*Borderless*).
3. Verifica resolución **1366 x 768** e idioma **Español**.

### B. Captura en OBS (Sin hooks invasivos)
1. En OBS Studio, crea una escena llamada `TFT Coach`.
2. Agrega una fuente **Captura de ventana** (o *Captura de pantalla*):
   - **Ventana:** `[League of Legends.exe]: League of Legends (TM) Client` (durante partida).
   - **Método de captura:** **Windows Graphics Capture (Windows 10 1903 y superior)**.
   - *(Nunca uses Game Capture sin hook anti-cheat; WGC lee el compositor de Windows de forma segura).*
3. En **Ajustes → Video**:
   - Resolución de base y de salida: `1366x768`
   - FPS comunes: `10` o `30` (el coach solo necesita ~3 FPS, así que 10–15 FPS en OBS consume casi 0% de GPU).

### C. Envío de baja latencia por red local (SRT)
En OBS Studio (v28+ trae soporte nativo de SRT):
1. Ve a **Ajustes → Emisión** (o **Salida → Grabación → Tipo: Salida personalizada (FFmpeg)** si prefieres).
2. En **Emisión → Servicio: Personalizado**:
   - **Servidor:** `srt://IP_DE_TU_LAPTOP:9000?latency=50000`
     *(Ejemplo: `srt://192.168.1.45:9000?latency=50000`. Obtén la IP de tu laptop con `ipconfig` en PowerShell).*
3. En **Ajustes → Salida (Modo Avanzado → Emisión)**:
   - Codificador: `NVENC H.264` o `x264` (`veryfast` / `ultrafast`, `zerolatency`).
   - Control de frecuencia: `CBR`, `2500 Kbps`.
   - Intervalo de keyframes: `1 s`.
4. Inicia transmisión en OBS antes de empezar el coach en la laptop.

> **Firewall en la Laptop:** Si Windows bloquea el puerto `9000` UDP en la laptop, permite la entrada en red privada para Python/UDP 9000.

---

## 2. En tu Laptop (Calibración de ROIs en 30 segundos)

Antes de jugar una partida ranked, saca una captura en partida normal/entrenamiento (con la tienda visible) y verifica que las cajas coincidan con tus números y cartas:

```powershell
uv run tft-calibrate --input captura_tft.png --export-json rois_1366x768.json
```

Abre `debug_crops/rois_preview.png`. Si algún recuadro (`stage`, `gold`, `level`, `hp`, `shop_0..4`) quedó corrido unos píxeles, ajusta los valores normalizados (`0.0` a `1.0`) en `rois_1366x768.json` y configura en `.env`:

```env
TFT_ROIS_OVERRIDE_PATH=rois_1366x768.json
```

---

## 3. Bot de Discord + FFmpeg

1. En [Discord Developer Portal](https://discord.com/developers/applications) crea una aplicación, ve a **Bot**, activa el token y genera una URL OAuth2 con permisos `bot` (`Connect`, `Speak`, `Send Messages`).
2. Invita el bot a tu servidor privado de Discord.
3. Activa **Modo Desarrollador** en Discord (Ajustes → Avanzado) para copiar clic derecho → **Copiar ID** del canal de voz y canal de texto.
4. Instala `ffmpeg` en la laptop (requerido por `discord.py` para reproducir audio en voz):
   ```powershell
   winget install Gyan.FFmpeg
   ```
5. Rellena `.env` (copiando `.env.example`) y entra al canal de voz.
6. Ejecuta en la laptop:
   ```powershell
   uv run tft-coach
   ```
