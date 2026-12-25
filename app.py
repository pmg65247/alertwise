"""Alertwise web app. Run with: python app.py"""

from __future__ import annotations

import os

from flask import Flask, jsonify, render_template, request

from alertwise.engine import AnalysisError, analyze, boot_payload, library_alerts

REPO_URL = "https://github.com/pmg65247/alertwise"

app = Flask(__name__)
app.json.sort_keys = False
BOOT = boot_payload()


@app.after_request
def add_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


@app.get("/")
def index():
    return render_template("index.html", boot=BOOT, repo_url=REPO_URL)


@app.post("/api/analyze")
def api_analyze():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or "input" not in payload:
        return jsonify({"error": "Send a JSON body with an input field, for example {\"input\": \"imatinib\"}."}), 400
    try:
        result = analyze(payload.get("input", ""))
    except AnalysisError as exc:
        return jsonify({"error": exc.message}), exc.status
    except Exception:
        app.logger.exception("Unexpected analysis failure")
        return jsonify({"error": "The scan failed inside the server. Try again, or pick a demo compound."}), 500
    return jsonify(result)


@app.get("/api/alerts")
def api_alerts():
    return jsonify({"alerts": library_alerts(), "meta": BOOT["meta"]})


@app.get("/api/health")
def api_health():
    return jsonify({"status": "ok", "alerts": BOOT["meta"]["alert_total"], "drugs": BOOT["meta"]["drug_total"]})


@app.errorhandler(404)
def not_found(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "That API path does not exist."}), 404
    return render_template("index.html", boot=BOOT, repo_url=REPO_URL), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "That method is not allowed on this API path."}), 405
    return jsonify({"error": "Method not allowed."}), 405


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "3000"))
    app.run(host="0.0.0.0", port=port, debug=False, threaded=True)
