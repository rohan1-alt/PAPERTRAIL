"""Launch the local browser after Uvicorn starts accepting requests."""
import threading
import time
import urllib.request
import webbrowser

import uvicorn


def open_browser():
    url = "http://127.0.0.1:8000"
    for _ in range(40):
        time.sleep(0.25)
        try:
            with urllib.request.urlopen(url + "/api/health", timeout=1) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            continue


if __name__ == "__main__":
    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run("app:app", host="127.0.0.1", port=8000)
