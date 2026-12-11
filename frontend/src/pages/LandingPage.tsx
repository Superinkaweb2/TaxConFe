import { useState } from "react";
import { useAppAuth } from "../auth/AuthBridge";
import {
  BanShieldIcon,
  BrandMarkIcon,
  CheckShieldIcon,
  CopyIcon,
  FileStampIcon,
  GavelIcon,
  LandmarkIcon,
  MenuIcon,
  MoonIcon,
  ScaleIcon,
  SunIcon
} from "../components/Icons";
import { useTheme } from "../theme/ThemeContext";

const INTERACTIVE_CASES = [
  {
    id: "sire",
    tab: "SIRE · RCE",
    casilla: "FV 621 · Cas. 107 / 108",
    question: "SUNAT me propone en el RCE una factura que no reconozco como compra de la empresa. ¿La elimino?",
    answer:
      "No. Los comprobantes propuestos por SUNAT no se eliminan del RCE: se excluyen. Solo se eliminan los comprobantes que agregó manualmente el propio contribuyente. Las notas de crédito de la propuesta no pueden excluirse.",
    excerpt:
      "Resolución de Superintendencia N° 112-2021 y 040-2022/SUNAT: la exclusión retira el comprobante del cálculo del crédito fiscal propuesto dejando trazabilidad en el historial del periodo.",
    norm: "R.S. 112-2021 y 040-2022/SUNAT",
    level: "Nivel 2 · Criterio SUNAT",
    validation: "Validar que el comprobante excluido no sume en 107/108 y registrar motivo en bitácora."
  },
  {
    id: "renta",
    tab: "Renta 303 / 328",
    casilla: "FV 621 · Cas. 303 y 328",
    question: "En el pago a cuenta mensual de Renta, ¿aplico primero el saldo a favor (303) o el crédito por ITAN (328)?",
    answer:
      "Debe imputarse obligatoriamente primero el saldo a favor del ejercicio anterior (casilla 303) y, solo después de agotarlo, el crédito por Impuesto Temporal a los Activos Netos - ITAN (casilla 328).",
    excerpt:
      "Artículo 55 del Reglamento de la LIR (D.S. N° 122-94-EF): establece el orden de prelación obligatorio contra los pagos a cuenta mensuales de tercera categoría.",
    norm: "D.S. N° 122-94-EF · Art. 55",
    level: "Nivel 1 · Norma vigente",
    validation: "Respetar el orden de prelación del Art. 55 RLIR para evitar observaciones de SUNAT."
  },
  {
    id: "nodom",
    tab: "No Domiciliados",
    casilla: "FV 617 ↔ FV 621",
    question: "¿Cómo se vincula el IGV por utilización de servicios de no domiciliados con el crédito fiscal del FV 621?",
    answer:
      "Las retenciones de Renta a no domiciliados (Art. 56 LIR, CDI o Decisión 578 CAN) se declaran en el FV 617. El IGV por utilización de servicios se paga con boleta FV 1662 (código 1041) y da derecho a crédito fiscal en las casillas 107/108 del FV 621 en el mes de pago.",
    excerpt:
      "Artículos 56 y 76 del TUO de la LIR (D.S. N° 179-2004-EF) y Art. 18 del TUO del IGV: el crédito fiscal nace con el pago efectivo mediante boleta FV 1662 código 1041.",
    norm: "D.S. N° 179-2004-EF · Arts. 56 y 76",
    level: "Nivel 1 · Norma vigente",
    validation: "Verificar vigencia de certificado de residencia (CDI) y constancia de pago 1662."
  },
  {
    id: "prorrata",
    tab: "Prorrata 173",
    casilla: "FV 621 · Casilla 173",
    question: "Si tengo ventas gravadas y no gravadas en el mismo mes, ¿cómo calculo la prorrata del crédito fiscal?",
    answer:
      "Se calcula el coeficiente dividiendo las operaciones gravadas más exportaciones de los últimos 12 meses (incluyendo el mes que se declara) entre el total de operaciones de esos 12 meses, aplicándolo a las compras mixtas (casillas 110/111).",
    excerpt:
      "Artículo 23 del TUO de la Ley del IGV (D.S. N° 055-99-EF) y numeral 6.2 del Art. 6 del Reglamento: el coeficiente de prorrata se determina en base a los últimos doce (12) meses.",
    norm: "D.S. N° 055-99-EF · Art. 23",
    level: "Nivel 1 · Norma vigente",
    validation: "Aplicar solo sobre compras de destino común (mixto), no sobre compras exclusivas gravadas."
  }
];

const FIVE_LEVELS = [
  {
    id: "nivel-1",
    weight: 5,
    short: "Nivel 1",
    title: "Norma Vigente Oficial",
    citable: true,
    tag: "Máxima prioridad · Citable",
    summary: "Leyes del Congreso, Decretos Legislativos, Decretos Supremos, TUO del IGV, TUO y Reglamento del Impuesto a la Renta, Código Tributario y Resoluciones de Superintendencia.",
    example: "D.S. N° 055-99-EF (TUO del IGV), D.S. N° 179-2004-EF (TUO LIR), R.S. 112-2021/SUNAT.",
    behavior: "Prevalece siempre sobre cualquier otro nivel. Es el sustento principal obligatorio de toda respuesta."
  },
  {
    id: "nivel-2",
    weight: 4,
    short: "Nivel 2",
    title: "Informes y Oficios SUNAT",
    citable: true,
    tag: "Criterio administrativo · Citable",
    summary: "Informes institucionales, cartas, oficios y orientaciones oficiales publicadas por SUNAT.",
    example: "Informe N° 052-2018-SUNAT/7T0000, Informe N° 000037-2024-SUNAT/7T0000, Ayuda oficial FV 621.",
    behavior: "Refleja el criterio vigente de SUNAT para advertir con claridad la contingencia real ante una fiscalización."
  },
  {
    id: "nivel-3",
    weight: 3,
    short: "Nivel 3",
    title: "RTF de Observancia Obligatoria",
    citable: true,
    tag: "Precedente vinculante · Citable",
    summary: "Resoluciones del Tribunal Fiscal publicadas como Jurisprudencia de Observancia Obligatoria (JOO) en el MEF y El Peruano.",
    example: "Acuerdos de Sala Plena y RTF JOO publicadas en el portal oficial del Tribunal Fiscal.",
    behavior: "Precedente vinculante de cumplimiento obligatorio tanto para SUNAT como para el propio Tribunal Fiscal."
  },
  {
    id: "nivel-4",
    weight: 2,
    short: "Nivel 4",
    title: "Otras RTF y Casaciones",
    citable: true,
    tag: "Criterio de defensa · Citable",
    summary: "Resoluciones regulares del Tribunal Fiscal y sentencias de Casación del Poder Judicial.",
    example: "RTF de salas especializadas y Casaciones de la Corte Suprema en materia tributaria.",
    behavior: "Sirven como respaldo técnico y criterio de defensa; se citan únicamente cuando el texto oficial está confirmado."
  },
  {
    id: "nivel-5",
    weight: 0,
    short: "Nivel 5",
    title: "Señales de Especialistas",
    citable: false,
    tag: "Uso interno · Bloqueado para citas",
    summary: "Apuntes internos, comentarios de asesores, correos de estudio o notas de trabajo sin valor normativo.",
    example: "Notas operativas internas del estudio contable o recordatorios de revisión.",
    behavior: "Nunca citable por el asistente. Se excluye automáticamente para garantizar cero respuestas sin respaldo legal."
  }
];

function renderLevelIcon(id: string) {
  switch (id) {
    case "nivel-1":
      return <LandmarkIcon size={19} />;
    case "nivel-2":
      return <FileStampIcon size={19} />;
    case "nivel-3":
      return <GavelIcon size={19} />;
    case "nivel-4":
      return <ScaleIcon size={19} />;
    default:
      return <BanShieldIcon size={19} />;
  }
}

type LegalFilter = "all" | "621" | "617" | "juris";

const LEGAL_CARDS: Array<{
  category: LegalFilter;
  code: string;
  title: string;
  desc: string;
}> = [
  {
    category: "621",
    code: "D.S. N° 055-99-EF · Ley 29666",
    title: "TUO del IGV y Crédito Fiscal",
    desc: "Tasa 18%, requisitos sustanciales y formales (Arts. 18 y 19), prorrata 12 meses (casilla 173) y exportaciones."
  },
  {
    category: "621",
    code: "D.S. 179-2004-EF · D.S. 122-94-EF",
    title: "Impuesto a la Renta y Pagos a Cuenta",
    desc: "Orden de imputación Art. 55 (casilla 303 antes que ITAN 328), coeficiente, suspensión y saldos a favor."
  },
  {
    category: "621",
    code: "R.S. 112-2021 · 040-2022/SUNAT · D.Leg. 1669",
    title: "SIRE (RCE / RVIE) y Comprobantes",
    desc: "Exclusiones vs. eliminaciones en propuesta RCE, códigos de inconsistencia, detracciones, percepciones y SSCO."
  },
  {
    category: "617",
    code: "CDI · Decisión 578 CAN · FV 1662 (1041)",
    title: "No Domiciliados y FV 617",
    desc: "Tasas Art. 56 LIR, convenios para evitar la doble imposición, certificados de residencia y amarre al FV 621."
  },
  {
    category: "juris",
    code: "MEF · Gob.pe Tribunal Fiscal · RTF y JOO",
    title: "Jurisprudencia del Tribunal Fiscal",
    desc: "Precedentes de observancia obligatoria (Nivel 3) y criterios de defensa en RTF y Casaciones (Nivel 4)."
  },
  {
    category: "juris",
    code: "SUNAT · El Peruano · Congreso · SBS",
    title: "Informes SUNAT y Normativa SBS",
    desc: "Criterios institucionales publicados por SUNAT, Diario Oficial El Peruano y tipos de cambio oficiales SBS."
  }
];

const MARQUEE_ITEMS = [
  "SUNAT · Legislación e Informes",
  "D.S. N° 055-99-EF · TUO del IGV",
  "Diario Oficial El Peruano",
  "D.S. N° 179-2004-EF · TUO LIR",
  "Tribunal Fiscal · Portal MEF",
  "R.S. 112-2021/SUNAT · SIRE",
  "Congreso de la República",
  "D.S. N° 122-94-EF · Art. 55 RLIR",
  "Decisión 578 CAN y CDI",
  "SBS · Tipos de Cambio y Normativa",
  "Tribunal Fiscal · Gob.pe",
  "D.Leg. 1669 · Crédito Fiscal"
];

const FAQ_ITEMS = [
  {
    q: "¿Puede inventar artículos, informes o resoluciones cuando no sabe algo?",
    a: "No. Antes de redactar revisa únicamente las normas citables (Niveles 1 a 4) registradas en la biblioteca. Si falta evidencia suficiente, declara expresamente Evidencia insuficiente para que subas la norma oficial."
  },
  {
    q: "¿Cómo maneja contradicciones entre SUNAT y el Tribunal Fiscal?",
    a: "Nunca toma partido por cuenta propia: expone ambas posiciones con su nivel jerárquico (Nivel 2 SUNAT frente a Nivel 3 o 4 Tribunal Fiscal) para que el contador evalúe el riesgo con transparencia."
  },
  {
    q: "¿Los libros contables o RUC de mis clientes se usan para entrenar al asistente?",
    a: "Jamás. Existe separación estricta: el aprendizaje se alimenta únicamente de normativa pública peruana y consultas teóricas o anonimizadas validadas por especialistas."
  },
  {
    q: "¿Presenta o paga declaraciones en SUNAT automáticamente?",
    a: "No. Tax Con Fe es un apoyo de criterio y verificación profesional. Ninguna declaración FV 621 o FV 617 se presenta sin revisión y aprobación humana del contador responsable."
  }
];

export function LandingPage() {
  const { auth0Configured, error, login, signup } = useAppAuth();
  const { theme, toggleTheme } = useTheme();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [activeCaseId, setActiveCaseId] = useState(INTERACTIVE_CASES[0].id);
  const [showExcerpt, setShowExcerpt] = useState(false);
  const [copiedDemo, setCopiedDemo] = useState(false);
  const [activeLevelIdx, setActiveLevelIdx] = useState(0);
  const [showConflictDemo, setShowConflictDemo] = useState(false);
  const [legalFilter, setLegalFilter] = useState<LegalFilter>("all");
  const [monthlyQueries, setMonthlyQueries] = useState(45);
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const currentCase =
    INTERACTIVE_CASES.find((item) => item.id === activeCaseId) ?? INTERACTIVE_CASES[0];
  const currentLevel = FIVE_LEVELS[activeLevelIdx];
  const hoursSaved = Math.round((monthlyQueries * 18) / 60);
  const visibleLegalCards =
    legalFilter === "all"
      ? LEGAL_CARDS
      : LEGAL_CARDS.filter((c) => c.category === legalFilter);

  async function handleCopyDemo() {
    const text = `Consulta: ${currentCase.question}\n\nOrientación Tax Con Fe:\n${currentCase.answer}\n\nBase Legal: ${currentCase.norm} (${currentCase.level})`;
    try {
      await navigator.clipboard.writeText(text);
      setCopiedDemo(true);
      window.setTimeout(() => setCopiedDemo(false), 1800);
    } catch {
    }
  }

  return (
    <div className="tcf-landing">
      <header className="tcf-nav">
        <div className="tcf-container tcf-nav-inner">
          <a href="#inicio" className="tcf-brand">
            <BrandMarkIcon size={44} className="tcf-brand-svg" />
            <div className="tcf-brand-text">
              <strong>Tax Con Fe</strong>
              <span>Criterio Tributario · Perú</span>
            </div>
          </a>

          <nav className={`tcf-nav-links ${mobileNavOpen ? "open" : ""}`}>
            <a href="#simulador" onClick={() => setMobileNavOpen(false)}>Casos reales</a>
            <a href="#niveles" onClick={() => setMobileNavOpen(false)}>Los 5 niveles</a>
            <a href="#bases" onClick={() => setMobileNavOpen(false)}>Bases legales</a>
            <a href="#alcance" onClick={() => setMobileNavOpen(false)}>Alcance</a>
            <a href="#faq" onClick={() => setMobileNavOpen(false)}>Preguntas</a>
          </nav>

          <div className="tcf-nav-actions">
            <button
              type="button"
              className="icon-btn"
              onClick={toggleTheme}
              title={theme === "dark" ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
              aria-label={theme === "dark" ? "Cambiar a modo claro" : "Cambiar a modo oscuro"}
            >
              {theme === "dark" ? <SunIcon size={17} /> : <MoonIcon size={17} />}
            </button>
            <button type="button" className="tcf-btn-ghost hide-mobile" onClick={login}>
              Iniciar sesión
            </button>
            <button type="button" className="tcf-btn-solid" onClick={signup}>
              Crear cuenta
            </button>
            <button
              type="button"
              className="icon-btn mobile-only"
              onClick={() => setMobileNavOpen((prev) => !prev)}
              aria-label="Abrir menú"
            >
              <MenuIcon size={20} />
            </button>
          </div>
        </div>
      </header>

      <main>
        {error && (
          <div className="tcf-container" style={{ paddingTop: 20 }}>
            <div className="alert alert-error">{error}</div>
          </div>
        )}

        <section id="inicio" className="tcf-hero">
          <div className="tcf-container tcf-hero-grid">
            <div className="tcf-hero-copy animate-fade-up">
              <div className="tcf-pill-badge">
                <ScaleIcon size={14} />
                <span>Especializado en FV 621 y FV 617 · Normativa Peruana</span>
              </div>

              <h1>
                Criterio tributario con respaldo <em>verificable</em> en cada cierre mensual.
              </h1>

              <p className="tcf-hero-lead">
                <strong>Tax Con Fe</strong> acompaña a contadores y estudios contables en Perú. Consulta 7 portales oficiales antes de responder, respeta la jerarquía legal de 5 niveles y te entrega el artículo exacto junto a cada orientación.
              </p>

              <div className="tcf-hero-ctas">
                <button type="button" className="tcf-btn-solid tcf-btn-lg" onClick={signup}>
                  <span>{auth0Configured ? "Crear cuenta gratis" : "Entrar a la plataforma"}</span>
                  <span aria-hidden="true">→</span>
                </button>
                <button type="button" className="tcf-btn-outline tcf-btn-lg" onClick={login}>
                  Ya tengo cuenta
                </button>
              </div>

              <div className="tcf-hero-facts">
                <div>
                  <strong>+80</strong>
                  <span>Criterios FV 621 / 617 verificados</span>
                </div>
                <div>
                  <strong>7 portales</strong>
                  <span>SUNAT, MEF, El Peruano, SBS y Congreso</span>
                </div>
                <div>
                  <strong>5 niveles</strong>
                  <span>Jerarquía legal · Cero inventos</span>
                </div>
              </div>
            </div>

            <div id="simulador" className="tcf-sheet animate-fade-up animate-delay-1">
              <div className="sheet-header">
                <div className="sim-title">
                  <BrandMarkIcon size={20} />
                  <span>Simulador interactivo</span>
                </div>
                <span className="mono-chip">{currentCase.casilla}</span>
              </div>

              <div className="sheet-segmented" role="tablist">
                {INTERACTIVE_CASES.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    role="tab"
                    aria-selected={activeCaseId === item.id}
                    className={`sheet-seg-btn ${activeCaseId === item.id ? "active" : ""}`}
                    onClick={() => {
                      setActiveCaseId(item.id);
                      setShowExcerpt(false);
                    }}
                  >
                    {item.tab}
                  </button>
                ))}
              </div>

              <div key={currentCase.id} className="sheet-content animate-fade-up">
                <div className="sheet-question">
                  <span className="sim-label">Consulta del contador</span>
                  <p>{currentCase.question}</p>
                </div>

                <div className="sheet-answer">
                  <div className="sim-a-head">
                    <span className="sim-label">Orientación Tax Con Fe</span>
                    <span className="badge badge-emerald">{currentCase.level}</span>
                  </div>
                  <p className="sheet-answer-text">{currentCase.answer}</p>

                  {showExcerpt && (
                    <div className="sheet-excerpt animate-fade-up">
                      <span className="mono-ref">Extracto normativo citado</span>
                      <p>{currentCase.excerpt}</p>
                    </div>
                  )}

                  <div className="sheet-meta-bar">
                    <span className="mono-ref">{currentCase.norm}</span>
                    <div className="sheet-mini-actions">
                      <button
                        type="button"
                        className="sheet-action-btn"
                        onClick={() => setShowExcerpt((prev) => !prev)}
                      >
                        {showExcerpt ? "Ocultar artículo" : "Ver artículo citado"}
                      </button>
                      <button
                        type="button"
                        className="sheet-action-btn"
                        onClick={() => void handleCopyDemo()}
                      >
                        <CopyIcon size={13} />
                        <span>{copiedDemo ? "¡Copiado!" : "Copiar nota"}</span>
                      </button>
                    </div>
                  </div>

                  <div className="sheet-validation-line">
                    <CheckShieldIcon size={14} />
                    <span>{currentCase.validation}</span>
                  </div>
                </div>
              </div>

              <div className="sheet-footer">
                <span>¿Tienes una consulta real de tu estudio?</span>
                <button type="button" className="sim-cta-link" onClick={signup}>
                  Probar con tu caso →
                </button>
              </div>
            </div>
          </div>
        </section>

        <div className="tcf-marquee-wrap" aria-hidden="true">
          <div className="tcf-marquee-track">
            {[...MARQUEE_ITEMS, ...MARQUEE_ITEMS].map((item, index) => (
              <span key={`${item}-${index}`} className="tcf-marquee-item">
                <i>◆</i> {item}
              </span>
            ))}
          </div>
        </div>

        <section id="niveles" className="tcf-section">
          <div className="tcf-container">
            <div className="tcf-section-head">
              <span className="tcf-kicker">Jerarquía normativa interactiva</span>
              <h2>No toda fuente pesa igual ante SUNAT: explora los 5 niveles</h2>
              <p>
                Selecciona cada nivel para conocer qué normas abarca, cómo las prioriza Tax Con Fe y por qué los apuntes internos jamás se citan como ley.
              </p>
            </div>

            <div className="levels-interactive-shell">
              <div className="levels-selector" role="tablist">
                {FIVE_LEVELS.map((lvl, idx) => (
                  <button
                    key={lvl.id}
                    type="button"
                    role="tab"
                    aria-selected={activeLevelIdx === idx}
                    className={`level-selector-btn ${activeLevelIdx === idx ? "active" : ""} ${!lvl.citable ? "is-blocked" : ""}`}
                    onClick={() => setActiveLevelIdx(idx)}
                  >
                    <div className="level-icon-pill">{renderLevelIcon(lvl.id)}</div>
                    <div className="level-btn-copy">
                      <strong>{lvl.title}</strong>
                      <span className="level-btn-sub">
                        {lvl.short} · {lvl.citable ? "Citable" : "Bloqueado"}
                      </span>
                    </div>
                    <div className="level-meter" aria-label={`Peso jerárquico ${lvl.weight} de 5`}>
                      {[1, 2, 3, 4, 5].map((bar) => (
                        <i key={bar} className={bar <= lvl.weight ? "filled" : ""} />
                      ))}
                    </div>
                  </button>
                ))}
              </div>

              <div key={currentLevel.id} className="level-detail-panel animate-fade-up">
                <div className="level-detail-head">
                  <div className="level-detail-pill-row">
                    <div className={`level-icon-pill ${!currentLevel.citable ? "is-blocked" : ""}`}>
                      {renderLevelIcon(currentLevel.id)}
                    </div>
                    <span className="mono-chip">{currentLevel.short}</span>
                  </div>
                  <span className={`badge ${currentLevel.citable ? "badge-emerald" : "badge-amber"}`}>
                    {currentLevel.tag}
                  </span>
                </div>
                <h3>{currentLevel.title}</h3>
                <p className="level-detail-summary">{currentLevel.summary}</p>

                <div className="level-detail-cols">
                  <div className="detail-col">
                    <span>Ejemplos en Perú</span>
                    <p>{currentLevel.example}</p>
                  </div>
                  <div className="detail-col">
                    <span>Cómo actúa Tax Con Fe</span>
                    <p>{currentLevel.behavior}</p>
                  </div>
                </div>

                <div className="level-conflict-box">
                  <div className="level-conflict-top">
                    <p>
                      <strong>Ante conflictos entre SUNAT (Nivel 2) y el Tribunal Fiscal (Niveles 3–4):</strong> el asistente nunca concluye por su cuenta; expone ambas posturas con su rango legal.
                    </p>
                    <button
                      type="button"
                      className="sheet-action-btn"
                      onClick={() => setShowConflictDemo((prev) => !prev)}
                    >
                      {showConflictDemo ? "Ocultar ejemplo" : "Ver ejemplo de conflicto"}
                    </button>
                  </div>
                  {showConflictDemo && (
                    <div className="conflict-compare animate-fade-up">
                      <div className="conflict-side">
                        <span className="mono-ref">Nivel 2 · Postura SUNAT</span>
                        <p>Exige respaldo documental estricto de causalidad y fehaciencia en fiscalización inmediata.</p>
                      </div>
                      <div className="conflict-side">
                        <span className="mono-ref">Nivel 3 · RTF Observancia Obligatoria</span>
                        <p>Fija precedente vinculante sobre la valoración probatoria conjunta que SUNAT debe acatar.</p>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="bases" className="tcf-section tcf-section-tinted">
          <div className="tcf-container">
            <div className="bases-topbar">
              <div className="bases-heading-left">
                <span className="tcf-kicker">Bases legales y 7 portales oficiales</span>
                <h2>Marco tributario mensual reunido en un solo lugar</h2>
                <p>Filtra por formulario o jurisprudencia para explorar las normas que respaldan cada respuesta.</p>
              </div>
              <div className="filter-pills" role="tablist">
                <button
                  type="button"
                  className={legalFilter === "all" ? "active" : ""}
                  onClick={() => setLegalFilter("all")}
                >
                  Todas (6)
                </button>
                <button
                  type="button"
                  className={legalFilter === "621" ? "active" : ""}
                  onClick={() => setLegalFilter("621")}
                >
                  FV 621
                </button>
                <button
                  type="button"
                  className={legalFilter === "617" ? "active" : ""}
                  onClick={() => setLegalFilter("617")}
                >
                  FV 617
                </button>
                <button
                  type="button"
                  className={legalFilter === "juris" ? "active" : ""}
                  onClick={() => setLegalFilter("juris")}
                >
                  Jurisprudencia y SBS
                </button>
              </div>
            </div>

            <div className="bases-featured-row">
              <article className="bento-card bento-photo-tile">
                <img src="/images/legal-rigor.jpg" alt="Rigor normativo y jurisprudencia peruana" />
                <div className="bento-photo-overlay">
                  <span className="mono-chip">7 portales conectados</span>
                  <h3>SUNAT · El Peruano · Congreso · Gob.pe · Tribunal Fiscal MEF · SBS</h3>
                </div>
              </article>

              <article className="bento-card bento-calc-tile">
                <div className="calc-top">
                  <span className="tcf-kicker" style={{ marginBottom: 4 }}>Calculadora interactiva</span>
                  <h3>Estima cuánto tiempo ahorra tu estudio</h3>
                </div>
                <label className="calc-slider-label" htmlFor="queries-range">
                  <span>Consultas tributarias al mes:</span>
                  <strong>{monthlyQueries} consultas</strong>
                </label>
                <input
                  id="queries-range"
                  type="range"
                  min={10}
                  max={150}
                  step={5}
                  value={monthlyQueries}
                  onChange={(e) => setMonthlyQueries(Number(e.target.value))}
                  className="calc-range"
                />
                <div className="calc-result-row">
                  <div>
                    <strong>~{hoursSaved} horas / mes</strong>
                    <span>menos buscando en PDFs y redactando sustentos</span>
                  </div>
                  <button type="button" className="tcf-btn-solid" onClick={signup}>
                    Empezar →
                  </button>
                </div>
                <small className="calc-disclaimer">
                  Estimación referencial comparando búsqueda manual (~20 min) frente a consulta con respaldo inmediato (~2 min).
                </small>
              </article>
            </div>

            <div className="tcf-legal-grid">
              {visibleLegalCards.map((card) => (
                <article key={card.title} className="bento-card animate-fade-up">
                  <span className="mono-ref">{card.code}</span>
                  <h3>{card.title}</h3>
                  <p>{card.desc}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section id="alcance" className="tcf-section">
          <div className="tcf-container">
            <div className="tcf-transparency-layout">
              <div className="tcf-transparency-photo">
                <img src="/images/hero-tax-office.jpg" alt="Mesa de trabajo de estudio contable moderno" />
                <div className="transparency-caption">
                  <strong>Claridad antes de registrarte</strong>
                  <p>Te mostramos exactamente lo que ya funciona hoy y lo que estamos construyendo para tus próximos cierres.</p>
                </div>
              </div>

              <div className="tcf-transparency-cards">
                <div className="scope-card scope-now">
                  <span className="badge badge-emerald">Disponible hoy</span>
                  <h3>Asistente Normativo FV 621 / FV 617 y Aprendizaje Continuo</h3>
                  <ul>
                    <li>Consultas tributarias con extractos legales verificados en paralelo y cero citas inventadas.</li>
                    <li>Batería inicial verificada con más de 80 casuísticas reales de SIRE, IGV, Renta y CDI/CAN.</li>
                    <li>Sincronización de 7 portales oficiales y subida de PDFs en 1 clic con clasificación automática.</li>
                    <li>Historial por usuario, copiado de notas con base legal y corrección en línea.</li>
                  </ul>
                </div>

                <div className="scope-card scope-soon">
                  <span className="badge badge-amber">En desarrollo (próximas fases)</span>
                  <h3>Automatización Determinística del Cierre Mensual</h3>
                  <ul>
                    <li>Carga de registros ERP y propuestas SIRE con cruces exactos y detección de duplicados.</li>
                    <li>Semáforo de alertas tributarias (Rojo, Ámbar y Verde) vinculado al asistente normativo.</li>
                    <li>Generación de los 12 Papeles de Trabajo (PT-01 a PT-12) y borrador casilla por casilla con aprobación humana obligatoria.</li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="faq" className="tcf-section tcf-section-tinted">
          <div className="tcf-container faq-container">
            <div className="tcf-section-head">
              <span className="tcf-kicker">Preguntas frecuentes</span>
              <h2>Respuestas directas para tu estudio contable</h2>
            </div>

            <div className="tcf-faq-list">
              {FAQ_ITEMS.map((item, idx) => (
                <div key={item.q} className={`tcf-faq-item ${openFaq === idx ? "open" : ""}`}>
                  <button
                    type="button"
                    className="tcf-faq-btn"
                    onClick={() => setOpenFaq((curr) => (curr === idx ? null : idx))}
                  >
                    <span>{item.q}</span>
                    <span className="tcf-faq-sign">{openFaq === idx ? "−" : "+"}</span>
                  </button>
                  {openFaq === idx && <p className="tcf-faq-body">{item.a}</p>}
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="tcf-footer">
        <div className="tcf-container tcf-footer-inner">
          <div className="tcf-footer-brand">
            <BrandMarkIcon size={44} />
            <div>
              <strong>Tax Con Fe</strong>
              <p>
                Plataforma de apoyo tributario para contadores en Perú. Orienta y cita normativa oficial; toda declaración requiere revisión y aprobación del contador responsable.
              </p>
            </div>
          </div>
          <div className="tcf-nav-actions">
            <button type="button" className="tcf-btn-outline-dark" onClick={login}>
              Iniciar sesión
            </button>
            <button type="button" className="tcf-btn-solid" onClick={signup}>
              Crear cuenta gratis →
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}
