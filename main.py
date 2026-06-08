from app import app, start_scheduler_once


if __name__ == "__main__":
    start_scheduler_once()
    app.run(debug=True, port=5000, threaded=True)
