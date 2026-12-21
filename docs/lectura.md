# Lectura local de Notre Paris

Trabaja desde el repositorio instalado con Python del proyecto. El lector no escribe archivos ni llama a servicios. En la Mac del autor se puede ejecutar así.

```bash
V="$HOME/Documents/Obsidian Vault/Notre-Paris"
PY="$HOME/dev/paris-project-watchdog/.venv/bin/python"
[[ -d "$V" ]] || V="$HOME/Documents/Obsidian Vaults/Notre-Paris"
[[ -x "$PY" ]] || PY="$HOME/dev/notre-paris-agent/.venv/bin/python"
"$PY" reader.py "$V" --echoes 4
"$PY" reader.py "$V" --find "ventana"
"$PY" reader.py "$V" --motif "El aire compartido"
"$PY" reader.py "$V" --note "La salle"
```

Sin filtro devuelve todas las frases de las notas Done. La línea identifica el párrafo fuente. La huella SHA-256 corresponde al archivo completo. Una modificación exige volver a leer la nota antes de citar. Las coincidencias de palabras normalizan mayúsculas y puntuación. No prueban un parentesco literario.

## Protocolo para Codex

1. Delimita la pregunta del autor y las notas pertinentes. Lee los pasajes en contexto y reconoce ausencias del corpus. No subas prosa, índices o identificadores privados al repositorio.
2. Distingue cita literal, observación e hipótesis. Para cada relación muestra las dos fuentes con línea y título. Incluye un caso que debilite tu lectura cuando exista.
3. Examina el movimiento corporal, la acción del espacio y el cambio de percepción. Localiza cuándo una imagen ya contiene su explicación y cuándo la reflexión la desplaza.
4. Sigue motivos, gestos singulares, silencios del diálogo y negaciones. Contrasta ritmo, continuidad temporal, tensión de la ambigüedad y detalles que caen en la postal. Conserva la extrañeza de la voz.
5. Interroga el tránsito entre vida interior y encuentro. Evita convertirlo en una conclusión universal. No completes diálogos, inventes biografía ni reescribas el manuscrito.
6. Devuelve las correspondencias más fecundas, las preguntas que dejan abiertas y el grado de certeza. No escribas en las notas originales.

## En Obsidian

Abre el grafo local de “Vasos comunicantes” con profundidad 2. Para evitar que el índice central oculte las conexiones, abre un motivo y selecciona profundidad 1. En el grafo global filtra por las carpetas de originales y Vasos. El índice de motivos se reconstruye en 10 Literary Map/Vasos. Las lecturas de pares son hipótesis editoriales condicionadas a dos pasajes. Nuevos textos aportan evidencia y ecos de manera automática. Nuevas hipótesis requieren lectura. El antiguo Literary Map.md se conserva como referencia histórica.
