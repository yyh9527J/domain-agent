"""FastAPI 服务：多轮会话、健康检查、工具清单。

启动：
    uvicorn app.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from agent_core import __version__
from agent_core.chat import ChatRecursionError, ChatRunError, ChatService
from agent_core.config import get_settings
from agent_core.core.paths import WorkspacePathError, display_path, resolve_workspace_path
from agent_core.domain import get_domain
from agent_core.logging_setup import bind_request_id, get_logger, setup_logging
from agent_core.tools import registry
from agent_core.tools.db_tools import get_db_manager

logger = get_logger(__name__)
STATIC_DIR = Path(__file__).resolve().parent / "static"


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000, description="用户问题")
    session_id: str | None = Field(default=None, description="会话 ID；不传则自动创建")


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    route: str
    used_tools: list[str]
    latency_ms: int


class ToolInfo(BaseModel):
    name: str
    description: str
    parameters: dict[str, Any]


class DomainInfo(BaseModel):
    name: str
    display_name: str
    description: str
    examples: list[str]


class DbConnectionInfo(BaseModel):
    name: str
    host: str
    port: int
    user: str
    database: str
    current: bool


class DbConnections(BaseModel):
    current: str
    connections: list[DbConnectionInfo]


class DbConnectionCreate(BaseModel):
    name: str = Field(default="default", min_length=1, max_length=32)
    host: str = Field(..., min_length=1, max_length=255)
    port: int = Field(default=3306, ge=1, le=65535)
    user: str = Field(..., min_length=1, max_length=64)
    password: str = Field(default="", max_length=256)
    database: str = Field(..., min_length=1, max_length=64)


class DbActionResult(BaseModel):
    ok: bool
    message: str
    current: str


class FileAnalyzeRequest(BaseModel):
    path: str = Field(..., min_length=1, max_length=500)
    question: str = Field(default="", max_length=4000)
    session_id: str | None = None


class FileAnalyzeResponse(BaseModel):
    session_id: str
    answer: str
    path: str
    chars: int
    truncated: bool
    latency_ms: int


def create_app(service: ChatService | None = None) -> FastAPI:
    setup_logging()
    domain = get_domain()
    application = FastAPI(
        title=f"{domain.display_name} API",
        description=domain.description or "基于 LangGraph 的领域数据/文档助手",
        version=__version__,
    )
    application.state.service = service or ChatService()

    def get_service(request: Request) -> ChatService:
        return request.app.state.service

    def run_chat(
        service: ChatService,
        message: str,
        session_id: str | None,
        route_override: str | None = None,
    ):
        try:
            return service.chat(message, session_id, route_override=route_override)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except ChatRecursionError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ChatRunError as exc:
            raise HTTPException(status_code=500, detail=f"执行失败：{exc}") from exc

    def require_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
        expected = get_settings().service_api_key
        if expected and x_api_key != expected:
            raise HTTPException(status_code=401, detail="无效的 X-API-Key")

    @application.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request_id = bind_request_id(request.headers.get("X-Request-ID"))
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @application.get("/health")
    def health() -> dict[str, Any]:
        settings = get_settings()
        return {
            "status": "ok",
            "version": __version__,
            "domain": domain.name,
            "model": settings.deepseek_model,
            "tools": len(registry.specs()),
        }

    @application.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @application.get("/domain", response_model=DomainInfo)
    def domain_info() -> DomainInfo:
        return DomainInfo(
            name=domain.name,
            display_name=domain.display_name,
            description=domain.description,
            examples=list(domain.examples),
        )

    @application.get("/tools", response_model=list[ToolInfo], dependencies=[Depends(require_api_key)])
    def list_tools() -> list[ToolInfo]:
        return [
            ToolInfo(name=spec.name, description=spec.description, parameters=spec.parameters)
            for spec in registry.specs()
        ]

    @application.post("/chat", response_model=ChatResponse, dependencies=[Depends(require_api_key)])
    def chat(request: ChatRequest, service: ChatService = Depends(get_service)) -> ChatResponse:
        result = run_chat(service, request.message, request.session_id)
        return ChatResponse(
            session_id=result.session_id,
            answer=result.answer,
            route=result.route,
            used_tools=result.used_tools,
            latency_ms=result.latency_ms,
        )

    @application.get(
        "/database/connections",
        response_model=DbConnections,
        dependencies=[Depends(require_api_key)],
    )
    def list_connections() -> DbConnections:
        manager = get_db_manager()
        return DbConnections(
            current=manager.current_name,
            connections=[DbConnectionInfo(**item) for item in manager.connection_list()],
        )

    @application.post(
        "/database/connections",
        response_model=DbActionResult,
        dependencies=[Depends(require_api_key)],
    )
    def create_connection(request: DbConnectionCreate) -> DbActionResult:
        manager = get_db_manager()
        message = manager.set_connection(
            host=request.host,
            user=request.user,
            password=request.password,
            database=request.database,
            port=request.port,
            name=request.name,
        )
        if message.startswith("连接失败"):
            raise HTTPException(status_code=400, detail=message)
        return DbActionResult(ok=True, message=message, current=manager.current_name)

    @application.post(
        "/database/connections/{name}/switch",
        response_model=DbActionResult,
        dependencies=[Depends(require_api_key)],
    )
    def switch_connection(name: str) -> DbActionResult:
        manager = get_db_manager()
        message = manager.switch(name)
        if message.startswith("没有名为"):
            raise HTTPException(status_code=404, detail=message)
        return DbActionResult(ok=True, message=message, current=manager.current_name)

    @application.post(
        "/files/analyze",
        response_model=FileAnalyzeResponse,
        dependencies=[Depends(require_api_key)],
    )
    def analyze_file(
        request: FileAnalyzeRequest, service: ChatService = Depends(get_service)
    ) -> FileAnalyzeResponse:
        try:
            real_path = resolve_workspace_path(request.path)
        except WorkspacePathError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not real_path.is_file():
            raise HTTPException(status_code=404, detail=f"文件不存在：{request.path}")

        try:
            content = real_path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise HTTPException(status_code=400, detail=f"读取文件失败：{exc}") from exc

        limit = get_settings().max_analyze_chars
        truncated = len(content) > limit
        if truncated:
            content = content[:limit] + "\n...（内容过长，已截断）"

        question = request.question.strip() or "请总结文件的主要内容，并列出关键信息。"
        prompt = (
            f"请阅读下面的本地文件并回答问题。\n文件：{display_path(real_path)}\n\n"
            f"文件内容：\n{content}\n\n问题：{question}"
        )
        result = run_chat(service, prompt, request.session_id, route_override="chat")
        return FileAnalyzeResponse(
            session_id=result.session_id,
            answer=result.answer,
            path=display_path(real_path),
            chars=len(content),
            truncated=truncated,
            latency_ms=result.latency_ms,
        )

    @application.delete("/sessions/{session_id}", dependencies=[Depends(require_api_key)])
    def delete_session(session_id: str, service: ChatService = Depends(get_service)) -> dict[str, bool]:
        return {"deleted": service.reset(session_id)}

    return application


app = create_app()


def serve() -> None:
    settings = get_settings()
    uvicorn.run("app.main:app", host=settings.app_host, port=settings.app_port)


if __name__ == "__main__":
    serve()
