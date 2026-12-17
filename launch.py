"""Local browser launcher for Windows, macOS and Linux."""
import threading
import webbrowser
from studio import app

if __name__ == '__main__':
    threading.Timer(1.5, webbrowser.open, args=['http://127.0.0.1:5050']).start()
    app.run(host='127.0.0.1',port=5050)
