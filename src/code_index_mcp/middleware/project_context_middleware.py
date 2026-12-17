"""
Project Context Middleware - Extract project path from HTTP header.

This middleware reads the `Mcp-Project-Path` header from incoming requests
and sets the request context for per-project index manager isolation.
"""

from __future__ import annotations

import logging

from starlette.types import ASGIApp, Receive, Scope, Send

from ..request_context import reset_request_project_path, set_request_project_path

logger = logging.getLogger(__name__)

PROJECT_PATH_HEADER = b"mcp-project-path"


class ProjectContextMiddleware:
    """Middleware to extract and set project context from HTTP headers.

    The proxy sends the project path via the `Mcp-Project-Path` header,
    allowing this middleware to set the request-scoped context before
    the request is processed.

    This is implemented as a pure ASGI middleware rather than using
    ``BaseHTTPMiddleware`` (which is no longer available in Starlette 1.x),
    so it can be registered with ``app.add_middleware(ProjectContextMiddleware)``.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Only HTTP requests carry the project context header.
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        project_path = self._get_project_path(scope)

        if project_path:
            logger.debug(f"[Middleware] Project path from header: {project_path}")

        token = set_request_project_path(project_path)

        try:
            # Process the request
            await self.app(scope, receive, send)
        finally:
            # Restore any previous context after request completes
            reset_request_project_path(token)

    @staticmethod
    def _get_project_path(scope: Scope) -> str | None:
        """Read the `Mcp-Project-Path` header (case-insensitively) from the scope."""
        for raw_name, raw_value in scope.get("headers") or ():
            if raw_name.lower() == PROJECT_PATH_HEADER:
                return raw_value.decode("latin-1")
        return None
