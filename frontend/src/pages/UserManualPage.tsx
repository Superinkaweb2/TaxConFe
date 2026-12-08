export function UserManualPage() {
  return (
    <section className="page-scroll">
      <div className="page-header">
        <h2>Manual de Usuario y Guía de Entrenamiento — tax_con_fe</h2>
        <p>
          Guía completa para contadores y revisores tributarios: cómo consultar, cargar normativa oficial, entrenar continuamente a la IA y entender cada término del sistema.
        </p>
      </div>

      <div className="card">
        <h3>1. ¿Qué es tax_con_fe y cómo funciona?</h3>
        <p className="manual-text">
          <strong>tax_con_fe</strong> es un asistente tributario propio especializado en normativa peruana (SUNAT, FV 621 y FV 617). A diferencia de chats genéricos de internet, no depende de APIs cerradas ni inventa normas: primero busca los artículos exactos en nuestra base normativa (Supabase) y luego redacta una orientación usando nuestro propio modelo de Inteligencia Artificial (PyTorch).
        </p>
        <div className="manual-steps">
          <div className="manual-step">
            <span className="step-num">1</span>
            <div>
              <strong>Base Normativa Oficial</strong>
              <p>Se alimenta automáticamente desde 4 portales públicos (SUNAT, El Peruano, Congreso, Gob.pe) y con los PDFs/TXT que suban los contadores.</p>
            </div>
          </div>
          <div className="manual-step">
            <span className="step-num">2</span>
            <div>
              <strong>Consulta con Evidencia</strong>
              <p>Al hacer una pregunta, el sistema recupera los fragmentos citables (Niveles 1 a 4) y muestra la respuesta junto con los textos legales exactos en paralelo.</p>
            </div>
          </div>
          <div className="manual-step">
            <span className="step-num">3</span>
            <div>
              <strong>Curaduría HITL (Entrenamiento)</strong>
              <p>Cada consulta se guarda como pendiente. Cuando el contador aprueba o corrige la respuesta, ese ejemplo pasa a entrenar la siguiente versión del modelo.</p>
            </div>
          </div>
          <div className="manual-step">
            <span className="step-num">4</span>
            <div>
              <strong>Mejora Continua Versionada</strong>
              <p>Al exportar los casos aprobados a un archivo .jsonl, el equipo entrena un nuevo adaptador (v0.1 → v0.2 → v0.3) cada vez más preciso en criterios SUNAT.</p>
            </div>
          </div>
        </div>
      </div>

      <div className="card">
        <h3>2. Regla de Oro de Privacidad y Seguridad</h3>
        <div className="alert alert-warning" style={{ marginBottom: 0 }}>
          <strong>Importante:</strong> Nunca subas estados financieros, libros contables, RUC de clientes, facturas ni montos privados en Documentos Normativos ni en las preguntas del chat. Esta herramienta de entrenamiento se alimenta exclusivamente de <strong>normativa pública peruana</strong> y <strong>consultas teóricas o anonimizadas</strong>. Además, la IA solo orienta y cita leyes: nunca calcula ni presenta declaraciones FV 621 o FV 617 sin validación humana.
        </div>
      </div>

      <div className="card">
        <h3>3. Cómo usar cada módulo paso a paso</h3>

        <div className="manual-block">
          <h4>A. Consola de Consultas (Chat Tributario)</h4>
          <ul className="manual-list">
            <li>Escribe tu consulta tributaria en la caja inferior y presiona <strong>Enter</strong> (usa <strong>Shift + Enter</strong> para saltar de línea).</li>
            <li>Sé específico: menciona el impuesto o formulario (ej. <em>FV 621</em>, <em>FV 617</em>, <em>IGV</em>, <em>prorrata casilla 173</em>, <em>Art. 56 LIR</em>, <em>no domiciliados</em>).</li>
            <li>En el <strong>panel derecho (Evidencia Normativa Rankeada)</strong> verás los artículos exactos recuperados desde Supabase. Si tienes varias respuestas en el chat, haz clic en <em>Ver evidencia en panel derecho</em> en cualquiera de ellas.</li>
            <li>Usa el selector <strong>Fragmentos (Top 3 / Top 4 / Top 6)</strong> en la esquina superior derecha para controlar cuántos párrafos legales revisa la IA (Top 4 es el equilibrio recomendado entre precisión y velocidad).</li>
            <li>Si la IA responde <strong>Evidencia insuficiente</strong>, significa que esa norma aún no está cargada en Supabase; en lugar de inventar una ley, te avisa para que la subas en <em>Documentos Normativos</em>.</li>
          </ul>
        </div>

        <div className="manual-block">
          <h4>B. Documentos Normativos (Subida en 1 clic y 4 Fuentes Oficiales)</h4>
          <ul className="manual-list">
            <li><strong>Sincronizar 4 fuentes oficiales:</strong> descarga y actualiza automáticamente documentos públicos desde <code>sunat.gob.pe</code>, <code>elperuano.pe</code>, <code>congreso.gob.pe</code> y <code>gob.pe/congreso</code>. Los documentos ya existentes se omiten automáticamente para evitar duplicados.</li>
            <li><strong>Carga rápida (Arrastra y suelta):</strong> solo arrastra uno o varios archivos PDF o TXT al recuadro punteado. No necesitas llenar formularios: el sistema detecta automáticamente el número de norma, la fuente, la fecha de vigencia y el nivel jerárquico (1 a 5).</li>
            <li><strong>Ajustes manuales (opcional):</strong> si deseas forzar un número de norma o nivel específico antes de subir un archivo, despliega el enlace <em>Ajustar metadatos manualmente</em> debajo del recuadro.</li>
          </ul>
        </div>

        <div className="manual-block">
          <h4>C. Curaduría HITL (Cómo entrenar a la IA con tus preguntas)</h4>
          <ul className="manual-list">
            <li>Cada pregunta realizada en la Consola de Consultas aparece automáticamente aquí como <strong>Pendiente de revisión</strong>.</li>
            <li>Coloca tu nombre o código en el campo <strong>Revisor (Contador)</strong> para dejar trazabilidad de auditoría.</li>
            <li>Lee la pregunta y la respuesta que dio la IA, y elige una de las 3 acciones:
              <ul>
                <li><strong>Aprobar respuesta:</strong> úsalo cuando la respuesta es técnicamente correcta y está bien sustentada.</li>
                <li><strong>Guardar corrección:</strong> edita directamente el texto en el recuadro para redactar la respuesta ideal que esperas de un especialista tributario, y luego presiona este botón. <em>Esta es la forma más efectiva de enseñarle a la IA.</em></li>
                <li><strong>Rechazar:</strong> descarta consultas mal formuladas, repetidas o irrelevantes para que no contaminen el entrenamiento.</li>
              </ul>
            </li>
            <li>En <strong>Base legal verificada</strong>, escribe las normas exactas separadas por comas (ej. <code>D.S. 055-99-EF Art. 17, Ley 29666, Informe 045-2024-SUNAT</code>).</li>
            <li>Cuando el equipo haya acumulado suficientes casos aprobados o corregidos, define la versión (ej. <code>v0.2</code>) y haz clic en <strong>Exportar aprobados a .jsonl</strong> para generar el paquete listo para reentrenar el modelo.</li>
          </ul>
        </div>
      </div>

      <div className="card">
        <h3>4. Los 5 Niveles Jerárquicos de Fuentes Normativas</h3>
        <p className="manual-text">
          Todo documento indexado se clasifica del 1 al 5 para respetar la jerarquía legal peruana y evitar citas inválidas:
        </p>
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

      <div className="card">
        <h3>5. Glosario de Términos Técnicos</h3>
        <div className="glossary-grid">
          <div className="glossary-item">
            <strong>IA Propia (PyTorch)</strong>
            <p>El código fuente de la red neuronal vive dentro de nuestro propio proyecto. No pagamos a OpenAI ni dependemos de Ollama.</p>
          </div>
          <div className="glossary-item">
            <strong>Adaptador (v0.1, v0.2...)</strong>
            <p>Archivo liviano entrenado con la técnica QLoRA que guarda el conocimiento tributario peruano aprendido de las normas y correcciones de contadores.</p>
          </div>
          <div className="glossary-item">
            <strong>RAG (Recuperación Normativa)</strong>
            <p>Mecanismo por el cual la IA busca primero los párrafos exactos en Supabase antes de redactar, garantizando cero citas inventadas.</p>
          </div>
          <div className="glossary-item">
            <strong>Chunks (Fragmentos)</strong>
            <p>Párrafos o artículos en los que se divide automáticamente cada PDF o ley para buscar con precisión la parte exacta que responde tu pregunta.</p>
          </div>
          <div className="glossary-item">
            <strong>HITL (Human-in-the-Loop)</strong>
            <p>Entrenamiento supervisado por humanos: los contadores validan y corrigen respuestas para enseñar continuamente a la IA.</p>
          </div>
          <div className="glossary-item">
            <strong>Archivo .jsonl</strong>
            <p>Formato estructurado donde se exportan las preguntas y respuestas aprobadas (una por línea) para entrenar la siguiente versión del adaptador.</p>
          </div>
          <div className="glossary-item">
            <strong>Supabase (PostgreSQL)</strong>
            <p>Base de datos en la nube que almacena las normas oficiales, los fragmentos de búsqueda y el registro de curaduría HITL.</p>
          </div>
          <div className="glossary-item">
            <strong>Cuantización 4-bit y GPU Serverless</strong>
            <p>Compresión inteligente del modelo para responder en segundos en GPU y apagar el servidor automáticamente cuando nadie consulta, minimizando costos.</p>
          </div>
          <div className="glossary-item">
            <strong>Motor Determinístico (FV 621 / 617)</strong>
            <p>Módulo matemático exacto que realizará los cruces SIRE/ERP y el cálculo de casillas; separado estrictamente de la IA generativa.</p>
          </div>
        </div>
      </div>

      <div className="card">
        <h3>6. Preguntas Frecuentes</h3>
        <div className="manual-block">
          <h4>¿Por qué la primera pregunta del día puede tardar ~15 a 25 segundos?</h4>
          <p className="manual-text">
            Para ahorrar costos en la nube, la GPU se apaga automáticamente tras 45 segundos sin consultas. La primera consulta despierta el servidor y carga el modelo; las siguientes preguntas consecutivas responden en 2 a 5 segundos.
          </p>
        </div>
        <div className="manual-block">
          <h4>¿Qué hago si dos normas se contradicen (por ejemplo, un Informe SUNAT y una RTF)?</h4>
          <p className="manual-text">
            La IA está diseñada para no tomar partido por cuenta propia: expondrá ambas posiciones con su nivel jerárquico e indicará expresamente el criterio de SUNAT para que el contador tome la decisión final.
          </p>
        </div>
      </div>
    </section>
  );
}
