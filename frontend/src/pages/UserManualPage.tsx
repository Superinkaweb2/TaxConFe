import { useAppAuth } from "../auth/AuthBridge";

export function UserManualPage() {
  const { user } = useAppAuth();
  const isAdminStaff =
    user?.role === "superadmin" || user?.role === "supervisor" || user?.role === "ingesta";

  return (
    <section className="page-scroll">
      <div className="page-header">
        <h2>Manual de Usuario — Tax Con Fe</h2>
        <p>
          {isAdminStaff
            ? "Guía operativa para administradores, supervisores y equipo de ingesta: consultas, carga normativa y flujo de doble aprobación."
            : "Guía práctica para contadores: cómo realizar consultas tributarias, verificar el respaldo normativo y aprovechar los paneles de trabajo."}
        </p>
        <nav className="manual-toc" aria-label="Índice del manual">
          <a href="#manual-que-es" className="manual-toc-chip">1. Cómo funciona</a>
          <a href="#manual-privacidad" className="manual-toc-chip">2. Privacidad</a>
          <a href="#manual-pasos" className="manual-toc-chip">3. Guía paso a paso</a>
          <a href="#manual-niveles" className="manual-toc-chip">4. Los 5 niveles legales</a>
        </nav>
      </div>

      <div id="manual-que-es" className="card">
        <h3>1. ¿Qué es Tax Con Fe y cómo funciona?</h3>
        <p className="manual-text">
          <strong>Tax Con Fe</strong> es un asistente tributario especializado en normativa peruana (SUNAT, FV 621 y FV 617). Antes de responder, busca semánticamente los 2 extractos oficiales más relevantes y los muestra a la derecha para que siempre puedas verificar el sustento legal.
        </p>
        <div className="manual-steps">
          <div className="manual-step">
            <span className="step-num">1</span>
            <div>
              <strong>Consulta en lenguaje natural</strong>
              <p>Escribe tu duda sobre FV 621, FV 617, SIRE, IGV, Renta, cronogramas SUNAT o convenios CDI.</p>
            </div>
          </div>
          <div className="manual-step">
            <span className="step-num">2</span>
            <div>
              <strong>Respaldo Normativo en paralelo</strong>
              <p>A la derecha verás siempre las 2 fuentes oficiales más relevantes (Niveles 1 a 4) que respaldan la respuesta.</p>
            </div>
          </div>
          {isAdminStaff && (
            <>
              <div className="manual-step">
                <span className="step-num">3</span>
                <div>
                  <strong>Pre-revisión de Ingesta</strong>
                  <p>El equipo de Ingesta carga normas desde los 7 portales oficiales o PDFs/URLs y pre-aprueba o corrige respuestas hacia la cola del Supervisor.</p>
                </div>
              </div>
              <div className="manual-step">
                <span className="step-num">4</span>
                <div>
                  <strong>Aprobación Definitiva del Supervisor</strong>
                  <p>Únicamente las respuestas aprobadas por un Supervisor o Superadmin pasan al conjunto de entrenamiento del asistente.</p>
                </div>
              </div>
            </>
          )}
        </div>
      </div>

      <div id="manual-privacidad" className="card">
        <h3>2. Regla de Oro de Privacidad y Seguridad</h3>
        <div className="alert alert-warning" style={{ marginBottom: 0 }}>
          <strong>Importante:</strong> Nunca ingreses estados financieros, libros contables, RUC reales de clientes, facturas ni montos privados en tus consultas. El asistente solo orienta y cita normativa pública peruana; ninguna declaración FV 621 o FV 617 se calcula ni presenta automáticamente sin validación del contador responsable.
        </div>
      </div>

      <div id="manual-pasos" className="card">
        <h3>3. Cómo usar la plataforma paso a paso</h3>

        <div className="manual-block">
          <h4>A. Consultas Tributarias</h4>
          <ul className="manual-list">
            <li>Escribe tu consulta en la caja inferior y presiona <strong>Enter</strong> (usa <strong>Shift + Enter</strong> para saltar de línea).</li>
            <li>Indica el contexto clave (por ejemplo: <em>FV 621</em>, <em>FV 617</em>, <em>último dígito de RUC</em>, <em>periodo tributario</em>, <em>prorrata casilla 173</em> o <em>no domiciliados</em>).</li>
            <li>En el panel derecho (<strong>Respaldo Normativo</strong>) verás los 2 extractos legales exactos usados para responder.</li>
            <li>Usa el botón <strong>Copiar con base legal</strong> para pegar la orientación con sus normas directamente en tu correo o informe contable.</li>
            <li>Puedes arrastrar las <strong>barras verticales</strong> entre Historial, Chat y Respaldo Normativo para ajustar el ancho de cada columna, o usar los botones <strong>« / »</strong> para ocultar temporalmente los paneles laterales.</li>
          </ul>
        </div>

        {isAdminStaff && (
          <>
            <div className="manual-block">
              <h4>B. Biblioteca Normativa (Solo Superadmin e Ingesta)</h4>
              <ul className="manual-list">
                <li><strong>Sincronizar 7 portales oficiales:</strong> consulta SUNAT, El Peruano, Congreso, Gob.pe Congreso, Tribunal Fiscal (Gob.pe y MEF) y SBS omitiendo duplicados.</li>
                <li><strong>Carga rápida PDF / TXT:</strong> arrastra archivos normativos para clasificarlos automáticamente por número de norma, fuente, vigencia y nivel jerárquico (1 a 5).</li>
                <li><strong>Importar URL:</strong> pega cualquier enlace oficial HTML o PDF para incorporarlo directamente a la biblioteca.</li>
              </ul>
            </div>

            <div className="manual-block">
              <h4>C. Revisión y Aprendizaje (Flujo de Doble Aprobación)</h4>
              <ul className="manual-list">
                <li><strong>Admin de Ingesta:</strong> revisa las consultas pendientes, corrige si es necesario y presiona <em>Enviar a Supervisor</em>. Estas respuestas todavía no entran al entrenamiento.</li>
                <li><strong>Supervisor / Superadmin:</strong> revisa la pestaña <em>Aprobación del Supervisor</em> y otorga el visto bueno definitivo (<em>Aprobar para entrenamiento</em>) para incluir el caso en el paquete de entrenamiento.</li>
                <li><strong>Actualizar lista:</strong> recarga desde la base de datos las consultas nuevas que se hayan generado mientras tenías la pantalla abierta.</li>
              </ul>
            </div>
          </>
        )}
      </div>

      <div id="manual-niveles" className="card">
        <h3>4. Los 5 Niveles Jerárquicos de Fuentes Normativas</h3>
        <p className="manual-text">
          Toda norma registrada se clasifica del 1 al 5 para respetar la jerarquía legal peruana y garantizar citas verificables:
        </p>
        <div className="table-responsive">
          <table className="table">
            <thead>
              <tr>
                <th>Nivel</th>
                <th>Categoría</th>
                <th>Ejemplos</th>
                <th>¿Citable?</th>
                <th>Regla de uso</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td><span className="badge badge-emerald nowrap-badge">Nivel 1</span></td>
                <td><strong>Norma vigente</strong></td>
                <td>Leyes, D.L., D.S., TUO IGV/Renta, Reglamentos, R.S. y Cronogramas SUNAT</td>
                <td><strong>Sí</strong></td>
                <td>Máxima prioridad; prevalece sobre cualquier otro nivel.</td>
              </tr>
              <tr>
                <td><span className="badge badge-emerald nowrap-badge">Nivel 2</span></td>
                <td><strong>Informes y oficios SUNAT</strong></td>
                <td>Informes institucionales, cartas y orientaciones oficiales SUNAT</td>
                <td><strong>Sí</strong></td>
                <td>Criterio administrativo vigente de SUNAT para medir riesgo en fiscalización.</td>
              </tr>
              <tr>
                <td><span className="badge badge-emerald nowrap-badge">Nivel 3</span></td>
                <td><strong>RTF Observancia Obligatoria</strong></td>
                <td>Resoluciones del Tribunal Fiscal publicadas como JOO</td>
                <td><strong>Sí</strong></td>
                <td>Precedente vinculante obligatorio para SUNAT y el Tribunal Fiscal.</td>
              </tr>
              <tr>
                <td><span className="badge badge-emerald nowrap-badge">Nivel 4</span></td>
                <td><strong>Otras RTF y Casaciones</strong></td>
                <td>Resoluciones regulares del Tribunal Fiscal y Casaciones judiciales</td>
                <td><strong>Sí</strong></td>
                <td>Criterio de apoyo y defensa cuando el texto oficial está confirmado.</td>
              </tr>
              <tr>
                <td><span className="badge badge-amber nowrap-badge">Nivel 5</span></td>
                <td><strong>Señales de especialistas</strong></td>
                <td>Notas internas, opiniones o apuntes sin valor normativo</td>
                <td><strong>No</strong></td>
                <td>Nunca se cita como respaldo legal en ninguna respuesta.</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
