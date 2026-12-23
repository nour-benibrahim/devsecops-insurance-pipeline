from flask import Flask, jsonify

app = Flask(__name__)


@app.get("/")
def home():
    return jsonify({
        "service": "Insurance Quote API",
        "version": "1.0.0",
        "message": "Welcome to the Insurance Quote Service"
    }), 200


@app.get("/health")
def health():
    return jsonify({
        "status": "healthy"
    }), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)