# utils/basic_router.py
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import JSONResponse
import inspect
from typing import Callable, Dict, Any, Optional


class BasicMcpRouter:
    """
    Router MCP mínimo para exponer funciones como herramientas HTTP.
    - Prefijo por defecto: /mcp/mcp
    - Cada tool se expone como POST /<nombre_tool>
    - Soporta body directo y anidado (data/payload)
    """
    def __init__(self, prefix: str = "/mcp"):
        self.router = APIRouter(prefix=prefix)
        self.tools: Dict[str, Dict[str, Any]] = {}

    # --------- Helpers internos ---------
    @staticmethod
    def _normalize_payload(payload: Any) -> Dict[str, Any]:
        """
        Acepta:
          { ... }
          { "data": { ... } }
          { "payload": { ... } }
        Devuelve siempre un dict plano con los kwargs previstos.
        """
        if isinstance(payload, dict):
            if "data" in payload and isinstance(payload["data"], dict):
                return payload["data"]
            if "payload" in payload and isinstance(payload["payload"], dict):
                return payload["payload"]
            return payload
        return {}

    # --------- Registro de tools ---------
    def tool(self, name: Optional[str] = None, description: Optional[str] = None):
        """
        Decorador para registrar una función como tool.
        Uso:
          @tool
          def mi_tool(...): ...

          @tool(name="parse_trip", description="Extrae destino/fechas/presupuesto")
          def parse_trip(...): ...
        """
        def decorator(fn: Callable):
            tool_name = name or fn.__name__
            sig = inspect.signature(fn)

            # Derivar metadatos de parámetros a partir de la firma.
            params_meta = []
            for p in sig.parameters.values():
                # Ignorar *args y **kwargs en el meta
                if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
                    continue
                params_meta.append({
                    "name": p.name,
                    "required": p.default is inspect._empty,
                    "annotation": getattr(p.annotation, "__name__", str(p.annotation)) if p.annotation else None
                })

            self.tools[tool_name] = {
                "fn": fn,
                "description": description or (fn.__doc__.strip() if fn.__doc__ else ""),
                "params": params_meta,
                "endpoint": f"/{tool_name}",
                "method": "POST",
            }

            @self.router.post(f"/{tool_name}")
            async def _endpoint(request: Request):
                # Leer JSON del body
                try:
                    raw = await request.json()
                except Exception:
                    raw = {}

                payload = self._normalize_payload(raw)

                # Si la función NO tiene **kwargs, filtra a los parámetros conocidos
                try:
                    accepts_kwargs = any(
                        p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
                    )
                    if not accepts_kwargs:
                        payload = {k: v for k, v in payload.items() if k in sig.parameters}

                    print(f"[MCP] {tool_name} payload:", payload)  # DEBUG útil

                    if inspect.iscoroutinefunction(fn):
                        result = await fn(**payload)
                    else:
                        result = fn(**payload)

                    # Asegurar respuesta JSON serializable
                    if isinstance(result, (dict, list)):
                        return JSONResponse(result)
                    return JSONResponse({"result": result})
                except TypeError as te:
                    # Faltan parámetros o nombres no válidos
                    raise HTTPException(status_code=400, detail=str(te))
                except Exception as e:
                    # Errores internos del tool
                    raise HTTPException(status_code=500, detail=str(e))

            return fn

        return decorator

    # --------- Rutas de metadatos ---------
    def add_meta_routes(self):
        @self.router.get("/tool_manifest.json")
        async def tool_manifest():
            """
            Manifest sencillo para inspección/diagnóstico.
            """
            return {
                "mcp": "0.1",
                "transport": "http",
                "tools": [
                    {
                        "name": name,
                        "description": meta["description"],
                        "endpoint": meta["endpoint"],
                        "method": meta["method"],
                        "parameters": meta["params"],
                    }
                    for name, meta in self.tools.items()
                ],
            }

        @self.router.get("/health")
        async def health():
            return {"status": "ok", "tools": list(self.tools.keys())}


# --------- Singleton + helper decorador ---------
basic_mcp_router = BasicMcpRouter()
basic_mcp_router.add_meta_routes()

def tool(*args, **kwargs):
    """
    Permite usar:
      @tool
      def x(...): ...

    y también:
      @tool(name="x", description="...")
      def x(...): ...
    """
    # Caso @tool sin argumentos
    if args and callable(args[0]) and not kwargs:
        return basic_mcp_router.tool()(args[0])
    # Caso @tool(name=..., description=...)
    return basic_mcp_router.tool(**kwargs)
