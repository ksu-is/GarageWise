"""GarageWise"""

from flask import Flask, jsonify, render_template

app = Flask(__name__)


@app.get("/")
def dashboard():
    """starter dashboard"""
    return render_template("index.html")


@app.get("/about")
def about():
    return render_template("about.html")


@app.get("/health")
def health():
    """status check"""
    return jsonify(status="ok", application="GarageWise")


if __name__ == "__main__":
    app.run(debug=True)
