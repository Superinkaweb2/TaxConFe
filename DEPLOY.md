# Guía de Despliegue — `tax_con_fe` (GitHub + Modal + Vercel + Supabase)

Esta guía explica exactamente **qué carpeta va a dónde** y los comandos paso a paso para publicar `tax_con_fe` en producción sin errores ni gastos innecesarios en Modal.

---

## 1. Mapa de Carpetas: qué se sube y qué NO se sube

Gracias a `.gitignore`, no tienes que borrar carpetas manualmente antes de subir a GitHub:

| Carpeta / Archivo | ¿Va a GitHub? | ¿Va a Modal (Backend)? | ¿Va a Vercel (Frontend)? |
| :--- | :---: | :---: | :---: |
| `ai_model_core/` | Sí | Sí (automático vía `modal_app.py`) | No |
| `data_pipeline/` | Sí | Sí (automático vía `modal_app.py`) | No |
| `backend/` | Sí | Sí (automático vía `modal_app.py`) | No |
| `tax_engine/` | Sí | Sí (automático vía `modal_app.py`) | No |
| `modal_app.py` | Sí | Es el archivo de entrada de Modal | No |
| `frontend/` | Sí | No | Sí (`Root Directory: frontend`) |
| `tests/`, `ARCHITECTURE.md`, `DEPLOY.md` | Sí | No | No |
| `documentos/` (archivos privados del cliente) | **NO** (ignorado) | **NO** | **NO** |
| `artifacts/` (pesos 3.4 GB y adaptadores) | **NO** (ignorado) | Vive en Volumen persistente de Modal | **NO** |
| `data/` (archivos crudos y `.jsonl` locales) | **NO** (ignorado) | Vive en Volumen persistente de Modal | **NO** |
| `.env`, `.venv/`, `frontend/node_modules/` | **NO** (ignorado) | Se reemplaza por Modal Secrets | Variables en panel de Vercel |

---

## 2. Paso 1 — Subir el repositorio a GitHub

Desde la raíz `c:\Users\Asus V16\Desktop\tax_con_fe`:

```powershell
git init
git add .
git status
```

Verifica en `git status` que **NO** aparezcan `.env`, `documentos/`, `artifacts/` ni `.venv/`. Luego haz el commit y sube a tu repositorio privado de GitHub:

```powershell
git commit -m "feat: arquitectura tax_con_fe con IA PyTorch, Supabase, Modal y frontend contable"
git branch -M main
git remote add origin https://github.com/<TU_USUARIO>/<TU_REPO>.git
git push -u origin main
```

---

## 3. Paso 2 — Desplegar el Backend + IA en Modal (desde Windows)

Usa siempre `python -m modal` con tu `.venv` activado para evitar bloqueos de Smart App Control.

1. **Instalar Modal e iniciar sesión:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   python -m pip install modal
   python -m modal setup
   ```

2. **Configurar tu archivo `.env` local (se lee automáticamente):**
   Edita `.env` con las credenciales del Supabase que quieras usar (tuyo de pruebas o el oficial del gerente):
   - `SUPABASE_REST_URL=https://<proyecto>.supabase.co/rest/v1`
   - `SUPABASE_API_KEY=<clave_supabase>`
   - `ACTIVE_ADAPTER_VERSION=v0.1`
   *(Nota: `modal_app.py` lee `.env` automáticamente al hacer deploy; no necesitas crear secrets manualmente ni subir `.env` a Git).*

3. **Descargar los pesos base (`Qwen3-1.7B`, Apache 2.0) al volumen persistente de Modal (una sola vez):**
   ```powershell
   python -m modal run modal_app.py::download_base_weights
   ```

4. **Publicar el backend en HTTPS (cuando cambies a las credenciales del gerente, solo editas `.env` y vuelves a correr este comando):**
   ```powershell
   python -m modal deploy modal_app.py
   ```

Al finalizar, Modal te mostrará una URL pública como:
`https://<tu-workspace>--tax-con-fe-fastapi-app.modal.run`

Guarda esa URL: la usarás en Vercel en el siguiente paso.

---

## 4. Paso 3 — Desplegar el Frontend en Vercel (para los 3 contadores)

1. Entra a [vercel.com](https://vercel.com), haz clic en **Add New → Project** y selecciona tu repositorio de GitHub.
2. Configura exactamente estos campos:
   - **Root Directory:** `frontend` *(muy importante: haz clic en Edit y elige `frontend`)*
   - **Framework Preset:** `Vite` (Vercel lo detecta solo)
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
3. En **Environment Variables**, agrega:
   - **Name:** `VITE_API_BASE_URL`
   - **Value:** `https://<tu-workspace>--tax-con-fe-fastapi-app.modal.run/api/v1`
4. Haz clic en **Deploy**. En ~1 minuto tendrás tu enlace HTTPS (ej. `https://tax-con-fe.vercel.app`) para compartir a los 3 contadores.

---

## 5. Paso 4 — Reentrenar un nuevo adaptador (`v0.2`) en Modal

Cuando los contadores hayan aprobado o corregido respuestas en **Curaduría HITL**, puedes entrenar y guardar la nueva versión directo en la GPU T4 de Modal con un solo comando:

```powershell
python -m modal run modal_app.py::train_adapter --batch-version v0.2 --epochs 2
```

Luego actualiza `ACTIVE_ADAPTER_VERSION=v0.2` en el secret `tax-con-fe-secrets` de Modal y vuelve a correr `python -m modal deploy modal_app.py`.

---

## 6. Optimizaciones implementadas para cuidar los \$30 gratis de Modal

1. **Separación estricta CPU vs. GPU (`modal_app.py`):**
   - `fastapi_app` corre en **CPU** (sin GPU). Subir PDFs, sincronizar las 4 URLs oficiales, ver documentos y curar en HITL **no encienden jamás la GPU T4**.
   - `TaxInferenceWorker` corre en **GPU T4** y solo se despierta cuando llega una consulta real al chat con evidencia normativa en Supabase.
2. **Apagado rápido y tope de contenedores:** `scaledown_window=45` segundos y `max_containers=1` evitan gastar crédito ocioso o multiplicar costos por tráfico simultáneo.
3. **Recorte de tokens de entrada y salida (`rag_service.py`):**
   - `top_k` por defecto `4` (máximo `6`), máximo `600` caracteres por fragmento y `max_new_tokens=220` con prompt conciso → reduce los segundos de GPU por pregunta.
4. **Caché de respuestas en CPU:** si dos contadores hacen la misma pregunta sobre los mismos fragmentos, responde al instante desde CPU sin encender la GPU.
5. **Cortocircuito sin evidencia:** si no hay normas relevantes en Supabase, responde *"Insuficiencia de evidencia normativa"* directo desde CPU (0 segundos de GPU).
