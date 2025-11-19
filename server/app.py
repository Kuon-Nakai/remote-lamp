from flask import Flask, render_template, jsonify

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/ping')
def ping():
    return jsonify({'status': 'ok', 'message': 'pong'})

def run(host:str = '0.0.0.0', port:int = 5000):
    app.run(host, port, debug=False, use_reloader=False)

if __name__ == '__main__':
    run()
