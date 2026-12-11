export function UserManualPage() {
  return (
    <section className="page-scroll">
      <div className="page-header">
        <h2>Manual de Usuario — Tax Con Fe</h2>
        <p>
          Guía práctica para contadores y revisores tributarios: cómo realizar consultas, cargar normativa oficial y enseñar al asistente con tus validaciones.
        </p>
      </div>

      <div className="card">
        <h3>1. ¿Qué es Tax Con Fe y cómo funciona?</h3>
        <p className="manual-text">
          <strong>Tax Con Fe</strong> es un asistente tributario especializado en normativa peruana (SUNAT, FV 621 y FV 617). Antes de responder, revisa los artículos exactos de nuestra biblioteca normativa oficial y te muestra las fuentes legales en paralelo para evitar citas inventadas.
        </p>
        <div className="manual-steps">
          <div className="manual-step">
            <span className="step-num">1</span>
            <div>
              <strong>Biblioteca Normativa</strong>
              <p>Se actualiza desde 4 portales públicos (SUNAT, El Peruano, Congreso, Gob.pe) y con los PDFs/TXT que suba el equipo.</p>
            </div>
          </div>
          <div className="manual-step">
            <span className="step-num">2</span>
            <div>
              <strong>Consulta con Respaldo</strong>
              <p>Al hacer una pregunta, el asistente busca las normas citables (Niveles 1 a 4) y muestra los extractos exactos a la derecha.</p>
            </div>
          </div>
          <div className="manual-step">
            <span className="step-num">3</span>
            <div>
              <strong>Revisión de Especialistas</strong>
              <p>Cada respuesta queda registrada como pendiente. Al aprobarla o corregirla, el criterio validado queda guardado para mejorar al asistente.</p>
            </div>
          </div>
          <div className="manual-step">
            <span className="step-num">4</span>
            <div>
              <strong>Evolución Versionada</strong>
              <p>Con los casos validados por contadores se publican nuevas versiones del asistente (v0.1 → v0.2 → v0.3) cada vez más precisas.</p>
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <h3>2. Regla de Oro de Privacidad y Seguridad</h3>
        <div className="alert alert-warning" style={{ marginBottom: 0 }}>
          <strong>Importante:</strong> Nunca subas estados financieros, libros contables, RUC de clientes, facturas ni montos privados en la Biblioteca Normativa ni en las consultas. El aprendizaje del asistente se nutre exclusivamente de <strong>normativa pública peruana</strong> y <strong>consultas teóricas o anonimizadas</strong>. Además, el asistente solo orienta y cita leyes: nunca calcula ni presenta declaraciones FV 621 o FV 617 sin validación humana.
        </div>
      </div>

      <div className="card">
        <h3>3. Cómo usar cada sección paso a paso</h3>

        <div className="manual-block">
          <h4>A. Consultas Tributarias</h4>
          <ul className="manual-list">
            <li>Escribe tu consulta en la caja inferior y presiona <strong>Enter</strong> (usa <strong>Shift + Enter</strong> para saltar de línea).</li>
            <li>Sé específico: menciona el impuesto o formulario (ej. <em>FV 621</em>, <em>FV 617</em>, <em>IGV</em>, <em>prorrata casilla 173</em>, <em>Art. 56 LIR</em>, <em>no domiciliados</em>).</li>
            <li>En el panel derecho (<strong>Respaldo Normativo</strong>) verás los artículos exactos consultados. Si tienes varias respuestas en el historial, haz clic en <em>Ver respaldo legal</em> en cualquiera de ellas.</li>
            <li>Usa el selector <strong>Fuentes a revisar</strong> en la esquina superior derecha para elegir cuántos extractos legales revisa el asistente (4 fuentes es el equilibrio recomendado).</li>
            <li>Si el asistente indica <strong>Evidencia insuficiente</strong>, significa que esa norma aún no está en la biblioteca; en lugar de inventar un artículo, te avisa para que la cargues en <em>Biblioteca Normativa</em>.</li>
          </ul>
        </div>

        <div className="manual-block">
          <h4>B. Biblioteca Normativa</h4>
          <ul className="manual-list">
            <li><strong>Sincronizar 4 portales oficiales:</strong> descarga automáticamente normas tributarias públicas desde <code>sunat.gob.pe</code>, <code>elperuano.pe</code>, <code>congreso.gob.pe</code> y <code>gob.pe/congreso</code>, omitiendo duplicados.</li>
            <li><strong>Carga rápida (Arrastra y suelta):</strong> arrastra uno o varios archivos PDF o TXT al recuadro punteado. El sistema detecta automáticamente el número de norma, fuente, fecha de vigencia y nivel jerárquico (1 a 5).</li>
            <li><strong>Ajustes manuales (opcional):</strong> si deseas especificar un número de norma o nivel distinto antes de subir, despliega <em>Ajustar clasificación manualmente</em> debajo del recuadro.</li>
          </ul>
        </div>

        <div className="manual-block">
          <h4>C. Revisión y Aprendizaje (Cómo enseñar al asistente)</h4>
          <ul className="manual-list">
            <li>Cada pregunta hecha en Consultas Tributarias aparece aquí como <strong>Pendiente de revisión</strong>.</li>
            <li>Escribe tu nombre o código en <strong>Especialista Revisor</strong> para mantener trazabilidad.</li>
            <li>Evalúa la respuesta del asistente y elige una acción:
              <ul>
                <li><strong>Aprobar respuesta:</strong> cuando es técnicamente correcta y está bien sustentada.</li>
                <li><strong>Guardar corrección:</strong> edita el texto directamente con la respuesta ideal de un especialista y guarda. <em>Es la mejor forma de mejorar la precisión del asistente.</em></li>
                <li><strong>Descartar:</strong> elimina consultas repetidas o mal formuladas para no afectar el aprendizaje.</li>
              </ul>
            </li>
            <li>En <strong>Base legal verificada</strong>, coloca las normas exactas separadas por comas (ej. <code>D.S. 055-99-EF Art. 17, Ley 29666</code>).</li>
            <li>Al acumular casos validados, haz clic en <strong>Exportar casos aprobados</strong> para preparar la siguiente actualización de versión del asistente.</li>
          </ul>
        </div>
      </div>

      <div className="card">
        <h3>4. Los 5 Niveles Jerárquicos de Fuentes Normativas</h3>
        <p className="manual-text">
          Toda norma registrada se clasifica del 1 al 5 para respetar la jerarquía legal peruana y garantizar citas válidas:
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
              <td><span className="badge badge-emerald">Nivel 1</span></td>
              <td><strong>Norma vigente</strong></td>
              <td>Leyes, D.L., D.S., TUO IGV/Renta, Reglamentos, R.S. SUNAT</td>
              <td><strong>Sí</strong></td>
              <td>Máxima prioridad; prevalece sobre cualquier otro nivel.</td>
            </tr>
            <tr>
              <td><span className="badge badge-emerald">Nivel 2</span></td>
              <td><strong>Informes y oficios SUNAT</strong></td>
              <td>Informes institucionales, cartas y oficios SUNAT</td>
              <td><strong>Sí</strong></td>
              <td>Refleja el criterio administrativo vigente de SUNAT y riesgo de fiscalización.</td>
            </tr>
            <tr>
              <td><span className="badge badge-emerald">Nivel 3</span></td>
              <td><strong>RTF observancia obligatoria</strong></td>
              <td>Resoluciones del Tribunal Fiscal (JOO / precedente vinculante)</td>
              <td><strong>Sí</strong></td>
              <td>Precedente vinculante de cumplimiento obligatorio.</td>
            </tr>
            <tr>
              <td><span className="badge badge-emerald">Nivel 4</span></td>
              <td><strong>Otras RTF y casaciones</strong></td>
              <td>RTF regulares y sentencias de Casación del Poder Judicial</td>
              <td><strong>Sí</strong></td>
              <td>Criterio de defensa; solo se cita con texto confirmado.</td>
            </tr>
            <tr>
              <td><span className="badge badge-amber">Nivel 5</span></td>
              <td><strong>Señales de especialistas</strong></td>
              <td>Apuntes internos, correos, comentarios o memos</td>
              <td><strong>No</strong></td>
              <td>Solo referencia interna; bloqueado automáticamente para citas.</td>
            </tr>
          </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h3>5. Conceptos Clave de la Plataforma</h3>
        <div className="glossary-grid">
          <div className="glossary-item">
            <strong>Asistente Tributario Propio</strong>
            <p>Tecnología de inteligencia artificial propia especializada en normativa peruana, sin depender de chats genéricos externos.</p>
          </div>
          <div className="glossary-item">
            <strong>Respaldo Normativo Verificable</strong>
            <p>El asistente consulta primero las leyes registradas antes de responder y muestra los artículos exactos en el panel derecho.</p>
          </div>
          <div className="glossary-item">
            <strong>Versión del Asistente (v0.1, v0.2...)</strong>
            <p>Cada versión incorpora el conocimiento acumulado de las respuestas aprobadas y corregidas por los contadores especialistas.</p>
          </div>
          <div className="glossary-item">
            <strong>Evidencia Insuficiente</strong>
            <p>Aviso de seguridad que aparece cuando la norma consultada no existe aún en la biblioteca, evitando que el asistente invente artículos.</p>
          </div>
          <div className="glossary-item">
            <strong>Manejo de Conflictos Normativos</strong>
            <p>Si un Informe SUNAT y una RTF discrepan, el asistente expone ambas posiciones con su nivel jerárquico sin decidir por cuenta propia.</p>
          </div>
          <div className="glossary-item">
            <strong>Separación de Cálculo (FV 621 / 617)</strong>
            <p>El asistente orienta y explica normativa; los cálculos de casillas y declaraciones se ejecutan aparte con reglas exactas y aprobación humana.</p>
          </div>
        </div>
      </div>

      <div className="card">
        <h3>6. Preguntas Frecuentes</h3>
        <div className="manual-block">
          <h4>¿Por qué la primera consulta después de un rato sin uso puede tardar unos segundos más?</h4>
          <p className="manual-text">
            Cuando nadie realiza consultas, el motor del asistente entra en reposo automático. La primera consulta lo reactiva (~20 a 30 segundos) y las preguntas siguientes responden en pocos segundos.
          </p>
        </div>
        <div className="manual-block">
          <h4>¿Qué hago si falta una ley o informe reciente de SUNAT?</h4>
          <p className="manual-text">
            Entra a <strong>Biblioteca Normativa</strong>, presiona <em>Sincronizar 4 portales oficiales</em> o arrastra directamente el PDF oficial; en segundos quedará disponible para todas las consultas.
          </p>
        </div>
      </div>
    </section>
  );
}
