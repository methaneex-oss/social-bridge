"""Read-only GitHub REST API connector using encrypted API-key connections."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from social_bridge.connections import ConnectionStore
from social_bridge.integrations.registry import ConnectorManifest, IntegrationRegistry, ToolDefinition

GITHUB_API = "https://api.github.com"
GITHUB_API_VERSION = "2022-11-28"


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_NO_REDIRECT_OPENER = urllib.request.build_opener(_NoRedirectHandler)


def github_request(
    connection_id: str, method: str, path: str,
    payload: dict[str, Any] | None = None,
) -> Any:
    token = ConnectionStore().get_api_key(connection_id)
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        GITHUB_API + path,
        data=body,
        method=method.upper(),
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "X-GitHub-Api-Version": GITHUB_API_VERSION,
            **({"Content-Type": "application/json"} if body is not None else {}),
        },
    )
    try:
        with _NO_REDIRECT_OPENER.open(request, timeout=30) as response:
            raw = response.read(2 * 1024 * 1024)
    except urllib.error.HTTPError as exc:
        try:
            error_body = exc.read(64 * 1024)
            detail = json.loads(error_body.decode("utf-8"))
            message = detail.get("message", "request rejected") if isinstance(detail, dict) else "request rejected"
        except Exception:
            message = "request rejected"
        finally:
            exc.close()
        raise RuntimeError(f"GitHub API HTTP {exc.code}: {message}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"GitHub API unavailable: {exc.reason}") from exc
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("GitHub API returned invalid JSON") from exc


def _authenticated_user(args):
    user = github_request(args["connection_id"], "GET", "/user")
    return {
        "id": user.get("id"),
        "login": user.get("login"),
        "name": user.get("name"),
        "html_url": user.get("html_url"),
    }


def _list_repositories(args):
    query = urllib.parse.urlencode({
        "per_page": min(max(int(args.get("per_page", 30)), 1), 100),
        "sort": args.get("sort", "updated"),
        "visibility": args.get("visibility", "all"),
    })
    repositories = github_request(
        args["connection_id"], "GET", "/user/repos?" + query,
    )
    if not isinstance(repositories, list):
        raise RuntimeError("GitHub repository listing returned an unexpected response")
    return [{
        "id": item.get("id"),
        "name": item.get("name"),
        "full_name": item.get("full_name"),
        "private": item.get("private"),
        "html_url": item.get("html_url"),
        "description": item.get("description"),
    } for item in repositories if isinstance(item, dict)]


def _tool(name, description, properties, required, executor, *, required_scopes=()):
    if required_scopes:
        required = list(dict.fromkeys([*required, "connection_id"]))
    return ToolDefinition(
        name=name,
        description=description,
        input_schema={
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False,
        },
        executor=executor,
        required_scopes=required_scopes,
    )


def register_github_connector(registry: IntegrationRegistry) -> None:
    connection_id = {"type": "string"}
    registry.register(ConnectorManifest(
        key="github",
        display_name="GitHub",
        description="Read authenticated account and repository information using an encrypted GitHub token connection.",
        categories=("developer-tools", "code-hosting", "project-management"),
        auth_methods=("api_key",),
        docs_url="https://docs.github.com/en/rest",
        tools=(
            _tool(
                "github_get_authenticated_user",
                "Get the authenticated GitHub user's basic profile.",
                {"connection_id": connection_id}, ["connection_id"],
                _authenticated_user, required_scopes=("github:user:read",),
            ),
            _tool(
                "github_list_repositories",
                "List repositories accessible to the connected GitHub account.",
                {
                    "connection_id": connection_id,
                    "per_page": {"type": "integer"},
                    "sort": {"type": "string", "enum": ["created", "updated", "pushed", "full_name"]},
                    "visibility": {"type": "string", "enum": ["all", "public", "private"]},
                },
                ["connection_id"], _list_repositories,
                required_scopes=("github:repo:read",),
            ),
        ),
    ))
