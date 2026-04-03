from __future__ import annotations

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from assistant.qa_engine import SmartCourseAssistant
from assistant.grammar_visualizer import (
    CLASSIC_AMBIGUOUS_GRAMMAR_QUADRUPLE,
    CLASSIC_AMBIGUOUS_SENTENCE,
    build_visualization_result,
)


HOST = "127.0.0.1"
PORT = 8000
WEB_ROOT = Path(__file__).resolve().parent / "web"


ASSISTANT = SmartCourseAssistant()


class AssistantWebHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        route = parsed.path

        if route == "/api/quick":
            self._handle_quick_reference(parsed.query)
            return
        if route == "/api/grammar/demo":
            self._handle_grammar_demo()
            return
        if route == "/":
            self._serve_file(WEB_ROOT / "index.html", "text/html; charset=utf-8")
            return
        if route == "/grammar.html":
            self._serve_file(WEB_ROOT / "grammar.html", "text/html; charset=utf-8")
            return
        if route == "/styles.css":
            self._serve_file(WEB_ROOT / "styles.css", "text/css; charset=utf-8")
            return
        if route == "/app.js":
            self._serve_file(WEB_ROOT / "app.js", "application/javascript; charset=utf-8")
            return
        if route == "/grammar.js":
            self._serve_file(WEB_ROOT / "grammar.js", "application/javascript; charset=utf-8")
            return

        self._send_json({"error": "Not Found"}, status=HTTPStatus.NOT_FOUND)

    def _handle_quick_reference(self, query: str) -> None:
        query_map = parse_qs(query)
        max_per_subject = 8
        if "max" in query_map:
            try:
                max_per_subject = max(1, min(int(query_map["max"][0]), 20))
            except (ValueError, TypeError):
                max_per_subject = 8

        quick_data = ASSISTANT.kb.quick_reference(max_per_subject=max_per_subject)
        self._send_json(
            {
                "subjects": list(quick_data.keys()),
                "items": quick_data,
            },
            status=HTTPStatus.OK,
        )

    def _handle_grammar_demo(self) -> None:
        result = build_visualization_result(
            CLASSIC_AMBIGUOUS_GRAMMAR_QUADRUPLE,
            CLASSIC_AMBIGUOUS_SENTENCE,
            max_trees=6,
        )
        self._send_json(result, status=HTTPStatus.OK)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/grammar/analyze":
            self._handle_grammar_analyze()
            return
        if parsed.path != "/api/ask":
            self._send_json({"error": "Not Found"}, status=HTTPStatus.NOT_FOUND)
            return

        length_header = self.headers.get("Content-Length", "0")
        try:
            content_length = int(length_header)
        except ValueError:
            self._send_json({"error": "Invalid Content-Length"}, status=HTTPStatus.BAD_REQUEST)
            return

        raw = self.rfile.read(content_length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"error": "Invalid JSON"}, status=HTTPStatus.BAD_REQUEST)
            return

        question = str(payload.get("question", ""))
        result = ASSISTANT.answer(question)

        self._send_json(
            {
                "answer": result.answer,
                "matched_by_grammar": result.matched_by_grammar,
                "question_type": result.question_type,
                "term": result.term,
                "supported_patterns": SmartCourseAssistant.SUPPORTED_PATTERNS,
            },
            status=HTTPStatus.OK,
        )

    def _handle_grammar_analyze(self) -> None:
        length_header = self.headers.get("Content-Length", "0")
        try:
            content_length = int(length_header)
        except ValueError:
            self._send_json({"error": "Invalid Content-Length"}, status=HTTPStatus.BAD_REQUEST)
            return

        raw = self.rfile.read(content_length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json({"error": "Invalid JSON"}, status=HTTPStatus.BAD_REQUEST)
            return

        grammar_quadruple = str(payload.get("grammar", "")).strip()
        sentence = str(payload.get("sentence", "")).strip()
        max_trees = payload.get("max_trees", 6)

        if not grammar_quadruple or not sentence:
            self._send_json(
                {"error": "grammar and sentence are required"},
                status=HTTPStatus.BAD_REQUEST,
            )
            return

        try:
            max_trees_value = max(1, min(int(max_trees), 20))
        except (ValueError, TypeError):
            max_trees_value = 6

        try:
            result = build_visualization_result(grammar_quadruple, sentence, max_trees=max_trees_value)
        except Exception as exc:
            self._send_json({"error": f"grammar analyze failed: {exc}"}, status=HTTPStatus.BAD_REQUEST)
            return

        self._send_json(result, status=HTTPStatus.OK)

    def _serve_file(self, path: Path, content_type: str) -> None:
        if not path.exists() or not path.is_file():
            self._send_json({"error": "Not Found"}, status=HTTPStatus.NOT_FOUND)
            return

        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, payload: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A003
        if os.environ.get("ASSISTANT_WEB_QUIET", "0") == "1":
            return
        super().log_message(format, *args)


def run_server(host: str = HOST, port: int = PORT) -> None:
    server = ThreadingHTTPServer((host, port), AssistantWebHandler)
    print(f"Web UI running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down web server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
