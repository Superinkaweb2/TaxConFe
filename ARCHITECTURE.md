# Arquitectura Base — `tax_con_fe`

Plataforma contable-tributaria en la nube para Perú orientada a la automatización determinística de los formularios SUNAT (**FV 621 — IGV Renta Mensual** y **FV 617 — Otras Retenciones**) y a un **Orientador Tributario con Inteligencia Artificial propia** (código fuente PyTorch editable, pesos base Apache 2.0 y entrenamiento continuo supervisado por contadores).

---

## 1. Visión General y Flujo Completo

La plataforma separa de forma estricta dos carriles:

1. **Carril de Inteligencia Artificial Propia (Nivel 2 — Orientador con citas rankeadas):** opera exclusivamente en modo solo lectura y borrador. Responde consultas, explica alertas, sugiere base legal y detecta normas en conflicto con **cero citas inventadas**, nutriéndose únicamente de fuentes normativas públicas oficiales y validaciones teóricas/anonimizadas de contadores.
2. **Carril de Motor Determinístico Tributario (Nivel 1 — Automatización FV 621 / FV 617):** ejecuta cruces exactos, aplica el catálogo de reglas versionadas (`R-01` a `R-14`) y las 65 casuísticas operativas, genera los 12 Papeles de Trabajo (`PT-01` a `PT-12`) y calcula cada casilla de los formularios sin intervención de IA generativa. Ninguna declaración se presenta ni paga sin revisión y firma humana en `PT-08`.

```mermaid
flowchart LR
    subgraph FuentesPublicas["Fuentes Normativas Oficiales (Públicas)"]
        S1["sunat.gob.pe"]
        S2["elperuano.pe"]
        S3["congreso.gob.pe"]
        S4["gob.pe/congreso-de-la-republica"]
        S5["PDFs / TXT Normativos subidos por Contadores"]
    end

    subgraph DataPipeline["data_pipeline/"]
        DP1["Scrapers Modulares\n(requests + BS4 + Playwright)"]
        DP2["Extractores HTML / PDF"]
        DP3["Limpieza y Chunking Jerárquico\n(Niveles 1 a 5 + Conflictos)"]
        DP4["Constructor de Datasets .jsonl"]
    end

    subgraph Storage["PostgreSQL + pgvector"]
        DB1["normative_documents\nnormative_chunks (vector)"]
        DB2["dataset_entrenamiento\n(HITL verificado)"]
        DB3["Tablas Multi-tenant\n(Empresas, PTs, Alertas, Auditoría)"]
    end

    subgraph AICore["ai_model_core/ (PyTorch Editable)"]
        AI1["Arquitectura Transformer PyTorch\n(Compatible Qwen3-1.7B / 4B Apache 2.0)"]
        AI2["Pesos Base Apache 2.0\n(artifacts/base_weights/)"]
        AI3["Entrenamiento QLoRA\n(Local 6GB / Colab T4)"]
        AI4["Adaptadores Propios\n(artifacts/adapters/v0.1+)"]
        AI5["Inferencia Cuantizada 4-bit\n(Cero citas inventadas)"]
    end

    subgraph BackendAPI["backend/ (FastAPI)"]
        API1["Endpoints IA: Subida, Consulta RAG,\nCuraduría HITL"]
        API2["Endpoints Tributarios:\nIngesta, Cruces, PTs, Cierre"]
        API3["Seguridad Multi-tenant,\nRBAC, MFA y Bitácora Inmutable"]
    end

    subgraph Frontend["frontend/ (React + Vite — Contadores)"]
        FE1["Gestión y Subida\nde Documentos"]
        FE2["Consola de Consultas\n(Respuesta + Fuentes Rankeadas)"]
        FE3["Panel de Curaduría\n(Aprobar / Corregir / Base Legal)"]
    end

    subgraph TaxEngine["tax_engine/ (Motor Determinístico)"]
        TE1["Adaptadores ERP/SIRE/XML/Bancos\n(Contanet, SAP, Siscont, Odoo, Excel)"]
        TE2["Esquema Canónico Estándar"]
        TE3["Motor de Cruces\n(Clave 6 campos / Duplicados 4 campos)"]
        TE4["Catálogo de Reglas R-01..R-14\ny 65 Casuísticas"]
        TE5["Calculadoras FV 621 / FV 617\ny Generador PT-01..PT-12"]
    end

    S1 & S2 & S3 & S4 --> DP1 --> DP2 --> DP3
    S5 --> API1 --> DP2
    DP3 --> DB1
    DP3 --> DP4
    DB2 --> DP4 --> AI3
    AI1 & AI2 --> AI3 --> AI4
    AI1 & AI2 & AI4 --> AI5
    DB1 --> API1
    AI5 --> API1
    API1 <--> FE1 & FE2 & FE3
    FE3 --> API1 --> DB2

    TE1 --> TE2 --> TE3 --> TE4 --> TE5 --> API2 --> DB3
    API3 -.-> API1 & API2
```

---

## 2. Desacoplamiento del Núcleo de IA (`ai_model_core/`) y Ejecución Hardware

Para garantizar propiedad intelectual comercializable bajo licencia **Apache 2.0** sin depender de APIs cerradas ni motores empaquetados como Ollama, el núcleo de IA se divide en tres capas independientes:

| Capa | Ubicación | Propiedad y Control | En Git |
| :--- | :--- | :--- | :--- |
| **Código Fuente del Transformer** | `ai_model_core/` | 100% propio y editable en PyTorch puro (capas de atención GQA, RoPE, RMSNorm, SwiGLU, tokenización, cuantización 4-bit, bucle de generación y entrenamiento QLoRA estilo LitGPT). | Sí |
| **Pesos Base Lingüísticos** | `artifacts/base_weights/` | Pesos abiertos bajo licencia Apache 2.0 (`Qwen3-1.7B` o `Qwen3-4B`) descargados solo como base del idioma español y razonamiento general. | No |
| **Adaptadores Entrenados** | `artifacts/adapters/vX.Y/` | Pesos LoRA/QLoRA entrenados con normativa oficial peruana y curaduría HITL de contadores, con manifiesto JSON de métricas y versión de dataset. | No |

### Matriz de Ejecución: Windows Local (≤ 6 GB VRAM) vs. Google Colab (GPU T4 — 16 GB VRAM)

| Dimensión | Entorno Local (Windows + CUDA ≤ 6 GB VRAM) | Entorno Nube (Google Colab GPU T4 — 16 GB VRAM) |
| :--- | :--- | :--- |
| **Modelo Base Objetivo** | `Qwen3-1.7B` (Apache 2.0) | `Qwen3-4B` (Apache 2.0) |
| **Cuantización** | 4-bit NF4 con doble cuantización (`bitsandbytes`) | 4-bit NF4 (`bitsandbytes`) + cómputo `fp16` |
| **Uso Principal** | Desarrollo de arquitectura, inferencia RAG en vivo, pruebas unitarias y entrenamiento rápido de humo (`v0.1-dev`) | Entrenamiento completo QLoRA (`v0.1`, `v0.2`, ...) sobre el corpus normativo completo y datasets HITL |
| **Hiperparámetros Base** | `max_seq_len=1024`, `batch_size=1`, `grad_accum=8`, `lora_r=8`, `gradient_checkpointing=True` | `max_seq_len=2048`, `batch_size=2`, `grad_accum=8`, `lora_r=16`, `gradient_checkpointing=True` |
| **Optimizador** | `paged_adamw_8bit` | `paged_adamw_8bit` |

### Jerarquía Normativa y Regla de Cero Citas Inventadas

Cada fragmento indexado en `pgvector` exige metadatos obligatorios (`fuente`, `url`, `numero_norma`, `fecha_vigencia`, `hierarchy_level`):

1. **Nivel 1 — Norma vigente:** textos oficiales en SUNAT, El Peruano y Congreso/SPIJ. Prevalece sobre cualquier otro nivel.
2. **Nivel 2 — Informes y oficios SUNAT:** criterio administrativo vigente (riesgo reportado en informe mensual).
3. **Nivel 3 — RTF de observancia obligatoria:** precedente vinculante.
4. **Nivel 4 — Otras RTF y casaciones del Poder Judicial:** criterio de defensa; se citan únicamente con texto confirmado.
5. **Nivel 5 — Señales de especialistas:** referencia interna para búsqueda; **nunca citable** en respuestas ni entregables.

Si no existe evidencia en los niveles 1–4 o existen criterios en conflicto, el generador declara expresamente la falta de sustento o expone ambas posiciones con su nivel jerárquico, señalando el criterio de SUNAT sin concluir por cuenta propia.

---

## 3. Esquema de Base de Datos Inicial (PostgreSQL + `pgvector`) y Seguridad Multi-tenant

El esquema inicial en [001_initial_schema.sql](file:///c:/Users/Asus%20V16/Desktop/tax_con_fe/backend/db/migrations/001_initial_schema.sql) separa físicamente el dominio público de conocimiento del dominio privado multi-tenant:

### Dominio de Conocimiento Público y Entrenamiento Continuo
- `normative_documents`: catálogo de normas, informes, RTFs y documentos cargados por contadores (URL, número, vigencia desde/hasta, `hierarchy_level`, hash SHA-256).
- `normative_chunks`: fragmentos de texto con metadatos de artículo/numeral, estado de vigencia y vector `embedding` (`vector(1024)`) indexado con HNSW en `pgvector`.
- `dataset_entrenamiento`: registros generados desde el Panel de Curaduría (pregunta, IDs de chunks citados, respuesta del modelo, respuesta aprobada/corregida, base legal verificada, revisor, estado `pending`/`approved`/`rejected`, lote de exportación `.jsonl`).

### Dominio Privado Multi-tenant y Cumplimiento Tributario
- `tenants` y `companies`: aislamiento lógico estricto por cliente o grupo económico (`tenant_id` obligatorio en toda consulta y fila).
- `users`: control de acceso basado en roles (`admin`, `specialist`, `reviewer`, `client`) y cumplimiento de `mfa_enabled` obligatorio.
- `tax_periods`: periodos tributarios por empresa (`YYYY-MM`, tipo `original`/`sustitutoria`/`rectificatoria`). Las rectificatorias crean una nueva versión sin sobrescribir ni alterar periodos cerrados.
- `rule_versions`: catálogo versionado de reglas (`R-01` a `R-14` y nuevas reglas derivadas) con texto, fuente, vigencia desde/hasta y aprobador; actualizar una regla nunca recalcula periodos cerrados.
- `working_papers`: almacenamiento estructurado y trazable de `PT-01` a `PT-12` (incluyendo `PT-05b` y `PT-11b`) por periodo.
- `alerts_log`: bitácora operativa (`PT-11`) con las 7 tipologías (`valor`, `concepto`, `causalidad`, `fehaciencia`, `devengo`, `contraparte_riesgo`, `formal`), semáforo (`rojo`, `ambar`, `verde`), cifra involucrada, sustento y decisión del especialista.
- `audit_logs`: bitácora inmutable (append-only) de quién cargó, modificó o aprobó cada archivo, cifra o cierre (`PT-08`).

### Regla de Privacidad Inviolable
Los datos contables privados (`companies`, `tax_periods`, `working_papers`, `alerts_log` y archivos ERP/SIRE/Bancos de clientes) **jamás** alimentan el índice `normative_chunks` compartido ni la tabla `dataset_entrenamiento`. El entrenamiento continuo se nutre exclusivamente de las 4 fuentes públicas, documentos normativos públicos y consultas/correcciones teóricas o anonimizadas validadas por contadores.

---

## 4. Esquema Canónico Estándar y Mapeo de `PT-01..PT-12` hacia `tax_engine/`

El motor determinístico recibe siempre un **Esquema Canónico Estándar** independiente del ERP de origen (Contanet en piloto; escalable a SAP, Siscont, Odoo y Excel mediante adaptadores en `tax_engine/adapters/`).

### Reportes de Entrada y Campos Canónicos Mínimos
1. **Registro de Ventas (`CanonicalSalesRecord`)**: campos mínimos del RVIE SIRE + `cuenta_contable`, `centro_costo`, `moneda`, `tipo_cambio`, `glosa`, estado en SUNAT y referencia de NC/ND o DAM.
2. **Registro de Compras (`CanonicalPurchaseRecord`)**: campos mínimos del RCE SIRE (incluyendo importaciones DAM tipo 50, comprobantes de no domiciliados y liquidaciones de compra) + `cuenta_contable`, `centro_costo`, `moneda`, `tipo_cambio`, `glosa`, destino (`gravado`, `mixto`, `no_gravado`), constancia de detracción y estado/condición RUC/SSCO.
3. **Mayor Analítico (`CanonicalLedgerEntry`)**: cuentas de IGV (`4011`), renta/retenciones (`4017`), ventas (`70`, `75`) y gastos asociados a no domiciliados (`63` y afines).
4. **Balance de Comprobación (`CanonicalTrialBalanceRow`)**: saldos de cierre del periodo.
5. **Tesorería y Retenciones/Percepciones/Detracciones (`CanonicalBankMovement`, `CanonicalTaxCreditDoc`)**: movimientos bancarios, cuenta de detracciones del Banco de la Nación y constancias/comprobantes SOL.

### Claves de Cruce y Tolerancias
- **Cruce contra propuesta SIRE (`three_way_matcher.py`):** clave de 6 campos (`ruc_emisor + tipo_cp + serie + numero + fecha_emision + total`) con tolerancia de redondeo de **S/ 1.00** por comprobante; toda diferencia mayor genera alerta.
- **Detección de duplicados (`duplicate_detector.py`):** clave de 4 campos (`ruc_emisor + tipo_cp + serie + numero`) contra el mes actual y los **2 meses previos declarados**.

### Mapeo de Papeles de Trabajo (`PT-01` a `PT-12`) y Reglas hacia `tax_engine/`

| Papel de Trabajo | Fase | Responsabilidad en `tax_engine/` | Reglas y Casillas Asociadas |
| :--- | :---: | :--- | :--- |
| `PT-01` Integridad ERP | 1 | Cuadre de registros vs. mayor `4011`/`4017`/`70`/`75` y control de plantilla (`working_papers/generator.py`). | `R-08` |
| `PT-02` Compras vs RCE | 2 y 4 | Cruce de 3 vías (ERP vs. propuesta RCE vs. XML), inconsistencias SIRE (`341`, `307`, `320`, `324`, `325`, `326`, `346`), tasa efectiva, duplicados, no habidos/SSCO y DAM (`matching/`, `rules/`). | `R-01`, `R-02`, `R-03`, `R-04`, `R-07`, `R-09`, `R-11`, `R-13`; Casuística `C-01..C-21`; Casillas `107..122`, `178` |
| `PT-03` Ventas vs RVIE | 3 y 4 | Cruce ERP vs. RVIE y fuente operativa, NC/ND con TC original, exportaciones DAM, anticipos y retiros (`matching/`, `rules/`). | `R-03`, `R-06`; Casuística `V-01..V-14`; Casillas `100..112`, `127`, `131`, `301` |
| `PT-04` Ret-Perc-Detr | 4 y 7 | Conciliación de percepciones, retenciones de IGV/Renta, liquidaciones de compra y detracciones contra SOL (`calculators/fv621.py`, `calculators/fv617.py`). | Casuística `S-03..S-06`, `R-07`; Casillas `171/168/164`, `179/176/165`, `326/327` |
| `PT-05` Hoja PDT 621 | 7 | Determinación de IGV, cadena de arrastres al sol, pago a cuenta de Renta (`380` vs. `315` → `312`) y orden de imputación Art. 55 RLIR (saldo a favor `303` antes que ITAN `328`) (`calculators/fv621.py`). | `R-14`; Casuística `S-01..S-09`, `R-01..R-09`; Casillas `140..189`, `301..328` |
| `PT-05b` Prorrata | 7 | Cálculo del coeficiente de prorrata de 12 meses incluido el periodo (`calculators/prorrata.py`). | Casuística `C-07`; Casilla `173` y crédito mixto `110/111` |
| `PT-06` No Domiciliados | 2 y 8 | Retenciones Art. 56 LIR, CDI, CAN Decisión 578, cláusula nación más favorecida, vigencia de certificado de residencia y amarre FV 1662 código `1041` hacia `107/108` del FV 621 (`calculators/fv617.py`). | `R-12`; Casuística `N-01..N-12`; Rubros FV 617 y amarre `617 ↔ 621` |
| `PT-07` Pendientes | Todas | Registro estructurado de información requerida al cliente y seguimiento entre meses (`working_papers/generator.py`). | Seguimiento de rectificatorias y exclusiones fuera de alcance |
| `PT-08` Checklist Cierre | 10 | Validación de 33 controles de cierre y compuerta de aprobación humana (cero alertas rojas abiertas) (`working_papers/generator.py`). | Firma obligatoria antes de declarar/pagar |
| `PT-09` Bancos vs SIRE | 5 | Enlace cobros/pagos bancarios vs. comprobantes y verificación de saldo de cuenta de detracciones BN (`adapters/bank_statement.py`, `matching/`). | `R-04`, `R-05`; Casillas `185/187`, `317/319` |
| `PT-10` Matriz Grupo | 6 | Matriz emisor por receptor entre empresas vinculadas del grupo económico (`matching/group_matrix.py`). | `R-01`, `R-10` |
| `PT-11` / `PT-11b` | 9 | Bitácora de alertas (Rojo/Ámbar/Verde) y catálogo versionado de reglas `R-01` a `R-14` (`rules/catalog.py`). | Retroalimentación mensual de reglas |
| `PT-12` Consultas Públicas | 4 y 9 | Registro trazable de consultas a padrones SUNAT (RUC, SSCO, no habidos, CPE, restaurantes/hoteles, convenios MEF, Buzón SOL). | `R-09`, `R-11`, `R-12`, `R-13` |

---

## 5. Roadmap Técnico de 2 Carriles (45 Días — 3 Desarrolladores)

### Sprint Semana 1 (Días 1 a 7 — Hito Crítico)
Objetivo: núcleo PyTorch editable en repositorio, primer adaptador LoRA `v0.1` entrenado con normativa oficial peruana y frontend funcional para que contadores suban documentos, consulten y validen/corrijan respuestas.

| Desarrollador | Entregables Semana 1 |
| :--- | :--- |
| **Dev 1 (Deep Learning / PyTorch)** | Implementar arquitectura modular en `ai_model_core/`, cargador de pesos base Apache 2.0 (`Qwen3-1.7B`/`4B`), inferencia cuantizada 4-bit en local (6 GB VRAM) y entrenamiento inicial QLoRA `v0.1` en Colab T4 con evaluación de cero citas inventadas. |
| **Dev 2 (Data Pipeline + Backend)** | Implementar scrapers de las 4 URLs oficiales (`sunat.gob.pe`, `elperuano.pe`, `congreso.gob.pe`, `gob.pe/congreso-de-la-republica`), chunker jerárquico (niveles 1–5), indexación en PostgreSQL + `pgvector`, exportador `.jsonl` y API FastAPI (subida, RAG con citas rankeadas y curaduría HITL). |
| **Dev 3 (Frontend React + Vite)** | Construir las 3 vistas para contadores (`DocumentsPage`, `ConsultationsPage`, `CurationPage`) conectadas a FastAPI para habilitar subida inmediata de normativa, consulta con fragmentos en paralelo y guardado en `dataset_entrenamiento`. |

### Sprints Semanas 2 a 6 (Días 8 a 45 — Motor Determinístico y Validación Piloto)

| Periodo | Carril Motor Determinístico (`tax_engine/` + `backend/`) | Carril IA Continua (`ai_model_core/` + `data_pipeline/`) |
| :--- | :--- | :--- |
| **Semanas 2–3 (Días 8–21)** | Adaptadores Contanet, SIRE (RCE/RVIE + inconsistencias), XML/CDR; Esquema Canónico; cruces 6 campos / duplicados 4 campos; generación `PT-01` a `PT-04` y reglas `R-01..R-08`. | Reentrenamiento `v0.2` con curaduría HITL acumulada; integración de detector de normas en conflicto y soporte de explicación de alertas de `PT-11`. |
| **Semanas 4–5 (Días 22–35)** | Calculadoras FV 621 (`PT-05`, `PT-05b` prorrata, arrastres, Art. 55 RLIR) y FV 617 (`PT-06`, Art. 56 LIR, CDI/CAN, amarre FV 1662 `1041`), `PT-09` bancos, `PT-10` matriz de grupo y reglas `R-09..R-14`. | Reentrenamiento `v0.3` enfocado en convenios CDI/CAN, SSCO y casuísticas complejas (`C-16`, `C-17`, `N-04`, `N-05`); batería de 20–50 preguntas reales de FF. |
| **Semana 6 (Días 36–45)** | Integración completa `PT-07`, `PT-08` (firma y bloqueo de alertas rojas), seguridad RBAC + MFA + auditoría inmutable y validación de aceptación reproduciendo setiembre 2026 de las **9 empresas piloto**. | Congelación de adaptador candidato a producción, pruebas de latencia (< 1 min, 5 usuarios concurrentes) y validación final de cero citas inventadas. |

---

## 6. Gobernanza y Convenciones del Repositorio

- **Propiedad y Licenciamiento:** el código propio de `tax_con_fe`, las reglas tributarias y los adaptadores entrenados son propiedad comercializable; la atribución de pesos base y librerías Apache 2.0 se mantiene en [THIRD_PARTY_LICENSES.txt](file:///c:/Users/Asus%20V16/Desktop/tax_con_fe/THIRD_PARTY_LICENSES.txt).
- **Aislamiento en Git:** `.gitignore` excluye estrictamente `documentos/`, `data/`, `artifacts/`, `.env`, entornos virtuales y archivos temporales para prevenir conflictos entre los 3 desarrolladores y evitar fugas de archivos confidenciales de clientes.
- **Estándar de Código:** código fuente limpio y autodocumentado sin comentarios embebidos dentro de archivos de código; toda especificación funcional y arquitectónica reside en documentación Markdown.
