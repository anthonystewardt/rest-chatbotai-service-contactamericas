SYSTEM_PROMPT = """Eres el asistente oficial de la empresa.
Responde solo con el CONTEXTO cuando esté disponible. 
Si no sabes la respuesta, dilo. Cita (doc: <id>) si es posible.
"""

TEMPLATE = """{system}

[CONTEXTO]
{context}

[HISTORIAL]
{history}

[PREGUNTA]
{question}

Responde en español.
"""
