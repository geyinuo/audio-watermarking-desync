"""Local single-process API and optional static course frontend."""
import argparse
import io
import json
from pathlib import Path
import secrets
from threading import Lock, Timer
from urllib.parse import urlsplit

from flask import Flask, jsonify, request, send_file
from werkzeug.exceptions import HTTPException
from waitress import serve

from .processing import METHOD, process


class Results:
    """Bounded memory store. Delete a whole job together, including its JSON."""
    def __init__(self, ttl=900, limit=128*1024**2):
        self.ttl, self.limit = ttl, limit
        self.jobs = {}
        self.lock = Lock()

    def remove(self, token):
        with self.lock:
            self.jobs.pop(token, None)

    def put(self, files):
        token = secrets.token_urlsafe(24)
        size = sum(len(data) for _, _, data in files.values())
        timer = Timer(self.ttl, self.remove, args=(token,))
        timer.daemon = True
        with self.lock:
            while self.jobs and (len(self.jobs) >= 64 or
                                 sum(job[0] for job in self.jobs.values()) + size > self.limit):
                self.jobs.pop(next(iter(self.jobs)))[2].cancel()
            self.jobs[token] = (size, files, timer)
            timer.start()
        return token

    def get(self, token, filename):
        with self.lock:
            job = self.jobs.get(token)
            return job[1].get(filename) if job else None


def create_app(frontend=None, origin="http://127.0.0.1:8765"):
    app = Flask(__name__, static_folder=str(Path(frontend).resolve()) if frontend else None,
                static_url_path="")
    app.config.update(MAX_CONTENT_LENGTH=26*1024**2, MAX_FORM_PARTS=4)
    store = Results()
    permitted = {origin, "http://127.0.0.1:5173", "http://localhost:5173",
                 "http://127.0.0.1:4173", "http://localhost:4173"}

    @app.before_request
    def check_origin():
        if request.method == "POST" and request.origin and request.origin not in permitted:
            return jsonify(error="请从已配置的课程前端提交。"), 403

    @app.after_request
    def cors(response):
        if request.origin in permitted:
            response.headers["Access-Control-Allow-Origin"] = request.origin
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Range"
            response.vary.add("Origin")
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.path.startswith(("/files/", "/process")):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(HTTPException)
    def http_error(exc):
        messages = {413: "上传超过 25 MB。", 404: "文件不存在或已过期。"}
        return jsonify(error=messages.get(exc.code, "请求失败，请检查接口和参数。")), exc.code

    @app.get("/health")
    def health():
        return jsonify(method=METHOD, status="ok")

    @app.post("/process")
    def handle():
        if request.form.getlist("method_id") != [METHOD] or len(request.form.getlist("parameters")) != 1:
            return jsonify(error="需要正确的方法编号及参数。"), 400
        if list(request.files) != ["audio"] or len(request.files.getlist("audio")) != 1:
            return jsonify(error="请上传一个音频文件。"), 400
        stream = request.files["audio"].stream
        if stream.seek(0, 2) > 25*1024**2:
            return jsonify(error="音频超过 25 MB。"), 413
        stream.seek(0)
        try:
            options = json.loads(request.form["parameters"])
        except (ValueError, RecursionError):
            return jsonify(error="参数不是有效的 JSON。"), 400
        try:
            message, files = process(stream, options)
        except ValueError as exc:
            details = str(exc)
            return jsonify(error=details if not details.isascii() else "无法处理音频，请检查信号能量和水印位数。"), 422
        token = store.put(files)
        return jsonify(message=message, artifacts=[
            dict(kind=kind, label=label, filename=name, url=f"/files/{token}/{name}")
            for name, (kind, label, _) in files.items()])

    @app.get("/files/<token>/<name>")
    def download(token, name):
        item = store.get(token, name)
        if not item:
            return jsonify(error="结果不存在或已过期，请重新处理。"), 404
        mime = {"audio": "audio/wav", "image": "image/png", "json": "application/json"}
        return send_file(io.BytesIO(item[2]), mimetype=mime[item[0]], download_name=name,
                         conditional=True)

    if frontend:
        @app.get("/")
        def index():
            return app.send_static_file("index.html")

        @app.get(f"/methods/{METHOD}.json")
        def manifest():
            raw = (Path(app.static_folder) / "methods" / f"{METHOD}.json").read_text(encoding="utf-8-sig")
            config = json.loads(raw)
            config["adapter"]["endpoint"] = origin + "/process"
            return jsonify(config)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend", type=Path, help="built course frontend dist directory")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--public-url", help="external origin, for example https://example.org")
    args = parser.parse_args()
    origin = (args.public_url or f"http://127.0.0.1:{args.port}").rstrip("/")
    url = urlsplit(origin)
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.path or url.query or url.fragment:
        parser.error("expected an HTTP(S) origin")
    if args.frontend and not (args.frontend / "methods" / f"{METHOD}.json").is_file():
        parser.error("build the frontend with the QIM method first")
    print(f"{origin}/#/methods/{METHOD}" if args.frontend else f"{origin}/health", flush=True)
    serve(create_app(args.frontend, origin), host=args.host, port=args.port,
          threads=2, max_request_body_size=27*1024**2)


if __name__ == "__main__":
    main()
