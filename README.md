# TFT Real-Time Coach

Asistente táctico en tiempo real para **Teamfight Tactics** diseñado para convivir limpiamente con **Riot Vanguard**:

- **PC Gamer:** OBS Studio captura la ventana con **Windows Graphics Capture** (sin inyección/memoria) y la envía por red local (SRT).
- **Laptop:** Recibe el stream, detecta cambios en regiones clave (`1366x768`), extrae estado vía OCR local (`RapidOCR`) + datos del Set (`CommunityDragon`), evalúa reglas tácticas y envía consejos hablados por **Discord Voice TTS** (`edge-tts`).

## Inicio rápido (en la Laptop)

```powershell
cd tft-coach
uv sync --extra dev
copy .env.example .env
```

### Probar offline con una captura de pantalla (Dry-Run)
```powershell
uv run tft-calibrate --input mi_captura_1366x768.png --export-json rois_1366x768.json
uv run tft-coach --source mi_captura_1366x768.png --dry-run --save-debug-crops
```

### Correr en vivo con OBS + Discord TTS
Consulta la guía paso a paso en [docs/obs_setup_es.md](docs/obs_setup_es.md).
