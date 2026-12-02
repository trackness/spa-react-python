import json

from fastapi import APIRouter, Request, Response

router = APIRouter()


@router.get("/runtime-config.js", include_in_schema=False)
def runtime_config(request: Request) -> Response:
    config = request.app.state.telemetry.settings.runtime_config()
    return Response(
        "window.__RUNTIME_CONFIG__ = " + json.dumps(config) + ";\n",
        media_type="text/javascript",
        headers={"Cache-Control": "no-cache"},
    )
