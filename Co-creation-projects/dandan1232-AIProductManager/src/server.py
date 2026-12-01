"""Small loopback-only HTTP application using Python's standard library."""
from __future__ import annotations

import copy
import json
import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .config import AppError, ROOT, Settings
from .report_compare import compare_reports
from .services import HelloAgentsBackend, TavilySearch
from .workflow import ACCEPTANCE_STATUSES, Store, Workflow, first_release_requirements, review_import_preview, string


REPORT_EXPORTS = ("export", "release-checklist", "acceptance-export")


def project_response(state: dict) -> dict:
    response = state.copy()
    response["history_count"] = len(response.pop("report_history", []))
    return response


def version_summary(version: dict) -> dict:
    return {key: version[key] for key in ("id", "title", "generated_at", "archived_at")}


def render_release_checklist(title: str, requirements: list[dict]) -> str:
    if not requirements:
        raise AppError("请先在功能评审中将至少一项标为「首版做」。", 409)
    lines = [f"# {title} · 首版开发清单", ""]
    for requirement in requirements:
        name = " ".join(requirement["name"].splitlines())
        description = "\n    ".join(requirement["description"].splitlines())
        acceptance = "\n    ".join(requirement["acceptance"].splitlines())
        lines.extend([f"- [ ] **{requirement['id']} {name}**",
                      f"  - **功能说明** {description}", f"  - **验收条件** {acceptance}", ""])
    return "\n".join(lines)


def render_acceptance_suite(state: dict) -> str:
    suite = state.get("acceptance_suite")
    if not suite or suite["report_id"] != state.get("report_id"):
        raise AppError("请先生成当前首版的验收用例。", 409)
    lines = [f"# {state['title']} · 首版验收用例", "",
             "> 验收状态由用户在执行用例后记录。", ""]
    for case in suite["cases"]:
        name = " ".join(case["name"].splitlines())
        status = ACCEPTANCE_STATUSES[case["status"]]
        lines.extend([f"## {case['requirement_id']} {name}", "", f"**验收状态** {status}", "",
                      "### 原验收条件", "", case["acceptance"], "", "### 操作步骤", ""])
        for index, step in enumerate(case["steps"], 1):
            indented_step = "\n   ".join(step.splitlines())
            lines.append(f"{index}. {indented_step}")
        lines.extend(["", "### 预期结果", "", case["expected"], ""])
    return "\n".join(lines)


class Application:
    def __init__(self, settings: Settings, db_path: Path, backend_factory=HelloAgentsBackend, search_factory=None):
        self.settings = settings
        self.store = Store(db_path)
        self.backend_factory = backend_factory
        self.search_factory = search_factory or (lambda cfg: TavilySearch(cfg.search_key))
        self.lock = threading.RLock()

    def workflow(self) -> Workflow:
        cfg = copy.copy(self.settings)
        return Workflow(self.store, self.backend_factory(cfg), self.search_factory(cfg))

    def launch(self, state, workflow, action, *, online: bool | None = None):
        state.update(busy=True, error="", retry_action=action)
        if online is not None:
            state["online"] = online
        self.store.save(state)

        def fail(message):
            saved = self.store.get(state["id"])
            saved.update(busy=False, error=message)
            self.store.save(saved)

        def work():
            try:
                args = () if online is None else (online,)
                getattr(workflow, action)(state, *args)
            except AppError as exc:
                fail(str(exc))
            except Exception:
                fail("处理没有完成，请重试。若仍失败，请检查服务配置与模型输出格式。")

        try:
            threading.Thread(target=work, daemon=True).start()
        except RuntimeError:
            fail("暂时无法启动任务，请重试。")
        return self.store.get(state["id"])

    def dispatch(self, path: str, body: dict) -> dict:
        with self.lock:
            if path == "/api/settings":
                if any(p.get("busy") for p in self.store.list()):
                    raise AppError("任务运行期间请稍后再修改连接设置。", 409)
                new = copy.copy(self.settings)
                new.model = string(body.get("model", new.model), 150)
                new.base_url = string(body.get("base_url", new.base_url), 1000).rstrip("/")
                # Blank input preserves the existing secret; keys never travel back to the browser.
                for key, attr in (("api_key", "api_key"), ("search_key", "search_key")):
                    value = string(body.get(key, ""), 2000)
                    if value:
                        setattr(new, attr, value)
                new.validate()
                self.settings = new
                return new.public()
            workflow = self.workflow()
            if path == "/api/projects":
                self.settings.validate()
                state = workflow.create(body.get("idea", ""), persist=False)
                return self.launch(state, workflow, "interview")
            parts = path.strip("/").split("/")
            if len(parts) != 4 or parts[:2] != ["api", "projects"]:
                raise AppError("接口不存在。", 404)
            state, action = self.store.get(parts[2]), parts[3]
            if state["busy"]:
                raise AppError("这个项目正在处理中，请稍候。", 409)
            questions = body.get("pending_questions")
            if action == "answer":
                self.settings.validate()
                workflow.add_answer(state, body.get("answer", ""), body.get("edits"), questions, persist=False)
                return self.launch(state, workflow, "interview")
            if action == "draft":
                workflow.save_draft(state, body.get("edits", {}), questions)
            elif action == "confirm":
                workflow.confirm(state, body.get("brief", {}), questions)
            elif action == "reopen":
                workflow.reopen(state)
            elif action == "review":
                workflow.review_requirement(state, body.get("index"), body.get("decision"),
                                            body.get("acceptance"), body.get("report_id"))
            elif action == "review-import":
                if not all(key in body for key in ("report_id", "source_version_id", "acceptance_suite_id")):
                    raise AppError("请先读取可带入的评审，再提交选择。")
                workflow.import_reviews(state, body.get("indices"), body["report_id"],
                                        body["source_version_id"], body["acceptance_suite_id"])
            elif action == "generate-acceptance":
                if not state["report"] or not first_release_requirements(state):
                    raise AppError("请先生成 PRD，然后在功能评审中将至少一项标为「首版做」。", 409)
                if state.get("acceptance_suite"):
                    raise AppError("当前首版已经生成验收用例。", 409)
                self.settings.validate()
                return self.launch(state, workflow, "generate_acceptance")
            elif action == "mark-acceptance":
                workflow.mark_acceptance(state, body.get("suite_id"), body.get("requirement_id"), body.get("status"))
            elif action == "generate":
                self.settings.validate()
                if state["confirmed_brief"] is None:
                    raise AppError("请先确认需求。", 409)
                online = body.get("online", True)
                if not isinstance(online, bool):
                    raise AppError("联网选项必须是布尔值。")
                if online and not self.settings.search_key:
                    raise AppError("请先配置 Tavily 搜索密钥，或取消勾选联网竞品研究。", 503)
                return self.launch(state, workflow, "generate", online=online)
            elif action == "retry":
                self.settings.validate()
                if not state["error"]:
                    raise AppError("当前没有失败的任务。", 409)
                previous = state.get("retry_action", "interview")
                online = state.get("online", False) if previous == "generate" else None
                return self.launch(state, workflow, previous, online=online)
            else:
                raise AppError("接口不存在。", 404)
            return self.store.get(state["id"])


def make_server(app: Application, port: int = 8765) -> ThreadingHTTPServer:
    static = ROOT / "web"

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def respond(self, status, content, content_type="application/json; charset=utf-8", filename=None):
            data = json.dumps(content, ensure_ascii=False).encode() if content_type.startswith("application/json") else content
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            self.wfile.write(data)

        def export_report(self, state: dict, action: str, *, archived: bool = False):
            if action == "export":
                content, filename = state["report"], "product-requirements"
            elif action == "release-checklist":
                requirements = state["first_release"] if archived else first_release_requirements(state)
                if archived and not requirements:
                    raise AppError("这个历史版本没有首版开发清单。", 404)
                content, filename = render_release_checklist(state["title"], requirements), "first-release-checklist"
            else:
                if archived and not state["acceptance_suite"]:
                    raise AppError("这个历史版本没有验收记录。", 404)
                content, filename = render_acceptance_suite(state), "first-release-acceptance"
            if archived:
                filename += f"-{state['id'][:8]}"
            self.respond(200, content.encode("utf-8"), "text/markdown; charset=utf-8", filename + ".md")

        def get_report_history(self, state: dict, parts: list[str]):
            history = state.get("report_history", [])
            if not parts:
                self.respond(200, [version_summary(version) for version in history])
                return
            if len(parts) != 1 and (len(parts) != 2 or parts[1] not in REPORT_EXPORTS):
                raise AppError("接口不存在。", 404)
            version = next((entry for entry in history if entry["id"] == parts[0]), None)
            if version is None:
                raise AppError("未找到这个历史版本。", 404)
            if len(parts) == 2:
                self.export_report(version, parts[1], archived=True)
                return
            suite = version["acceptance_suite"]
            self.respond(200, {**version_summary(version), "report": version["report"],
                               "first_release": version["first_release"],
                               "acceptance_cases": suite["cases"] if suite else []})

        def compare_previous(self, state: dict):
            history = state.get("report_history", [])
            if not state.get("report") or not history:
                raise AppError("有当前 PRD 和历史版本后，才能进行对比。", 409)
            previous = history[0]
            self.respond(200, {
                "previous": version_summary(previous),
                "current": {"id": state.get("report_id"), "title": state["title"],
                            "generated_at": state.get("report_generated_at")},
                "sections": compare_reports(previous["report"], state["report"]),
            })

        def do_GET(self):
            path = urlparse(self.path).path
            try:
                if path == "/api/health":
                    self.respond(200, app.settings.public())
                elif path == "/api/projects":
                    self.respond(200, app.store.list())
                elif path.startswith("/api/projects/"):
                    parts = path.strip("/").split("/")
                    state = app.store.get(parts[2])
                    if len(parts) == 3:
                        self.respond(200, project_response(state))
                    elif parts[3] == "history":
                        self.get_report_history(state, parts[4:])
                    elif len(parts) == 4 and parts[3] == "compare-previous":
                        self.compare_previous(state)
                    elif len(parts) == 4 and parts[3] == "review-import":
                        self.respond(200, review_import_preview(state))
                    elif len(parts) == 4 and parts[3] in REPORT_EXPORTS:
                        if not state["report"] or state["busy"]:
                            raise AppError("请等待文档生成完成后再导出。", 409)
                        self.export_report(state, parts[3])
                    else:
                        raise AppError("接口不存在。", 404)
                elif path in ("/", "/index.html", "/app.js", "/style.css", "/favicon.svg", "/tokens.css", "/font.woff2"):
                    file = static / ("index.html" if path == "/" else path[1:])
                    if not file.is_file():
                        raise AppError("文件不存在。", 404)
                    kind = mimetypes.guess_type(str(file))[0] or "application/octet-stream"
                    self.respond(200, file.read_bytes(), kind + ("; charset=utf-8" if kind.startswith("text/") else ""))
                else:
                    raise AppError("页面不存在。", 404)
            except AppError as exc:
                self.respond(exc.status, {"error": str(exc)})
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self):
            try:
                path = urlparse(self.path).path
                origin = self.headers.get("Origin")
                if origin and urlparse(origin).netloc != self.headers.get("Host"):
                    raise AppError("不接受来自其他网站的操作请求。", 403)
                if self.headers.get("X-Requested-With") != "AIProductManager":
                    raise AppError("缺少请求标记。", 403)
                if self.headers.get_content_type() != "application/json":
                    raise AppError("请求格式应为 JSON。", 415)
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError:
                    raise AppError("请求长度无效。") from None
                # A full brief plus its pending questions can exceed the regular request limit.
                edits_project = path.startswith("/api/projects/") and path.rsplit("/", 1)[-1] in ("draft", "answer", "confirm")
                limit = 1_600_000 if edits_project else 100_000
                if not 0 < length <= limit:
                    raise AppError("请求内容过大或为空。", 413)
                try:
                    body = json.loads(self.rfile.read(length))
                except (ValueError, UnicodeError):
                    raise AppError("请求不是有效的 JSON。") from None
                if not isinstance(body, dict):
                    raise AppError("请求内容应为对象。")
                result = app.dispatch(path, body)
                self.respond(200, result if path == "/api/settings" else project_response(result))
            except AppError as exc:
                self.respond(exc.status, {"error": str(exc)})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception:
                self.respond(500, {"error": "服务处理失败，请稍后重试。"})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
