"""
Decorador mínimo @tool compatible con BasicMcpRouter
---------------------------------------------------
Acepta cualquier metadato keyword que quieras añadir
(name, description, parameters, examples, etc.).
Los guarda en `fn._mcp_meta` para que el router o el
manifest los pueda usar luego.
"""

import inspect
from typing import Callable, Any, Dict

def tool(
    description: str | None = None,
    *,                    # lo que sigue son solo keyword‑args
    name: str | None = None,
    **extra_meta          # ← captura parámetros arbitrarios (parameters=…, examples=…)
):
    def decorator(fn: Callable) -> Callable:
        meta: Dict[str, Any] = {
            "name":        name or fn.__name__,
            "description": description or (fn.__doc__ or ""),
            "signature":   str(inspect.signature(fn)),
            **extra_meta,                      # mergea lo que venga
        }
        fn._mcp_meta = meta
        return fn
    return decorator
