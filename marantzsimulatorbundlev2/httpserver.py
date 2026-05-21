from flask import Flask, send_file

app = Flask(__name__)

@app.route("/")
def home():
    return send_file("index.html")

if __name__ == "__main__":
    app.run(host="10.81.0.165", port=7000)
