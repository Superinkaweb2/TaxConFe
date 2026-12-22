# Tax Con Fe — Asistente Tributario Inteligente (Perú)

**Tax Con Fe** es una plataforma web y motor de inteligencia artificial especializada en normativa tributaria peruana (**SUNAT, FV 621, FV 617, SIRE, IGV, Impuesto a la Renta, Código Tributario y Convenios CDI**). Combina búsqueda híbrida oficial sobre **7 portales del Estado peruano**, un modelo de lenguaje propio con licencia comercial **Apache 2.0 (`Qwen3-14B`)** afinado mediante **QLoRA**, y un flujo de **doble aprobación humana** para aprendizaje continuo sin alucinaciones.

---

## Características Principales

- **Consultas Tributarias con Respaldo Legal Verificable:** búsqueda híbrida (`pgvector` + Full-Text Search en español + Cross-Encoder Reranker) que analiza internamente hasta 6 extractos normativos y presenta en paralelo las **2 fuentes oficiales** más relevantes con enlaces clickeables.
- **Jerarquía Normativa de 5 Niveles:** respeta estrictamente la prelación legal peruana y jamás cita fuentes no oficiales (Nivel 5):
  1. **Nivel 1:** Normas vigentes (Leyes, D.L., D.S., TUO IGV/Renta/Código Tributario, Reglamentos, R.S. y Cronogramas SUNAT).
  2. **Nivel 2:** Informes, oficios y orientaciones institucionales SUNAT.
  3. **Nivel 3:** Resoluciones del Tribunal Fiscal de Observancia Obligatoria (JOO).
  4. **Nivel 4:** Otras Resoluciones del Tribunal Fiscal y Casaciones.
  5. **Nivel 5:** Señales internas de especialistas *(no citables)*.
- **Consultas en Tiempo Real:**
  - **Tipo de Cambio Oficial SUNAT/SBS** por fecha específica o vigente (con validación para monedas no publicadas por SUNAT como Euro, derivando a SBS).
  - **Búsqueda en vivo en Gob.pe/SUNAT** mediante la API oficial de publicaciones (`gob.pe/busquedas.json`).
  - **Sincronización automática diaria** de los 7 portales oficiales a las 7:00 a. m. (hora Perú).
- **Control de Acceso por Roles (Auth0 + Supabase):** 4 roles diferenciados (`superadmin`, `supervisor`, `ingesta` y `contador`) con flujo de **doble aprobación** (*Ingesta pre-aprueba/corrige → Supervisor otorga la aprobación definitiva para entrenamiento*).
- **Interfaz Profesional y Responsiva:** modo claro/oscuro, paneles laterales redimensionables y colapsables, buscador de historial con opción *Deshacer*, *Biblioteca Normativa* con filtros/paginación y *Manual de Usuario* adaptado por rol.

---

## Arquitectura y Stack Tecnológico

| Capa | Tecnología | Propósito |
| :--- | :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Auth0 SPA SDK | Interfaz de consultas, biblioteca normativa, revisión/curación y manual (desplegado en **Vercel**). |
| **Backend API** | FastAPI, Pydantic, HTTPX | Endpoints REST (`/consultations`, `/documents`, `/curation`, `/users`, `/tax-periods`) en **Modal CPU**. |
| **Base de Datos & RAG** | Supabase (PostgreSQL + `pgvector` HNSW + FTS `tsvector` español) | Almacenamiento de normas, chunks vectorizados (384 dims), roles y cola de curación. |
| **Embeddings & Reranker** | `fastembed` (`paraphrase-multilingual-MiniLM-L12-v2`) + `jina-reranker-v2-base-multilingual` | Recuperación semántica y reordenamiento de alta precisión en español. |
| **Motor IA Propio** | PyTorch in-repo (`ai_model_core/`) + **`Qwen3-14B` (Apache 2.0)** + QLoRA 4-bit | Generación de respuestas y entrenamiento continuo versionado (`v0.5`) en **Modal GPU L4 (24 GB)**. |
| **Ingesta y Scrapers** | Playwright (Chrome headless), BeautifulSoup, `pypdf` | Extracción de los 7 portales oficiales, TUOs completos y APIs dinámicas. |

---

## Estructura del Repositorio

```text
tax_con_fe/
├── ai_model_core/          # Motor PyTorch propio (Transformer, tokenizer/prompt, inferencia 4-bit, QLoRA trainer)
├── backend/                # API FastAPI, cliente Supabase, servicios RAG/Reranker/Curación y migraciones SQL (001-006)
├── data_pipeline/          # Scrapers de los 7 portales, crawler Playwright, búsqueda en vivo Gob.pe y chunker legal
├── frontend/               # Aplicación React + Vite + Auth0 (Consultas, Biblioteca, Revisión, Manual, Landing)
├── scripts/                # Utilidades de ingesta (TUOs, batería FF), limpieza, datasets balanceados y evaluación
├── tax_engine/             # Motor determinista de reglas tributarias para FV 621 y FV 617
├── tests/                  # Pruebas unitarias (pytest)
├── modal_app.py            # Definición serverless en Modal (FastAPI CPU, Worker GPU L4, entrenamiento, backfill y cron)
├── ARCHITECTURE.md         # Diseño técnico detallado del sistema
├── DEPLOY.md               # Guía de despliegue en Modal, Supabase, Vercel y Auth0
└── THIRD_PARTY_LICENSES.txt
```

---

## Instalación Local (Desarrollo)

### 1. Requisitos previos
- **Python 3.12+**
- **Node.js 20+** y `npm`
- Cuenta de **Supabase**, **Auth0** y **Modal** (para despliegue GPU).

### 2. Backend y entorno Python
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Copia `.env.example` a `.env` en la raíz del proyecto y completa tus variables (`SUPABASE_REST_URL`, `SUPABASE_API_KEY`, `ACTIVE_ADAPTER_VERSION=v0.5`, `PGVECTOR_EMBEDDING_DIM=384`, `ENABLE_VECTOR_EMBEDDINGS=true`).

Levantar el backend local:
```powershell
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. Base de datos (Supabase)
Ejecuta en orden las migraciones en el **SQL Editor** de Supabase:
1. `backend/db/migrations/001_initial_schema.sql`
2. `backend/db/migrations/002_supabase_setup.sql`
3. `backend/db/migrations/003_hybrid_semantic_search.sql`
4. `backend/db/migrations/004_user_roles.sql`
5. `backend/db/migrations/005_supervisor_workflow.sql`
6. `backend/db/migrations/006_hybrid_fts_pgvector.sql`

### 4. Frontend (React + Vite)
Crea `frontend/.env` con:
```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
VITE_AUTH0_DOMAIN=<tu-tenant>.us.auth0.com
VITE_AUTH0_CLIENT_ID=<tu-client-id>
```

Instala dependencias y ejecuta en desarrollo:
```powershell
cd frontend
npm install
npm run dev
```

---

## Comandos Operativos (Ingesta, Entrenamiento y Despliegue)

### Ingesta de normativa oficial y vectorización
```powershell
python scripts/ingest_core_tuos.py
python scripts/ingest_gap_norms.py
python -m modal run modal_app.py::backfill_embeddings_remote --max-rows 5000
```

### Construcción de dataset balanceado y entrenamiento QLoRA en Modal GPU `L4`
```powershell
python scripts/build_abstention_dataset.py --output-jsonl data/datasets/train_balanced_v0.5.jsonl --negative-ratio 0.12
python -m modal volume put --force tax-con-fe-artifacts data/datasets/train_balanced_v0.5.jsonl /datasets/train_balanced_v0.5.jsonl
python -m modal run modal_app.py::train_adapter --batch-version v0.5 --epochs 2 --volume-dataset /datasets/train_balanced_v0.5.jsonl
```

### Despliegue en Modal (Producción)
Si despliegas hacia una cuenta distinta a tu perfil default de Modal, carga `MODAL_TOKEN_ID` y `MODAL_TOKEN_SECRET` desde `.env` antes de desplegar:
```powershell
Get-Content .env | ForEach-Object { if ($_ -match '^(MODAL_TOKEN_ID|MODAL_TOKEN_SECRET)=(.+)$') { Set-Item "Env:$($matches[1])" $matches[2].Trim() } }
python -m modal run modal_app.py::download_base_weights
python -m modal deploy modal_app.py
```

### Pruebas y compilación
```powershell
python -m pytest tests/unit/test_ai_model_core.py -v
cd frontend
npm run build
```

---

## Seguridad, Privacidad y Licencias

- **Nunca subir credenciales a Git:** los archivos `.env` y `frontend/.env` están excluidos en `.gitignore`.
- **Aislamiento de datos contables:** queda estrictamente prohibido ingresar RUC reales de clientes, estados financieros, facturas privadas o libros contables en la *Biblioteca Normativa* o en el dataset de entrenamiento. El aprendizaje utiliza exclusivamente **normativa pública peruana** y **casos anonimizados**.
- **Licencia comercial del modelo base:** el modelo base `Qwen/Qwen3-14B` se distribuye bajo licencia **Apache 2.0** (ver `THIRD_PARTY_LICENSES.txt`).

Para instrucciones detalladas de arquitectura y despliegue paso a paso, consulta [ARCHITECTURE.md](./ARCHITECTURE.md) y [DEPLOY.md](./DEPLOY.md).
