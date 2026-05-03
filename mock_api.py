from flask import Flask, request, jsonify
from datetime import datetime
import json
import os

app = Flask(__name__)

REPORT_DIR = "reports"
os.makedirs(REPORT_DIR, exist_ok=True)


@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "ok", "timestamp": datetime.now().isoformat()})


@app.route("/api/report", methods=["POST"])
def receive_report():
    try:
        report_data = request.get_json()
        if not report_data:
            return jsonify({"error": "No data provided"}), 400

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        server_host = report_data.get("server_host", "unknown")
        filename = f"report_{server_host}_{timestamp}.json"
        filepath = os.path.join(REPORT_DIR, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(report_data, f, indent=2, ensure_ascii=False)

        md_filename = f"report_{server_host}_{timestamp}.md"
        md_filepath = os.path.join(REPORT_DIR, md_filename)
        if "markdown_report" in report_data:
            with open(md_filepath, "w", encoding="utf-8") as f:
                f.write(report_data["markdown_report"])

        return jsonify(
            {
                "status": "success",
                "message": "Report received successfully",
                "report_id": filename,
                "server_host": server_host,
                "received_at": datetime.now().isoformat(),
            }
        )

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/reports", methods=["GET"])
def list_reports():
    reports = []
    for filename in os.listdir(REPORT_DIR):
        if filename.endswith(".json"):
            filepath = os.path.join(REPORT_DIR, filename)
            stat = os.stat(filepath)
            reports.append(
                {
                    "filename": filename,
                    "size": stat.st_size,
                    "created_at": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                }
            )
    return jsonify({"reports": sorted(reports, key=lambda x: x["created_at"], reverse=True)})


if __name__ == "__main__":
    print("=" * 50)
    print("Mock Report API Server")
    print("=" * 50)
    print(f"Reports will be saved to: {os.path.abspath(REPORT_DIR)}")
    print()
    print("Endpoints:")
    print("  GET  /health           - Health check")
    print("  POST /api/report       - Submit a report")
    print("  GET  /api/reports      - List all reports")
    print("=" * 50)
    app.run(host="127.0.0.1", port=5000, debug=True)
