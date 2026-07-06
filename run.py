import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).parent
PORT = 8000


def start_cloudflared():
    exe = ROOT / "cloudflared.exe"
    proc = subprocess.Popen(
        [str(exe), "tunnel", "--url", f"http://localhost:{PORT}", "--no-autoupdate"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    url_pattern = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
    url = None
    lines = []
    start = time.time()
    for line in proc.stdout:
        lines.append(line)
        print("[cloudflared]", line, end="", flush=True)
        m = url_pattern.search(line)
        if m:
            url = m.group(0)
            break
        if time.time() - start > 30:
            break

    if not url:
        raise RuntimeError("Could not obtain cloudflared URL:\n" + "".join(lines))

    def pump():
        for line in proc.stdout:
            print("[cloudflared]", line, end="", flush=True)

    threading.Thread(target=pump, daemon=True).start()
    return proc, url


def main():
    cf_proc, url = start_cloudflared()
    print(f"Public URL: {url}", flush=True)
    os.environ["PUBLIC_URL"] = url

    sys.path.insert(0, str(ROOT / "backend"))
    import uvicorn

    try:
        uvicorn.run("app:app", host="0.0.0.0", port=PORT)
    finally:
        cf_proc.terminate()


if __name__ == "__main__":
    main()
