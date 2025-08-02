"""from fastapi import FastAPI
from utils.basic_ruter import basic_mcp_router  # importa el singleton
import tools 
app = FastAPI(title="Travel MCP Agent")

# Crea el router MCP y registra las herramientas
app = FastAPI()
app.include_router(basic_mcp_router.router)

@app.get("/")
def root():
    return {"status": "ok"}


# Debug: imprime todas las rutas al arrancar
for r in app.router.routes:
    print("→", r.path, r.methods)
"""