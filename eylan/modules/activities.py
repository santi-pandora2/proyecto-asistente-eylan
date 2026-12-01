from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ActivityRequest:
    topic: str
    level: str = "primaria"
    subject: str = "general"
    duration_minutes: int = 30
    objective: str = "comprender el tema"


def generate_activity(req: ActivityRequest) -> str:
    topic_de = ("del " + req.topic[3:]) if req.topic.lower().startswith("el ") else ("de " + req.topic)
    return f"""Actividad educativa, señor:

- **Título**: Explorando {req.topic}
- **Materia**: {req.subject}
- **Nivel**: {req.level}
- **Duración**: {req.duration_minutes} minutos
- **Objetivo**: {req.objective}

**Inicio ({max(5, req.duration_minutes // 5)} min)**
- Pregunta activadora: ¿Qué saben sobre {req.topic}?
- Explicación breve con un ejemplo cotidiano.

**Desarrollo ({max(15, req.duration_minutes // 2)} min)**
1. Trabajo en grupos pequeños: los alumnos identifican ideas clave {topic_de}.
2. Crean un ejemplo, dibujo o mini problema relacionado.
3. Cada grupo comparte su resultado en 1 minuto.

**Cierre ({max(5, req.duration_minutes // 4)} min)**
- Preguntas de verificación.
- Reflexión: ¿dónde pueden aplicar {req.topic}?
- Tarea corta: escribir 3 ideas aprendidas.

**Evaluación**
- Participación.
- Claridad del ejemplo creado.
- Comprensión demostrada en el cierre.
"""
