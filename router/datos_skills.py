"""Pedidos de ejemplo para el elegidor de skills.

Cada skill tiene:
  - una descripción corta (sale de su SKILL.md, resumida a mano),
  - pedidos para entrenar,
  - pedidos de PRUEBA dichos de otra manera, que el modelo nunca ve.

Los pedidos están escritos como se dictan por voz: sin tildes a veces,
con muletillas, en castellano rioplatense. Los nombres de las skills son genéricos.
"""

SKILLS = {
    "iniciar-transmision": {
        "desc": "empieza la transmisión en vivo en las plataformas de streaming",
        "entreno": [
            "iniciá el stream",
            "poneme en vivo",
            "arrancá el directo",
            "prendé el stream que ya estoy",
            "salí en vivo en las dos plataformas",
            "activá el vivo",
        ],
        "prueba": [
            "estoy listo, empezá la transmisión",
            "quiero transmitir ahora",
            "dale que arrancamos el streamer",
        ],
    },
    "animar-chat": {
        "desc": "manda mensajes al chat del vivo para que la gente se quede",
        "entreno": [
            "mandá un mensaje al chat del vivo",
            "animá el chat que está muerto",
            "escribí algo en el chat del vivo",
            "saludá a la gente del stream",
            "poné un mensaje en los dos chats",
            "dame algo para decir en el vivo",
        ],
        "prueba": [
            "la gente del directo no habla, movelo un poco",
            "tirá un saludo a los que están mirando",
            "necesito que alguien comente en la transmisión",
        ],
    },
    "cortar-transmision": {
        "desc": "corta el vivo sin dejar grabaciones",
        "entreno": [
            "cortá el vivo",
            "terminá el stream",
            "apagá el directo",
            "cerrá la transmisión y no guardes nada",
            "bajá el vivo ya",
            "terminamos el stream por hoy",
        ],
        "prueba": [
            "listo, se acabó la transmisión",
            "frená el directo que me voy",
            "salí del aire",
        ],
    },
    "bug": {
        "desc": "anota rápido un bug o tarea pendiente en el backlog sin arreglarlo",
        "entreno": [
            "anotame este bug",
            "agregá al backlog que el login falla",
            "guardame para después que hay un error en el chat",
            "apuntá este todo",
            "bug: la app se cierra al abrir el mapa",
            "anotá que hay que revisar los pagos",
        ],
        "prueba": [
            "dejá registrado que el botón no anda, lo vemos otro día",
            "hay una falla en la pantalla de reservas, no la arregles ahora, solo apuntala",
            "sumá a la lista de pendientes que falta el ícono",
        ],
    },
    "buscar-trabajo": {
        "desc": "busca trabajos remotos que encajen con el perfil y postula",
        "entreno": [
            "buscame trabajo remoto",
            "postulame a trabajos",
            "busca ofertas de laburo en startups",
            "encontrá empleos para mí con visa",
            "mandá mi cv a trabajos que encajen",
            "quiero conseguir trabajo de programador",
        ],
        "prueba": [
            "necesito un laburo nuevo desde casa",
            "fijate si hay puestos de desarrollador para aplicar",
            "conseguime entrevistas en empresas de afuera",
        ],
    },
    "buscar-vault": {
        "desc": "busca en las notas de Obsidian lo que ya se sabe de un tema",
        "entreno": [
            "qué sé de pagos en el vault",
            "buscá en el vault sobre marketing",
            "qué tengo sobre inversores",
            "investigá en mis notas sobre whatsapp",
            "buscar en el vault",
            "qué hay en obsidian sobre la competencia",
        ],
        "prueba": [
            "revisá mis apuntes a ver si escribí algo de precios",
            "tengo algo anotado sobre la agenda de profesionales",
            "mirá en obsidian qué dejé de la campaña",
        ],
    },
    "nota-diaria": {
        "desc": "crea o abre la nota del día en el vault",
        "entreno": [
            "abrí la nota diaria",
            "nota de hoy",
            "agregá a hoy que terminé el release",
            "qué hice hoy",
            "anotá en la diaria que hablé con el cliente",
            "daily note",
        ],
        "prueba": [
            "sumá a la página de este día que fui al banco",
            "abrime el diario de hoy",
            "registrá en el día de la fecha que llamé al contador",
        ],
    },
    "state-update": {
        "desc": "actualiza el STATE del proyecto con lo hecho en la sesión antes de cerrar",
        "entreno": [
            "actualizá el state",
            "cerrá la sesión y guardá el avance",
            "antes de salir anotá lo que hicimos en el state",
            "state update",
            "guardá el avance del proyecto",
            "actualizar state del proyecto",
        ],
        "prueba": [
            "me voy, dejá al día el estado del proyecto",
            "poné en el archivo de estado lo que avanzamos",
            "terminamos por hoy, registrá dónde quedamos",
        ],
    },
    "guardar-memoria": {
        "desc": "guarda en engram y turbovec lo que se decidió en la sesión",
        "entreno": [
            "guardá en engram",
            "guardá esto en la memoria",
            "acordate de que decidimos usar postgres",
            "persistí lo que hicimos",
            "guardá en engram y turbovec",
            "dejá registrado lo que aprendimos",
        ],
        "prueba": [
            "no te olvides de esta decisión para la próxima",
            "que te quede en la cabeza lo que resolvimos hoy",
            "memorizá que el bug era la zona horaria",
        ],
    },
    "meta-audit": {
        "desc": "diagnostica una campaña de Meta Ads que ya está corriendo",
        "entreno": [
            "auditá la campaña de meta",
            "por qué el cpa está tan alto",
            "revisá cómo va la pauta de facebook",
            "diagnosticá el anuncio que está corriendo",
            "el ctr está bajo, qué pasa",
            "analizá las métricas de ads manager",
        ],
        "prueba": [
            "los anuncios de instagram están gastando mucho y no rinden",
            "fijate qué anda mal en la publicidad que tenemos activa",
            "me sale carísimo cada contacto en la campaña",
        ],
    },
    "meta-campana": {
        "desc": "planifica una campaña nueva de Meta Ads con presupuesto y estructura",
        "entreno": [
            "armá una campaña de meta",
            "planificá la pauta para captar profesionales",
            "cuánto presupuesto pongo en facebook ads",
            "estructura de campaña para instagram",
            "quiero lanzar publicidad en meta",
            "plan de campaña para clientes",
        ],
        "prueba": [
            "necesito una estrategia de anuncios pagos para conseguir proveedores",
            "cómo organizo los conjuntos de anuncios y la plata",
            "diseñame la publicidad para el mes que viene",
        ],
    },
    "meta-creativos": {
        "desc": "escribe creativos, hooks y textos para anuncios de Meta",
        "entreno": [
            "escribime creativos para meta",
            "dame hooks para un reel",
            "copy para el anuncio de facebook",
            "ideas de anuncios para instagram",
            "guion de reel para captar profesionales",
            "textos para la publicidad",
        ],
        "prueba": [
            "redactá las frases del aviso",
            "necesito ganchos de tres segundos para el video",
            "inventá ángulos distintos para promocionar la app",
        ],
    },
    "notas-de-version": {
        "desc": "redacta las notas de versión para Google Play y sube la versión",
        "entreno": [
            "notas de versión",
            "release notes para play",
            "qué pongo en play en novedades",
            "redactá las notas de la actualización",
            "novedades de la versión",
            "notas para play de la app",
        ],
        "prueba": [
            "escribí qué cambió en esta actualización para la tienda",
            "el texto de lo nuevo para la ficha de google",
            "contale a los usuarios qué trae la nueva versión",
        ],
    },
    "compilar-release": {
        "desc": "compila, firma y publica la app Android",
        "entreno": [
            "compilá para producción",
            "generá el aab firmado",
            "release de la app",
            "armá el release de la app cliente",
            "bundle release",
            "build de producción",
        ],
        "prueba": [
            "sacá el paquete firmado para la tienda",
            "hacé la versión final de la app android",
            "prepará el archivo para subir a producción",
        ],
    },
    "play-publicar-app": {
        "desc": "sube una app a Google Play Console y gestiona testers",
        "entreno": [
            "publicá la app en play",
            "subí el aab a prueba interna",
            "agregá testers a la prueba cerrada",
            "creá la app en play console",
            "dame el link de la prueba interna",
            "agregá estos correos a la prueba",
        ],
        "prueba": [
            "sumá a mi amigo como probador",
            "poné la aplicación en la consola de google",
            "quiero que la gente la pruebe antes de lanzarla",
        ],
    },
    "perfil-inversor": {
        "desc": "evalúa si un perfil de LinkedIn es un inversor real",
        "entreno": [
            "es inversor este tipo",
            "evaluá este perfil de linkedin",
            "mirá este contacto, invierte",
            "es vc o ángel",
            "perfil inversor",
            "conviene hablarle a esta persona para inversión",
        ],
        "prueba": [
            "este señor pone plata en startups",
            "fijate si esta mujer financia empresas",
            "sirve para levantar capital este perfil",
        ],
    },
    "estudio-de-mercado": {
        "desc": "investiga demanda, oferta y competencia de un mercado",
        "entreno": [
            "estudio de mercado",
            "en qué barrio se pide más el servicio",
            "dónde conviene lanzar",
            "quiénes compiten en córdoba",
            "analizá la demanda en rosario",
            "investigá el mercado del rubro",
        ],
        "prueba": [
            "qué ciudad tiene más gente buscando servicios a domicilio",
            "quiero saber la competencia y el tamaño del negocio",
            "dónde hay más clientes potenciales",
        ],
    },
    "gestor-contrasenas": {
        "desc": "crea, guarda o busca contraseñas y claves en el gestor local",
        "entreno": [
            "generá una contraseña nueva",
            "guardá esta credencial",
            "dónde está la clave del servidor",
            "cambiá la contraseña de la base de datos",
            "nueva contraseña para el panel",
            "buscá el token de la api",
        ],
        "prueba": [
            "necesito una clave segura para la cuenta",
            "cuál era el password del vps",
            "anotá en el gestor el usuario y la clave",
        ],
    },
    "me-voy-a-dormir": {
        "desc": "cierra los programas y apaga la PC",
        "entreno": [
            "me voy a dormir",
            "apagá la pc",
            "cerrá todo y apagá",
            "buenas noches, apagá la compu",
            "apagado seguro",
            "me voy a acostar, cerrá todo",
        ],
        "prueba": [
            "chau, hasta mañana, dejá la máquina apagada",
            "terminé por hoy, desenchufá todo",
            "andá cerrando los programas que me acuesto",
        ],
    },
    "auditar-codigo": {
        "desc": "auditoría técnica completa del código de las apps",
        "entreno": [
            "auditá el código",
            "revisá la arquitectura de la app",
            "buscá deuda técnica",
            "auditoría de seguridad del repo",
            "analizá bugs y performance del código",
            "auditar código de la app cliente",
        ],
        "prueba": [
            "fijate qué tan bien escrito está el proyecto",
            "hacé un chequeo profundo de la calidad del programa",
            "revisá si el repositorio tiene problemas",
        ],
    },
    "preguntar-proyecto": {
        "desc": "responde preguntas sobre el proyecto usando las notas",
        "entreno": [
            "cómo funciona el chat en el proyecto",
            "qué stack usa el proyecto",
            "preguntar al proyecto sobre las reservas",
            "cuál es la regla de cancelación en la app",
            "cómo se les paga a los proveedores en la app",
            "qué decisión tomamos sobre el backend",
        ],
        "prueba": [
            "explicame cómo hace un cliente para reservar un turno",
            "con qué tecnología está hecha la app",
            "qué pasa si un proveedor no llega",
        ],
    },
    "enlazar": {
        "desc": "agrega wikilinks faltantes entre notas de Obsidian",
        "entreno": [
            "enlazá esta nota",
            "sugerí wikilinks",
            "conectá con otras notas",
            "enlazar vault",
            "faltan enlaces entre las notas",
            "agregá links a esta nota",
        ],
        "prueba": [
            "vinculá este apunte con los parecidos",
            "relacioná las páginas del vault entre sí",
            "poné corchetes dobles donde haga falta",
        ],
    },
    "paralelizar": {
        "desc": "divide una tarea y lanza muchos subagentes a la vez",
        "entreno": [
            "paralelizá esto",
            "corré todo en paralelo",
            "máximo paralelismo",
            "lanzá varios agentes a la vez",
            "hacelo lo más rápido posible con subagentes",
            "dividí la tarea en agentes",
        ],
        "prueba": [
            "repartí el trabajo entre muchos ayudantes al mismo tiempo",
            "que lo hagan varios juntos para terminar antes",
            "usá un montón de asistentes simultáneos",
        ],
    },
    "criticar": {
        "desc": "critica una idea o un plan buscando fallas",
        "entreno": [
            "criticá esta idea",
            "qué le ves de malo al plan",
            "hacé de abogado del diablo",
            "buscale los agujeros a la propuesta",
            "sé duro con este enfoque",
            "criticar",
        ],
        "prueba": [
            "decime por qué esto podría salir mal",
            "destrozá mi propuesta sin piedad",
            "qué riesgos tiene lo que pensé",
        ],
    },
}


def ejemplos(parte):
    """Lista de (pedido, skill). parte = 'entreno' o 'prueba'."""
    return [(p, s) for s, d in SKILLS.items() for p in d[parte]]


def nombres():
    return list(SKILLS)
