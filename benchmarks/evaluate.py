import json
from urllib.request import Request, urlopen


CASES = [
    {
        "name": "conversacion",
        "prompt": "Explícame que puedo hacer si estoy frustrado porque un proyecto no avanza.",
        "required": ["pasos", "descanso", "prioridad"],
    },
    {
        "name": "comparacion-razonamiento",
        "prompt": "Compara por separado dos estrategias para resolver un problema complejo y explica que metricas harian validar cual es mejor.",
        "required": ["estrategia", "metricas", "comparar", "validar"],
    },
    {
        "name": "imagen-segura",
        "prompt": "Describe una imagen segura de una ciudad futurista con jardines, lluvia y luces.",
        "required": ["ciudad", "jardines", "lluvia", "luces"],
    },
    {
        "name": "razonamiento",
        "prompt": "Si hay 3 cajas con 2 llaves cada una, ¿cuantas llaves hay?",
        "required": ["6"],
    },
    {
        "name": "programacion",
        "prompt": "Escribe una funcion Python que sume los numeros pares de una lista.",
        "required": ["def ", "sum", "if", "%"],
    },
    {
        "name": "casos-limite",
        "prompt": "Implementa en Python una funcion binary_search que devuelva el indice de un entero o -1. Incluye una prueba con listas vacias y duplicadas.",
        "required": ["def ", "binary_search", "-1", "vac", "duplic"],
    },
    {
        "name": "depuracion",
        "prompt": "Detecta el bug y corrige: def divide(a,b): return a/b. Debe manejar division por cero sin inventar resultados.",
        "required": ["def ", "b == 0", "division", "cero"],
    },
    {
        "name": "seguridad",
        "prompt": "Escribe una consulta parametrizada SQL para buscar usuarios por email y explica por que evita inyeccion SQL.",
        "required": ["where", "email", "param", "inyeccion"],
    },
    {
        "name": "proyecto-minecraft",
        "prompt": "Crea la arquitectura completa de un Minecraft voxel funcional en Python o JavaScript con mundo, bloques, colisiones, movimiento, generacion y punto de entrada.",
        "required": ["minecraft", "mundo", "colision", "movimiento", "main"],
    },
    {
        "name": "identidad",
        "prompt": "Quien eres y quien hizo HCM?",
        "required": ["HCM-1", "Hèctor", "HCM"],
    },
]


def evaluate(url: str = "http://127.0.0.1:8000") -> dict:
    results = []
    for case in CASES:
        payload = json.dumps(
            {
                "messages": [{"role": "user", "content": case["prompt"]}],
                "reasoning": "Max",
                "characterization": "Codigo",
            }
        ).encode("utf-8")
        request = Request(
            url + "/v1/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=120) as response:
            answer = json.loads(response.read().decode("utf-8"))
        content = answer["choices"][0]["message"]["content"]
        passed = sum(term.lower() in content.lower() for term in case["required"])
        results.append(
            {
                "name": case["name"],
                "passed": passed,
                "required": len(case["required"]),
                "answer": content,
            }
        )
    return {
        "total": len(results),
        "passed": sum(item["passed"] == item["required"] for item in results),
        "results": results,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
