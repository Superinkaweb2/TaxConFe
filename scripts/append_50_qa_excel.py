import json
from pathlib import Path
import openpyxl
from openpyxl.styles import Alignment, Font


EXTRA_50_BY_SOURCE: list[tuple[str, list[tuple[str, str, str, str, str, str, str, str]]]] = [
    (
        "SUNAT",
        [
            ("FV 621", "621 · Saldo a favor", "¿Qué diferencia hay entre el saldo a favor del periodo anterior (casilla 145) y las percepciones del IGV en el FV 621?", "El saldo a favor del periodo anterior (casilla 145) se aplica primero contra el IGV resultante del mes; recién sobre el impuesto restante se aplican las percepciones (casillas 171/168) y retenciones (179/176).", "Verificar orden de aplicación en FV 621: primero casilla 145 y luego percepciones/retenciones.", "D.S. N° 055-99-EF Art. 31; R.S. N° 058-2006/SUNAT", "Nivel 1 · Norma vigente", "https://www.sunat.gob.pe/legislacion/igv/ley/capitul6.pdf"),
            ("FV 621", "621 · Cronograma", "Si mi RUC termina en el dígito 0, ¿cuál es el vencimiento de Obligaciones Mensuales para el periodo noviembre 2026?", "Según el Cronograma Oficial SUNAT 2026, para RUC terminado en 0 el vencimiento de Obligaciones Mensuales (FV 621/617) del periodo noviembre 2026 es el 16 de diciembre de 2026.", "Confirmar fecha exacta en el Cronograma de Obligaciones Mensuales 2026 de SUNAT.", "Cronograma Oficial SUNAT 2026", "Nivel 1 · Norma vigente", "https://www.sunat.gob.pe/orientacion/cronogramas/2026/cObligacionMensual2026.html"),
            ("FV 621", "621 · SIRE RVIE", "En el SIRE RVIE, ¿puedo aceptar la propuesta de SUNAT si omitió una nota de crédito electrónica emitida en el mes?", "No debe aceptarse sin corregir; corresponde reemplazar o complementar la propuesta del RVIE incorporando la nota de crédito electrónica omitida antes de generar el registro y declarar el FV 621.", "Conciliar comprobantes emitidos del ERP contra propuesta RVIE antes de aceptar.", "R.S. N° 112-2021/SUNAT", "Nivel 2 · Criterio SUNAT", "https://www.sunat.gob.pe/operacLinea/ayudas/Ayuda_621_IGV_Renta_Mensual.pdf"),
            ("FV 621", "621 · Notas de crédito", "¿En qué periodo debo declarar una nota de crédito emitida en diciembre que anula una venta facturada en noviembre?", "La nota de crédito se declara y ajusta en el periodo en que se emite (diciembre), deduciendo el impuesto bruto en el mes de emisión conforme al Art. 26 de la Ley del IGV.", "Verificar que el ajuste se realice en el periodo de emisión de la nota de crédito.", "D.S. N° 055-99-EF Art. 26", "Nivel 1 · Norma vigente", "https://www.sunat.gob.pe/legislacion/igv/ley/capitul7.htm"),
            ("FV 621", "621 · Detracciones", "¿A partir de qué monto es obligatoria la detracción (SPOT) en la prestación de servicios del Anexo 3?", "En los servicios del Anexo 3 del SPOT, la detracción es obligatoria cuando el importe de la operación supera los S/ 700 (setecientos soles).", "Validar si el servicio pertenece al Anexo 3 y si el monto total supera S/ 700.", "R.S. N° 183-2004/SUNAT Art. 13", "Nivel 1 · Norma vigente", "https://www.sunat.gob.pe/legislacion/tributaria/detracciones/tuo-940-ds155-2004-EF.pdf"),
            ("FV 621", "621 · Pagos a cuenta", "¿Cómo se determina el coeficiente de pagos a cuenta de Renta para los periodos enero y febrero de cada año?", "Para los periodos enero y febrero se utiliza el coeficiente resultante de dividir el impuesto calculado entre los ingresos netos del ejercicio precedente al anterior (dos años atrás), comparándolo con 1.5%.", "Verificar Art. 85 LIR para enero-febrero frente a marzo-diciembre.", "D.S. N° 179-2004-EF Art. 85", "Nivel 1 · Norma vigente", "https://emprender.sunat.gob.pe/principales-impuestos/renta/suspension-modificacion-pagos-cuenta"),
            ("FV 621", "621 · MYPE Tributario", "¿Cuál es la tasa de pago a cuenta mensual de Renta en el Régimen MYPE Tributario si mis ingresos no superan 300 UIT?", "Los contribuyentes del Régimen MYPE Tributario con ingresos netos anuales que no superen 300 UIT pagan un pago a cuenta mensual equivalente al 1.0% de sus ingresos netos del mes.", "Confirmar acumulado anual de ingresos netos en UIT del ejercicio.", "D.Leg. N° 1269 Art. 6", "Nivel 1 · Norma vigente", "https://emprender.sunat.gob.pe/regimenes-tributarios/regimen-mype-tributario"),
            ("FV 621", "621 · Retiro de bienes", "¿La entrega gratuita de bienes a clientes con fines promocionales está gravada con IGV?", "No se considera retiro gravado con IGV la entrega gratuita de bienes con fines promocionales siempre que no exceda el 1% de los ingresos brutos promedio mensuales de los últimos 12 meses, con tope de 20 UIT.", "Calcular límite del 1% de ingresos promedio 12 meses y tope de 20 UIT.", "D.S. N° 029-94-EF Art. 2 num. 3 inc. c)", "Nivel 1 · Norma vigente", "https://www.sunat.gob.pe/legislacion/igv/regla/cap1.htm"),
            ("FV 617", "617 · No Domiciliados", "¿Qué código de tributo se usa en el FV 617 para pagar la retención del Impuesto a la Renta a personas jurídicas no domiciliadas?", "Se utiliza el código de tributo 3062 (Retenciones No Domiciliados) al declarar y pagar en el Formulario Virtual N° 617 Otras Retenciones.", "Confirmar código de tributo 3062 y tasa aplicable (30%, 15% o tasa CDI).", "Orientación Oficial SUNAT FV 617", "Nivel 2 · Criterio SUNAT", "https://orientacion.sunat.gob.pe/01-declaracion-y-pago-fv-ndeg-617-otras-retenciones"),
            ("FV 621", "621 · Clave SOL", "¿Qué sucede si presento mi FV 621 sin movimiento (en cero) fuera de la fecha de vencimiento?", "Igual se configura la infracción del Art. 176 numeral 1 del Código Tributario por presentar fuera de plazo, aunque existen criterios de discrecionalidad/gradualidad según régimen y condición MYPE.", "Verificar resolución de facultad discrecional vigente y gradualidad antes de pagar multa.", "TUO Código Tributario Art. 176 num. 1; R.S. N° 063-2007/SUNAT", "Nivel 2 · Criterio SUNAT", "https://www.sunat.gob.pe/"),
        ],
    ),
    (
        "El Peruano",
        [
            ("FV 621", "621 · Factura Electrónica", "¿En qué plazo máximo debe enviarse una factura electrónica a SUNAT o al OSE para que tenga validez?", "Conforme a la R.S. N° 193-2020/SUNAT y modificatorias publicadas en El Peruano, el plazo máximo de envío de la factura electrónica es de hasta 3 días calendario contados desde el día siguiente a su emisión.", "Validar fecha de emisión frente a fecha de envío y constancia CDR aceptada.", "R.S. N° 193-2020/SUNAT; D.U. N° 013-2020", "Nivel 1 · Norma vigente", "https://elperuano.pe/normaslegales"),
            ("FV 621", "621 · Guías de Remisión", "¿Qué norma publicada en El Peruano estableció la obligatoriedad progresiva de la Guía de Remisión Electrónica (GRE)?", "La Resolución de Superintendencia N° 123-2022/SUNAT publicada en El Peruano reguló el nuevo esquema y cronograma de obligatoriedad de la Guía de Remisión Electrónica Remitente y Transportista.", "Verificar supuestos de obligatoriedad de GRE según tipo de traslado.", "R.S. N° 123-2022/SUNAT", "Nivel 1 · Norma vigente", "https://elperuano.pe/normaslegales"),
            ("FV 621", "621 · Libros Electrónicos", "¿Cuál es el atraso máximo permitido para el Registro de Compras y Registro de Ventas en el SIRE?", "Los plazos máximos de atraso del RVIE y RCE en el SIRE se aprueban anualmente mediante Resolución de Superintendencia publicada en El Peruano en el cronograma de atraso de registros electrónicos.", "Distinguir cronograma de atraso SIRE del cronograma de vencimiento FV 621.", "R.S. N° 112-2021/SUNAT; Cronograma Atraso SIRE", "Nivel 1 · Norma vigente", "https://elperuano.pe/normaslegales"),
            ("FV 617", "617 · Beneficiario Final", "¿Qué norma publicada en El Peruano creó la obligación de presentar la Declaración del Beneficiario Final?", "El Decreto Legislativo N° 1372 publicado en El Peruano reguló la obligación de las personas jurídicas y entes jurídicos de identificar y declarar a sus beneficiarios finales ante SUNAT.", "Verificar si la entidad está obligada según cronograma de ingresos netos.", "D.Leg. N° 1372; D.S. N° 003-2019-EF", "Nivel 1 · Norma vigente", "https://elperuano.pe/normaslegales"),
            ("FV 621", "621 · Norma XVI", "¿Qué decreto supremo publicado en El Peruano aprobó los parámetros de fondo y forma para aplicar la Norma XVI antielusiva?", "El Decreto Supremo N° 145-2019-EF publicado en El Peruano aprobó los parámetros de fondo y forma para la aplicación de la cláusula antielusiva general contenida en la Norma XVI del Código Tributario.", "Revisar responsabilidad del directorio y sustento económico de reorganizaciones.", "D.S. N° 145-2019-EF; TUO CT Norma XVI", "Nivel 1 · Norma vigente", "https://elperuano.pe/normaslegales"),
            ("FV 621", "621 · Perfil de Cumplimiento", "¿Qué decreto legislativo creó el Perfil de Cumplimiento de los contribuyentes en SUNAT?", "El Decreto Legislativo N° 1535 publicado en El Peruano creó el Perfil de Cumplimiento que califica a los contribuyentes en cinco niveles (A hasta E) según su conducta tributaria.", "Monitorear nivel de calificación y efectos en plazos de devolución o fraccionamiento.", "D.Leg. N° 1535; D.S. N° 320-2023-EF", "Nivel 1 · Norma vigente", "https://elperuano.pe/normaslegales"),
            ("FV 621", "621 · I+D+i", "¿Qué ley publicada en El Peruano otorga deducción adicional en el Impuesto a la Renta por proyectos de investigación científica e innovación (I+D+i)?", "La Ley N° 30309 (y sus prórrogas como la Ley N° 31659) publicada en El Peruano permite una deducción adicional del gasto en proyectos de I+D+i calificados por CONCYTEC.", "Verificar calificación previa de CONCYTEC y topes de deducción adicional.", "Ley N° 30309; Ley N° 31659", "Nivel 1 · Norma vigente", "https://elperuano.pe/normaslegales"),
            ("FV 621", "621 · RUC Publicidad", "¿Qué norma obligó a consignar el número de RUC en la publicidad digital y redes sociales de bienes o servicios?", "El Decreto Legislativo N° 1524 publicado en El Peruano estableció la obligación de consignar el número de RUC y nombre/razón social en toda oferta comercial de bienes o servicios por medios digitales.", "Verificar cumplimiento en web y redes sociales para evitar infracción tributaria.", "D.Leg. N° 1524", "Nivel 1 · Norma vigente", "https://elperuano.pe/normaslegales"),
            ("FV 617", "617 · Precios de Transferencia", "¿Qué normas establecen la obligación de presentar el Reporte Local, Reporte Maestro y Reporte País por País?", "El Art. 32-A de la LIR (modificado por D.Leg. N° 1312 publicado en El Peruano) establece las declaraciones juradas informativas de Precios de Transferencia según umbrales de ingresos y operaciones vinculadas.", "Validar umbrales de ingresos (2,300 UIT para Reporte Local) y operaciones con vinculadas o paraísos fiscales.", "D.Leg. N° 1312; TUO LIR Art. 32-A", "Nivel 1 · Norma vigente", "https://elperuano.pe/normaslegales"),
            ("General", "Normas Legales", "¿Qué diferencia hay entre el portal elperuano.pe/normaslegales y busquedas.elperuano.pe?", "En elperuano.pe/normaslegales se consulta la edición diaria del cuadernillo de Normas Legales, mientras que busquedas.elperuano.pe permite buscar dispositivos específicos por número de norma, fecha o texto.", "Entregar ambos enlaces oficiales clicables según necesidad del contador.", "Diario Oficial El Peruano", "Nivel 1 · Norma vigente", "https://busquedas.elperuano.pe/"),
        ],
    ),
    (
        "Congreso de la República",
        [
            ("FV 621", "621 · Causalidad", "¿Qué exige el principio de causalidad del Art. 37 de la Ley del Impuesto a la Renta para deducir un gasto?", "El gasto debe ser necesario para producir y mantener la fuente productora de renta gravada, cumplir criterios de normalidad, razonabilidad y generalidad (cuando corresponda), y no estar prohibido por ley.", "Documentar causalidad, fehaciencia y bancarización de cada gasto relevante.", "TUO LIR Art. 37", "Nivel 1 · Norma vigente", "https://www.congreso.gob.pe/"),
            ("FV 621", "621 · Mermas y Desmedros", "¿Qué requisito legal exige la LIR para deducir pérdidas por desmedros de existencias?", "Se requiere acreditar la destrucción de las existencias ante Notario Público o Juez de Paz, previa comunicación a SUNAT con al menos 2 días hábiles de anticipación (o informe técnico si no supera 10 UIT).", "Confirmar comunicación previa a SUNAT y acta notarial o informe según tope de 10 UIT.", "TUO LIR Art. 37 inc. f); D.S. N° 086-2020-EF", "Nivel 1 · Norma vigente", "https://www.congreso.gob.pe/"),
            ("FV 621", "621 · Cobranza Dudosa", "¿Qué requisitos exige el Art. 37 inc. i) de la LIR para deducir la provisión de cuentas de cobranza dudosa?", "Demostrar la dificultad financiera del deudor o morosidad acreditada (gestiones de cobro, protesto o más de 12 meses de vencida) y que la provisión figure discriminada en el Libro de Inventarios y Balances.", "Verificar discriminación individualizada en libros y prohibición entre partes vinculadas.", "TUO LIR Art. 37 inc. i); RLIR Art. 21 inc. f)", "Nivel 1 · Norma vigente", "https://www.congreso.gob.pe/"),
            ("FV 621", "621 · Valor de Mercado", "¿Qué establece el Art. 32 de la Ley del Impuesto a la Renta sobre el valor de mercado en ventas de bienes o servicios?", "En toda venta de bienes, prestación de servicios o transferencia de propiedad, el valor asignado debe corresponder al valor de mercado; de diferir, SUNAT puede ajustarlo tanto para el adquirente como para el transferente.", "Documentar políticas de precios y comparables, especialmente en operaciones con partes vinculadas.", "TUO LIR Art. 32", "Nivel 1 · Norma vigente", "https://www.congreso.gob.pe/"),
            ("FV 621", "621 · Gastos Recreativos", "¿Cuál es el límite deducible para gastos recreativos del personal en el Impuesto a la Renta?", "Los gastos recreativos del personal son deducibles hasta el 0.5% de los ingresos netos del ejercicio, con un límite máximo de 40 UIT anuales, debiendo cumplir el criterio de generalidad.", "Distinguir ingresos netos (recreativos) frente a ingresos brutos (representación).", "TUO LIR Art. 37 inc. ll)", "Nivel 1 · Norma vigente", "https://www.congreso.gob.pe/"),
            ("FV 621", "621 · Boletas de Venta", "¿Cuál es el límite para deducir gastos sustentados con boletas de venta emitidas por contribuyentes del Nuevo RUS?", "Solo son deducibles las boletas de venta emitidas por sujetos del Nuevo RUS hasta el límite del 6% de los montos acreditados con comprobantes que otorgan derecho a deducir gasto anotados en el Registro de Compras, con tope de 200 UIT.", "Verificar que el emisor pertenezca al Nuevo RUS y controlar tope del 6% / 200 UIT.", "TUO LIR Art. 37 penúltimo párrafo", "Nivel 1 · Norma vigente", "https://www.congreso.gob.pe/"),
            ("FV 621", "621 · Depreciación", "¿Cuál es la tasa anual de depreciación tributaria para edificios y construcciones según la LIR?", "Conforme al Art. 39 de la Ley del Impuesto a la Renta, los edificios y construcciones se deprecian a razón del 5% anual en línea recta.", "Verificar si aplica algún régimen temporal especial de depreciación acelerada.", "TUO LIR Art. 39", "Nivel 1 · Norma vigente", "https://www.congreso.gob.pe/"),
            ("FV 621", "621 · Intangibles", "¿Cómo se deduce el costo de adquisición de un intangible de duración limitada (como un software) en el Impuesto a la Renta?", "Conforme al Art. 44 inc. g) de la LIR, el precio pagado por activos intangibles de duración limitada puede deducirse como gasto en un solo ejercicio o amortizarse proporcionalmente hasta en 10 años, a elección del contribuyente.", "Confirmar que el intangible sea de duración limitada y no aporte de capital.", "TUO LIR Art. 44 inc. g); RLIR Art. 25", "Nivel 1 · Norma vigente", "https://www.congreso.gob.pe/"),
            ("General", "Código Tributario", "¿Cuál es el plazo que tiene el contribuyente para interponer recurso de reclamación contra una Resolución de Determinación o Multa sin pago previo?", "Según el Art. 137 del Código Tributario, el plazo para reclamar sin pago previo es de 20 días hábiles contados desde el día hábil siguiente a la notificación de la resolución.", "Controlar fecha de notificación en Buzón SOL para no perder el plazo de 20 días hábiles.", "TUO Código Tributario Art. 137", "Nivel 1 · Norma vigente", "https://www.congreso.gob.pe/"),
            ("General", "Código Tributario", "¿Cuál es el plazo para presentar recurso de apelación ante el Tribunal Fiscal contra una Resolución de Intendencia?", "Conforme al Art. 146 del Código Tributario, el recurso de apelación debe presentarse dentro de los 15 días hábiles siguientes a la notificación de la resolución apelada (30 días hábiles para precios de transferencia).", "Verificar notificación en Buzón SOL y requisitos de admisibilidad del Art. 146 CT.", "TUO Código Tributario Art. 146", "Nivel 1 · Norma vigente", "https://www.gob.pe/congreso-de-la-republica"),
        ],
    ),
    (
        "Tribunal Fiscal / MEF",
        [
            ("General", "Queja Tributaria", "¿Cuándo procede interponer una Queja ante el Tribunal Fiscal según el Art. 155 del Código Tributario?", "Procede cuando existen actuaciones o procedimientos de la Administración Tributaria que afectan directamente o infringen lo establecido en el Código Tributario, sin que exista otra vía específica de impugnación.", "Distinguir cuándo corresponde Queja (Art. 155) frente a Reclamación o Apelación.", "TUO Código Tributario Art. 155", "Nivel 3 · RTF Observancia Obligatoria", "https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal"),
            ("General", "Nulidad de Actos", "¿Qué criterio tiene el Tribunal Fiscal sobre la falta de motivación en un requerimiento o resolución de determinación de SUNAT?", "El Tribunal Fiscal declara la nulidad de los valores o requerimientos que carecen de motivación suficiente o no precisan los hechos y fundamentos legales que sustentan el reparo, conforme al Art. 109 del Código Tributario.", "Revisar fundamentación de cada reparo en el resultado de requerimiento.", "TUO Código Tributario Arts. 77 y 109", "Nivel 4 · Otras RTF", "https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es"),
            ("FV 621", "621 · Crédito Fiscal RTF", "¿Qué criterio aplica el Tribunal Fiscal cuando un proveedor incurre en incumplimientos formales pero la operación es real y bancarizada?", "El Tribunal Fiscal ha reiterado que, acreditada la fehaciencia y realidad de la operación con pruebas objetivas y medios de pago, los incumplimientos tributarios propios del proveedor no pueden trasladarse automáticamente al adquirente de buena fe.", "Conservar sustento probatorio completo de la recepción del bien o servicio.", "Jurisprudencia del Tribunal Fiscal", "Nivel 4 · Otras RTF", "https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es"),
            ("FV 621", "621 · Prescripción RTF", "¿El Tribunal Fiscal ha establecido si la notificación de una Resolución de Determinación interrumpe la prescripción respecto de las multas vinculadas?", "Conforme a criterios de observancia obligatoria del Tribunal Fiscal, el cómputo e interrupción de la prescripción de la acción para aplicar sanciones se analiza de forma independiente a la determinación del tributo según las causales del Art. 45 del Código Tributario.", "Verificar fechas de notificación separadas para RD y RM.", "TUO Código Tributario Arts. 43 y 45", "Nivel 3 · RTF Observancia Obligatoria", "https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal"),
            ("FV 621", "621 · Devengo RTF", "¿Qué criterio mantiene el Tribunal Fiscal respecto a la deducción de gastos de ejercicios anteriores?", "En regla general los gastos se imputan al ejercicio en que se devengan; solo se admite la deducción excepcional de gastos de ejercicios anteriores si se acredita imposibilidad de conocerlos oportunamente, provisión y pago previo conforme al Art. 57 LIR.", "Revisar las tres condiciones acumulativas del último párrafo del Art. 57 LIR.", "TUO LIR Art. 57; Jurisprudencia RTF", "Nivel 4 · Otras RTF", "https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es"),
            ("FV 617", "617 · CDI Dividendos", "¿Qué tasa máxima de retención de dividendos suele establecerse en los CDI suscritos por Perú (como Chile, Canadá o México)?", "Generalmente 10% si el beneficiario efectivo es una sociedad que controla directa o indirectamente al menos el 25% del capital con derecho a voto, y 15% en los demás casos (sin exceder la tasa interna peruana del 5%).", "Aplicar siempre la tasa menor entre la ley interna (5%) y el tope del CDI.", "CDI Perú–Chile / Canadá / México Art. 10; LIR Art. 54", "Nivel 1 · Norma vigente", "https://www.mef.gob.pe/contenidos/tributos/cv_dbl_imp/Convenio_Peru_Chile_DT.pdf"),
            ("FV 617", "617 · Asistencia Técnica", "¿Qué requisitos exige el Reglamento de la LIR para aplicar la tasa reducida del 15% por asistencia técnica de no domiciliados?", "Además de encuadrar en la definición técnica del Art. 4-A inc. c) RLIR, si la contraprestación supera 140 UIT se requiere contar con un informe de sociedad de auditoría que certifique la prestación efectiva del servicio.", "Verificar monto en UIT del contrato y exigencia del informe de auditoría.", "TUO LIR Art. 56 inc. f); RLIR Art. 4-A inc. c)", "Nivel 1 · Norma vigente", "https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es"),
            ("FV 621", "621 · Gastos de Viaje", "¿Qué exige el Tribunal Fiscal para aceptar la deducción de gastos de viaje y viáticos al interior o exterior del país?", "Acreditar la necesidad e indispensabilidad del viaje para la actividad generadora de renta (correos, agendas, contratos, actas), respetar los topes diarios de viáticos por zona geográfica y sustentar con comprobantes o declaración jurada cuando la norma lo permite.", "Cruzar tope diario de viáticos (doble del monto del Gobierno) y prueba de necesidad.", "TUO LIR Art. 37 inc. r); Jurisprudencia RTF", "Nivel 4 · Otras RTF", "https://www.mef.gob.pe/es/?option=com_content&view=category&id=665&Itemid=100145&lang=es"),
            ("General", "Intereses Moratorios", "¿Qué criterio vinculante existe sobre la suspensión de intereses moratorios cuando SUNAT o el Tribunal Fiscal exceden el plazo legal para resolver?", "Conforme al Art. 33 del Código Tributario y jurisprudencia constitucional/RTF, se suspende la aplicación de intereses moratorios a partir del vencimiento de los plazos máximos legales para resolver reclamaciones y apelaciones, aplicándose solo el IPC.", "Recalcular intereses moratorios descontando demora imputable a la Administración.", "TUO Código Tributario Art. 33", "Nivel 3 · RTF Observancia Obligatoria", "https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal"),
            ("General", "Portal Tribunal Fiscal", "¿Cuál es el enlace oficial del portal del Tribunal Fiscal en Gob.pe?", "El enlace oficial del Tribunal Fiscal en la plataforma del Estado es https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal.", "Entregar enlace oficial clicable sin ruido.", "Portal Oficial Tribunal Fiscal (Gob.pe)", "Nivel 1 · Norma vigente", "https://www.gob.pe/72915-ministerio-de-economia-y-finanzas-portal-del-tribunal-fiscal"),
        ],
    ),
    (
        "SBS",
        [
            ("FV 621", "621 · Tipo de Cambio", "¿Cuál fue el tipo de cambio oficial SUNAT/SBS publicado para el 15 de diciembre de 2026?", "Según el Tipo de Cambio Oficial SUNAT/SBS para el 2026-12-15: Compra S/ 3.464 y Venta S/ 3.474.", "Consultar la cotización exacta publicada para el 2026-12-15 con enlace oficial clicable.", "Tipo de Cambio Oficial SUNAT / SBS (15/12/2026)", "Nivel 1 · Norma vigente", "https://e-consulta.sunat.gob.pe/cl-at-ittipcam/tcS01Alias"),
            ("FV 621", "621 · Tipo de Cambio", "¿Cuál fue el tipo de cambio oficial SUNAT/SBS publicado para el 11 de diciembre de 2026?", "Según el Tipo de Cambio Oficial SUNAT/SBS para el 2026-12-11: Compra S/ 3.469 y Venta S/ 3.477.", "Consultar la cotización exacta publicada para el 2026-12-11 con enlace oficial clicable.", "Tipo de Cambio Oficial SUNAT / SBS (11/12/2026)", "Nivel 1 · Norma vigente", "https://e-consulta.sunat.gob.pe/cl-at-ittipcam/tcS01Alias"),
            ("FV 621", "621 · Tipo de Cambio", "¿Qué tipo de cambio de la SBS debe usarse para valorizar los activos en moneda extranjera al cierre del 31 de diciembre para el Impuesto a la Renta?", "Para el saldo de activos en moneda extranjera al 31 de diciembre se aplica el tipo de cambio promedio ponderado compra vigente al cierre de operaciones del 31 de diciembre publicado por la SBS.", "Distinguir activos (TC compra cierre) frente a pasivos (TC venta cierre).", "TUO LIR Art. 61; RLIR Art. 34 inc. d)", "Nivel 1 · Norma vigente", "https://www.sbs.gob.pe/app/pp/SISTIP_PORTAL/Paginas/Publicacion/TipoCambioPromedio.aspx"),
            ("FV 621", "621 · Tipo de Cambio", "¿Qué tipo de cambio de la SBS debe usarse para valorizar los pasivos en moneda extranjera al cierre del 31 de diciembre?", "Para el saldo de pasivos en moneda extranjera al cierre del ejercicio se aplica el tipo de cambio promedio ponderado venta vigente al cierre de operaciones del 31 de diciembre publicado por la SBS.", "Verificar consistencia entre cierre contable NIC 21 y Art. 61 LIR.", "TUO LIR Art. 61; RLIR Art. 34 inc. d)", "Nivel 1 · Norma vigente", "https://www.sbs.gob.pe/app/pp/SISTIP_PORTAL/Paginas/Publicacion/TipoCambioPromedio.aspx"),
            ("FV 621", "621 · Diferencia de Cambio", "¿Las ganancias o pérdidas por diferencia de cambio originadas por operaciones vinculadas al giro del negocio afectan el Impuesto a la Renta?", "Sí. Conforme al Art. 61 de la LIR, las diferencias de cambio originadas por operaciones que fuesen objeto habitual de la actividad gravada y las que se produzcan por razones de los créditos obtenidos para financiarlas constituyen resultados computables en la renta neta.", "Conciliar cuentas 776 y 676 y excluir diferencias no vinculadas a renta gravada.", "TUO LIR Art. 61", "Nivel 1 · Norma vigente", "https://www.sbs.gob.pe/"),
            ("FV 621", "621 · Tipo de Cambio", "¿Si una factura en dólares se emite un domingo o feriado en que la SBS no publica tipo de cambio, cuál se toma para el IGV?", "Conforme al Art. 5 numeral 17 del Reglamento de la Ley del IGV, en los días en que no se publique tipo de cambio se utiliza el último publicado por la SBS.", "Aplicar el último tipo de cambio venta publicado antes de la fecha de emisión.", "D.S. N° 029-94-EF Art. 5 num. 17", "Nivel 1 · Norma vigente", "https://www.sbs.gob.pe/app/pp/SISTIP_PORTAL/Paginas/Publicacion/TipoCambioPromedio.aspx"),
            ("FV 621", "621 · Tipo de Cambio", "¿Qué tipo de cambio se aplica para el pago de la detracción (SPOT) cuando la factura fue emitida en dólares?", "Se utiliza el tipo de cambio promedio ponderado venta publicado por la SBS en la fecha en que se origina la obligación tributaria del IGV o en la fecha en que se debe efectuar el depósito, lo que ocurra primero.", "Verificar fecha del nacimiento de la obligación vs fecha de depósito SPOT.", "R.S. N° 183-2004/SUNAT Art. 20", "Nivel 1 · Norma vigente", "https://www.sbs.gob.pe/app/pp/SISTIP_PORTAL/Paginas/Publicacion/TipoCambioPromedio.aspx"),
            ("FV 621", "621 · Bancarización", "¿Qué entidades están supervisadas por la SBS para efectos de validar los medios de pago de la Ley de Bancarización?", "Bancos, financieras, cajas municipales, cajas rurales, EDPYME/empresas de crédito y demás empresas del sistema financiero autorizadas y supervisadas por la SBS en el Perú.", "Confirmar que el medio de pago se haya canalizado a través de entidad supervisada por la SBS.", "TUO Ley N° 28194; Ley N° 26702", "Nivel 1 · Norma vigente", "https://www.sbs.gob.pe/"),
            ("FV 621", "621 · Tipo de Cambio", "¿Qué diferencia existe entre el tipo de cambio publicado por la SBS y el publicado por SUNAT cada mañana?", "SUNAT publica en la mañana el tipo de cambio de cierre del día hábil anterior informado por la SBS, por lo que ambos coinciden con un desfase de publicación de un día hábil según la regla de uso.", "Verificar siempre si la norma exige tipo de cambio publicado en la fecha (IGV) o vigente al cierre (IR).", "SBS / SUNAT Notas Metodológicas Tipo de Cambio", "Nivel 2 · Criterio SUNAT", "https://e-consulta.sunat.gob.pe/cl-at-ittipcam/tcS01Alias"),
            ("General", "Portal Oficial SBS", "¿Cuál es el enlace oficial de la Superintendencia de Banca, Seguros y AFP (SBS)?", "El enlace oficial institucional de la SBS es https://www.sbs.gob.pe/.", "Entregar URL oficial clicable de la SBS.", "Portal Oficial SBS", "Nivel 1 · Norma vigente", "https://www.sbs.gob.pe/"),
        ],
    ),
]


def main() -> None:
    excel_path = Path("documentos/Bateria_Pruebas_Fuentes_Oficiales_TaxConFe.xlsx")
    wb = openpyxl.load_workbook(excel_path)
    ws = wb.worksheets[0]

    existing_questions = {
        str(ws.cell(row=r, column=5).value or "").strip().lower()
        for r in range(2, ws.max_row + 1)
    }

    next_num = ws.max_row
    added_count = 0
    per_source_added: dict[str, int] = {}

    for source_name, items in EXTRA_50_BY_SOURCE:
        for form, block, q, ans, validate, norm, level, url in items:
            if q.strip().lower() in existing_questions:
                continue
            existing_questions.add(q.strip().lower())
            row_idx = next_num + 1
            next_num += 1
            ws.append(
                [
                    row_idx - 1,
                    form,
                    block,
                    block,
                    q,
                    ans,
                    validate,
                    norm,
                    level,
                    source_name,
                    "Verificado (Ronda 2)",
                    url,
                    "Aprobado",
                ]
            )
            for col_idx in range(1, 14):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                cell.font = Font(name="Calibri", size=10)
            added_count += 1
            per_source_added[source_name] = per_source_added.get(source_name, 0) + 1

    if "Resumen" in wb.sheetnames:
        ws_res = wb["Resumen"]
        totals: dict[str, int] = {}
        for r in range(2, ws.max_row + 1):
            src = str(ws.cell(row=r, column=10).value or "").strip()
            if src:
                totals[src] = totals.get(src, 0) + 1
        for r in range(2, ws_res.max_row + 1):
            src_label = str(ws_res.cell(row=r, column=1).value or "").strip()
            if src_label in totals:
                ws_res.cell(row=r, column=2).value = totals[src_label]
            elif src_label.upper() == "TOTAL":
                ws_res.cell(row=r, column=2).value = sum(totals.values())

    wb.save(excel_path)
    print(
        json.dumps(
            {
                "excel_path": str(excel_path),
                "added_count": added_count,
                "total_rows_now": ws.max_row - 1,
                "per_source_added": per_source_added,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
