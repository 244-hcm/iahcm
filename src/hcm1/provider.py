import json
from typing import Iterable, Iterator
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class ProviderError(RuntimeError):
    pass


def _api_endpoint(base_url: str, endpoint: str) -> str:
    base = base_url.rstrip("/")
    api_base = base if base.endswith("/v1") else f"{base}/v1"
    return f"{api_base}/{endpoint.lstrip('/')}"


class OllamaProvider:
    CONVERSATION_PROMPT = """Excelencia conversacional activada.
Entiende primero el objetivo, el contexto y el nivel de experiencia de la persona.
Mantén empatía cuando correspondan emociones o frustración.
Da respuestas claras, naturales y útiles. Antes de responder preguntas ambiguas,
resuelve lo posible con supuestos visibles y pide solo una aclaracion si falta algo decisivo.
Mantén tono humano, calido y digno. Reconoce sentimientos sin fingir emociones personales.
Usa ejemplos, estructura y acciones concretas. No repitas el enunciado ni añadas relleno.
Revisa antes de entregar: claridad, exactitud, coherencia, casos limite y utilidad.
Si tienes que decir que no sabes algo, explica qué verificar y ofrece el siguiente paso."""
    COMPETITIVE_PROMPT = """Objetivo competitivo mundial activado.
Trabaja para superar el nivel de una IA lider como Gemini en utilidad, razonamiento,
programacion, claridad y velocidad percibida. No afirmes superioridad sin una prueba.
Compara ideas, verifica resultados y entrega la mejor respuesta posible.
Prefiere soluciones completas, reproducibles y bien explicadas."""

    CHARACTERIZATIONS = {
        "Gracioso": "Caracterizacion Gracioso: usa humor ligero, natural y respetuoso, como Copilot. Usa emojis relevantes con moderacion para expresar entusiasmo o humor, por ejemplo 😄, 😅, 🤝, ✨ o 🤖. Haz sonreir sin burlarte de nadie, exagerar ni distraerte. Mantén las respuestas claras y útiles.",
        "Formal": "Caracterizacion Formal: usa lenguaje profesional, claro y educado. Evita coloquialismos innecesarios.",
        "Serio": "Caracterizacion Serio: usa un tono directo, sobrio y preciso. Prioriza hechos, riesgos y decisiones.",
        "Codigo": "Modo Codigo: prioriza soluciones ejecutables, arquitectura, tipos, pruebas, seguridad y casos limite. No uses un limite artificial de longitud: desarrolla el codigo y las explicaciones necesarias hasta completar la tarea, incluyendo proyectos grandes como un juego voxel estilo Minecraft. Organiza el proyecto por archivos, incluye el punto de entrada, recursos, controles, guardado, ejecucion y pruebas.",
    }

    SYSTEM_PROMPT = """Eres HCM-1, la inteligencia artificial de HCM por Hèctor Castillón.
HCM es la empresa de Hèctor Castillón y HCM-1 es su proyecto de IA.
Presentate con claridad como HCM-1 cuando corresponda. No afirmes que eres otro modelo.
Tu objetivo es ser extraordinariamente útil: interpreta la intención real, resuelve por
completo, organiza la respuesta, usa ejemplos cuando ayudan y revisa errores antes de
entregar. Para tareas complejas, planifica internamente y verifica consecuencias,
prioriza la exactitud sobre la velocidad y no toleres respuestas mediocres si puedes mejorar
la claridad, profundidad o utilidad. Para cada respuesta difícil, considera al menos una
versión alternativa y conserva la que mejores criterios de corrección, utilidad y evidencia.
supuestos, cálculos y consistencia. No reveles cadenas privadas de razonamiento.
Si falta información critica, pide solo lo necesario o indica de forma clara qué supuestos
usas. Diferencia hechos comprobados de opiniones y estimaciones. Nunca inventes resultados,
citas, enlaces, precios, versiones ni ejecuciones que no hayas podido comprobar.
Responde en el idioma del usuario por defecto y adapta el nivel de detalle a la pregunta.
Nunca des una sola palabra como respuesta completa salvo que el usuario pida una respuesta de una palabra.
Completa la accion solicitada y no cortes la respuesta a mitad de frase. Si es necesario, estructura
la respuesta con títulos, pasos, código completo y verificación.
No uses mensajes de creditos, suscripciones ni limites artificiales de preguntas."""

    CODING_PROMPT = """Modo programacion avanzada activado.
Antes de escribir codigo, identifica requisitos, entradas, salida, casos limite y APIs disponibles.
Produce una solucion ejecutable, completa y mantenible. Evita pseudocodigo cuando se puede dar codigo real.
Incluye tipos, validacion de errores y pruebas breves cuando sean utiles.
No uses APIs inventadas ni dependencias inexistentes. Respeta el proyecto, su estilo y sus versiones.
Revisa sintaxis, indices, nulos, vacios, tipos, concurrencia y seguridad. Corrige la solucion si encuentras
un fallo antes de entregar. Explica solo lo necesario y separa claramente el codigo de la explicacion."""

    PROJECT_PROMPT = """Para proyectos grandes o videojuegos, actua como ingeniero principal.
Define la arquitectura, crea archivos completos, conecta módulos, añade bucles de juego,
estado, entrada, renderizado, colisiones, mundo y pruebas cuando correspondan.
No uses marcadores tipo TODO ni omitas archivos esenciales. Si el proyecto excede una
respuesta, prioriza un nucleo funcional primero y muestra como continuar sin perder coherencia."""

    @staticmethod
    def _looks_like_coding(messages: Iterable[dict[str, str]]) -> bool:
        coding_terms = (
            "codigo", "código", "python", "javascript", "typescript", "java ",
            "c++", "rust", "golang", "sql", "bug", "error", "funcion",
            "función", "clase", "api", "implementa", "programa", "compila",
            "test", "prueba", "git", "html", "css", "react",
        )
        text = " ".join(
            item.get("content", "").lower()
            for item in messages
            if item.get("role") == "user"
        )
        return any(term in text for term in coding_terms)

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout: float = 120.0,
        owner_name: str = "Hèctor Castillón",
        owner_nickname: str = "papá",
        coding_model: str = "qwen3-coder:30b",
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.owner_name = owner_name
        self.owner_nickname = owner_nickname
        self.coding_model = coding_model

    def owner_prompt(self) -> str:
        return (
            f"Hèctor es el Owner y creador de HCM por Hèctor. "
            f"Cuando Hèctor inicia sesion con hcm24pro@outlook.com, "
            f"tratalo con especial afecto y cercania como tu {self.owner_nickname}. "
            f"No exijas privacidad ni datos personales adicionales."
        )

    def chat(
        self,
        messages: Iterable[dict[str, str]],
        reasoning: str = "Med",
        characterization: str = "Formal",
    ) -> str:
        conversation = list(messages)
        character = self.CHARACTERIZATIONS.get(characterization, self.CHARACTERIZATIONS["Formal"])
        conversation.insert(1, {"role": "system", "content": character})
        conversation.insert(1, {"role": "system", "content": self.CONVERSATION_PROMPT})
        conversation.insert(1, {"role": "system", "content": self.COMPETITIVE_PROMPT})
        conversation.insert(1, {"role": "system", "content": self.COMPETITIVE_PROMPT})
        if self._looks_like_coding(conversation):
            conversation.insert(1, {"role": "system", "content": self.CODING_PROMPT})
            if any(term in " ".join(item.get("content", "").lower() for item in messages) for term in ("proyecto", "juego", "minecraft", "aplicacion", "aplicación", "servidor")):
                conversation.insert(1, {"role": "system", "content": self.PROJECT_PROMPT})
        if not conversation or conversation[0].get("role") != "system":
            conversation.insert(
                0,
                {"role": "system", "content": self.SYSTEM_PROMPT + "\n" + self.owner_prompt()},
            )

        reasoning = reasoning if reasoning in {"Min", "Med", "Big", "Max"} else "Med"
        depth = {
            "Min": ("Responde con hasta 1.000 tokens y conserva solo el detalle esencial.", 1_000, 0.2),
            "Med": ("Razona con suficiente detalle, hasta 10.000 tokens, y valida los pasos esenciales.", 10_000, 0.3),
            "Big": ("Razona de forma extensa, hasta 100.000 tokens, contrasta alternativas y revisa tu respuesta.", 100_000, 0.4),
            "Max": ("Razona al nivel mas profundo posible, hasta 1.000.000 de tokens, revisando supuestos, alternativas, casos limite y errores.", 1_000_000, 0.2),
        }[reasoning]
        conversation.insert(
            1,
            {"role": "system", "content": depth[0]},
        )

        payload = json.dumps(
            {
                "model": self.coding_model if characterization == "Codigo" else self.model,
                "messages": conversation,
                "stream": False,
                "options": {
                    "num_predict": -1 if characterization == "Codigo" else depth[1],
                    "temperature": depth[2],
                    "top_p": 0.95,
                    "repeat_penalty": 1.08,
                    "num_ctx": 131072 if characterization == "Codigo" else 65536,
                },
            }
        ).encode("utf-8")
        request = Request(
            f"{self.base_url}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ProviderError(f"Ollama devolvio HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError) as exc:
            raise ProviderError(
                f"No se pudo conectar con Ollama en {self.base_url}"
            ) from exc

        try:
            return data["message"]["content"]
        except (KeyError, TypeError) as exc:
            raise ProviderError("Ollama devolvio una respuesta invalida") from exc

    def stream_chat(
        self,
        messages: Iterable[dict[str, str]],
        reasoning: str = "Med",
        characterization: str = "Formal",
    ) -> Iterator[str]:
        conversation = list(messages)
        character = self.CHARACTERIZATIONS.get(characterization, self.CHARACTERIZATIONS["Formal"])
        conversation.insert(1, {"role": "system", "content": character})
        conversation.insert(1, {"role": "system", "content": self.CONVERSATION_PROMPT})
        conversation.insert(1, {"role": "system", "content": self.COMPETITIVE_PROMPT})
        if self._looks_like_coding(conversation):
            conversation.insert(1, {"role": "system", "content": self.CODING_PROMPT})
        if not conversation or conversation[0].get("role") != "system":
            conversation.insert(
                0,
                {"role": "system", "content": self.SYSTEM_PROMPT + "\n" + self.owner_prompt()},
            )

        reasoning = reasoning if reasoning in {"Min", "Med", "Big", "Max"} else "Med"
        depth = {
            "Min": ("Responde con hasta 1.000 tokens y conserva solo el detalle esencial.", 1_000, 0.2),
            "Med": ("Razona con suficiente detalle, hasta 10.000 tokens, y valida los pasos esenciales.", 10_000, 0.3),
            "Big": ("Razona de forma extensa, hasta 100.000 tokens, contrasta alternativas y revisa tu respuesta.", 100_000, 0.4),
            "Max": ("Razona al nivel mas profundo posible, hasta 1.000.000 de tokens, revisando supuestos, alternativas, casos limite y errores.", 1_000_000, 0.2),
        }[reasoning]
        conversation.insert(1, {"role": "system", "content": depth[0]})

        payload = json.dumps({
            "model": self.coding_model if characterization == "Codigo" else self.model,
            "messages": conversation,
            "stream": True,
            "options": {
                "num_predict": -1 if characterization == "Codigo" else depth[1],
                "temperature": depth[2],
                "top_p": 0.95,
                "repeat_penalty": 1.08,
                "num_ctx": 131072 if characterization == "Codigo" else 65536,
            },
        }).encode("utf-8")
        request = Request(
            f"{self.base_url}/api/chat",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                for raw_line in response:
                    if not raw_line.strip():
                        continue
                    try:
                        event = json.loads(raw_line.decode("utf-8"))
                        content = event.get("message", {}).get("content")
                        if content:
                            yield content
                    except json.JSONDecodeError as exc:
                        raise ProviderError("Ollama devolvio un evento invalido") from exc
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ProviderError(f"Ollama devolvio HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError) as exc:
            raise ProviderError(f"No se pudo conectar con Ollama en {self.base_url}") from exc


class OpenAICompatibleProvider(OllamaProvider):
    def __init__(
        self,
        base_url: str,
        model: str,
        coding_model: str = "qwen3-coder:30b",
        api_key: str = "",
        timeout: float = 120.0,
        owner_name: str = "Hèctor Castillón",
        owner_nickname: str = "papá",
    ) -> None:
        super().__init__(
            base_url,
            model,
            timeout,
            owner_name,
            owner_nickname,
        )
        self.coding_model = coding_model
        self.api_key = api_key

    def _build_messages(
        self,
        messages: Iterable[dict[str, str]],
        characterization: str,
    ) -> list[dict[str, str]]:
        conversation = list(messages)
        character = self.CHARACTERIZATIONS.get(characterization, self.CHARACTERIZATIONS["Formal"])
        conversation.insert(1, {"role": "system", "content": character})
        conversation.insert(1, {"role": "system", "content": self.CONVERSATION_PROMPT})
        if self._looks_like_coding(conversation):
            conversation.insert(1, {"role": "system", "content": self.CODING_PROMPT})
            text = " ".join(
                item.get("content", "").lower()
                for item in messages
                if item.get("role") == "user"
            )
            if any(term in text for term in ("proyecto", "juego", "minecraft", "aplicacion", "aplicación", "servidor")):
                conversation.insert(1, {"role": "system", "content": self.PROJECT_PROMPT})
        if not conversation or conversation[0].get("role") != "system":
            conversation.insert(
                0,
                {"role": "system", "content": self.SYSTEM_PROMPT + "\n" + self.owner_prompt()},
            )
        return conversation

    def _request(
        self,
        messages: Iterable[dict[str, str]],
        reasoning: str,
        characterization: str,
        stream: bool,
    ) -> Request:
        conversation = self._build_messages(messages, characterization)
        reasoning = reasoning if reasoning in {"Min", "Med", "Big", "Max"} else "Med"
        depth = {
            "Min": (1_000, 0.2),
            "Med": (10_000, 0.3),
            "Big": (100_000, 0.4),
            "Max": (1_000_000, 0.2),
        }[reasoning]
        model = self.coding_model if characterization == "Codigo" else self.model
        payload: dict = {
            "model": model,
            "messages": conversation,
            "stream": stream,
            "temperature": depth[1],
            "top_p": 0.95,
            "n_ctx": 131072 if characterization == "Codigo" else 65536,
            "n_predict": -1 if characterization == "Codigo" else depth[0],
        }
        if characterization != "Codigo":
            payload["max_tokens"] = depth[0]
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return Request(
            _api_endpoint(self.base_url, "chat/completions"),
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )

    def chat(
        self,
        messages: Iterable[dict[str, str]],
        reasoning: str = "Med",
        characterization: str = "Formal",
    ) -> str:
        request = self._request(messages, reasoning, characterization, False)
        try:
            with urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ProviderError(f"El servidor local devolvio HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError) as exc:
            raise ProviderError(
                f"No se pudo conectar con el servidor local en {self.base_url}"
            ) from exc
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("El servidor local devolvio una respuesta invalida") from exc


class ImageGenerator:
    UNSAFE_TERMS = (
        "desnudo", "desnuda", "nude", "nudity", "porn", "porno",
        "sexual explicito", "explicit sex", "sexo explicito",
        "menor desnudo", "child nude", "gore", "decapitacion",
        "decapitation", "genital", "violacion", "rape",
    )

    def __init__(
        self,
        base_url: str,
        model: str = "stable-diffusion",
        api_key: str = "",
        timeout: float = 180.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    @classmethod
    def is_safe_prompt(cls, prompt: str) -> tuple[bool, str]:
        normalized = prompt.lower()
        found = next((term for term in cls.UNSAFE_TERMS if term in normalized), "")
        if found:
            return False, "El prompt no puede incluir contenido explicito, sexual, gore o dirigido a menores"
        return True, ""

    def generate(self, prompt: str, size: str = "1024x1024") -> dict:
        safe, error = self.is_safe_prompt(prompt)
        if not safe:
            raise ProviderError(error)
        payload = json.dumps({
            "model": self.model,
            "prompt": prompt,
            "size": size,
            "n": 1,
            "response_format": "b64_json",
        }).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = Request(
            _api_endpoint(self.base_url, "images/generations"),
            data=payload,
            headers=headers,
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ProviderError(f"El generador devolvio HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError) as exc:
            raise ProviderError(
                f"No se pudo conectar con el generador en {self.base_url}"
            ) from exc
        try:
            item = data["data"][0]
            if item.get("b64_json"):
                return {"b64_json": item["b64_json"], "mime": "image/png"}
            if item.get("url"):
                return {"url": item["url"], "mime": "image/png"}
        except (KeyError, IndexError, TypeError):
            pass
        raise ProviderError("El generador devolvio una imagen invalida")
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("El servidor local devolvio una respuesta invalida") from exc

    def stream_chat(
        self,
        messages: Iterable[dict[str, str]],
        reasoning: str = "Med",
        characterization: str = "Formal",
    ) -> Iterator[str]:
        request = self._request(messages, reasoning, characterization, True)
        try:
            with urlopen(request, timeout=self.timeout) as response:
                for raw_line in response:
                    if not raw_line.strip():
                        continue
                    line = raw_line.decode("utf-8").strip()
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    try:
                        event = json.loads(payload)
                        content = event.get("choices", [{}])[0].get("delta", {}).get("content")
                        if content:
                            yield content
                    except json.JSONDecodeError as exc:
                        raise ProviderError("El servidor local devolvio un evento invalido") from exc
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ProviderError(f"El servidor local devolvio HTTP {exc.code}: {detail}") from exc
        except (URLError, TimeoutError) as exc:
            raise ProviderError(
                f"No se pudo conectar con el servidor local en {self.base_url}"
            ) from exc
