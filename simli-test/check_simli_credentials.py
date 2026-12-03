"""Validate Simli token creation without joining LiveKit or starting a video stream."""

import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv


def main():
    # Railway environment variables take precedence over local development files.
    load_dotenv(Path(__file__).resolve().parent / ".env", override=False)
    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
    key = os.getenv("SIMLI_API_KEY", "")
    face = os.getenv("SIMLI_FACE_ID", "").strip()
    problems = []
    if not key:
        problems.append("SIMLI_API_KEY no tiene valor.")
    elif key != key.strip() or any(c.isspace() for c in key):
        problems.append("SIMLI_API_KEY contiene espacios o saltos de línea.")
    elif key.startswith(("\"", "'", "Bearer ")):
        problems.append("SIMLI_API_KEY contiene comillas o un prefijo Bearer.")
    if not face:
        problems.append("SIMLI_FACE_ID no tiene valor.")
    if problems:
        print("CONFIGURACIÓN INVÁLIDA: " + " ".join(problems))
        return 2

    request = Request(
        "https://api.simli.ai/compose/token",
        data=json.dumps({
            "faceId": face,
            "handleSilence": True,
            "maxSessionLength": 60,
            "maxIdleTime": 30,
        }).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-simli-api-key": key},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.load(response)
            if not isinstance(payload, dict) or not payload.get("session_token"):
                print("RESPUESTA INESPERADA: Simli no devolvió un token de sesión.")
                return 3
        print("SIMLI OK: aceptó la solicitud de token. No se inició video ni una llamada.")
        return 0
    except HTTPError as error:
        # Do not print the response body: Simli may include a token even on HTTP 401.
        if error.code == 401:
            print("SIMLI HTTP 401: la clave enviada no fue aceptada por Simli.")
        elif error.code == 403:
            print("SIMLI HTTP 403: la cuenta no tiene permiso para esta operación.")
        else:
            print(f"SIMLI HTTP {error.code}: la solicitud de token fue rechazada.")
        return 1
    except (URLError, TimeoutError, OSError):
        print("SIN CONEXIÓN: no se pudo contactar con Simli; no confirma una clave inválida.")
        return 3
    except (ValueError, TypeError):
        print("RESPUESTA INESPERADA: Simli no devolvió JSON válido.")
        return 3


if __name__ == "__main__":
    sys.exit(main())
