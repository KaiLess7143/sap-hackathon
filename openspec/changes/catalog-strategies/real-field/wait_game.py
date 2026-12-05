"""Sit in the lobby until the server has a game that is not over.

Holds the event stream open while waiting: that is what makes the team show as connected on the
server's page. The key comes from SPICERUSH_API_KEY and is never printed."""
import os
import queue
import sys
import threading
import time

from bot.training.live import Client

server = sys.argv[1]
client = Client(server, api_key=os.environ["SPICERUSH_API_KEY"])
events, stop = queue.Queue(maxsize=0), threading.Event()
reader, shown, connected = None, None, False
try:  # say which team this key is, so two terminals cannot silently use the same one
    status, me = client.request("GET", "/teams/me")
    if status == 200:
        print(f"this key is team: {me.get('teamName') or me.get('displayName')}", flush=True)
except OSError:
    pass
while True:
    try:
        status, body = client.request("GET", "/game/state")
    except OSError as err:  # network hiccup: try again
        status, body = 0, str(err)
    if status == 401:
        sys.exit(f"the server refused the key ({status}); run the command again and retype it")
    phase = body.get("phase") if status == 200 else f"no game state ({status})"
    if status == 200 and phase not in ("FINISHED", "CANCELLED"):
        print(f"{time.strftime('%H:%M:%S')} game is in {phase}: joining", flush=True)
        break
    if reader is None:
        reader = threading.Thread(target=client.stream, args=(events, stop), daemon=True)
        reader.start()
    while not events.empty():
        name, _ = events.get()
        if name == "_connected" and not connected:
            connected = True
            print(f"{time.strftime('%H:%M:%S')} connected to the lobby stream", flush=True)
        elif name == "_disconnected":
            connected = False
    if phase != shown:
        print(f"{time.strftime('%H:%M:%S')} {phase}: waiting for the next game (Ctrl-C to stop)", flush=True)
        shown = phase
    time.sleep(2)
stop.set()
