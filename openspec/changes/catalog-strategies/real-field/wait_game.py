"""Sit in the lobby until the auction starts (or a game is already being played).

The bot reads the map once, when it starts. Organisers can replace the map while the game is in LOBBY,
and a bot started there then ignores every new store and never bids. So the bot is started only once the
auction is open: the map is final, and the server resends the open round to every new connection.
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
    if phase in ("AUCTION", "PLAYING"):
        print(f"{time.strftime('%H:%M:%S')} game is in {phase}: joining", flush=True)
        break
    if reader is None:
        reader = threading.Thread(target=client.stream, args=(events, stop), daemon=True)
        reader.start()
    if phase != shown:
        print(f"{time.strftime('%H:%M:%S')} {phase}: waiting for the auction (Ctrl-C to stop)", flush=True)
        shown = phase
    next_check = time.time() + 2
    while time.time() < next_check:  # an opening auction round ends the wait at once
        try:
            name, data = events.get(timeout=max(0.05, next_check - time.time()))
        except queue.Empty:
            break
        if name == "_connected" and not connected:
            connected = True
            print(f"{time.strftime('%H:%M:%S')} connected to the lobby stream", flush=True)
        elif name == "_disconnected":
            connected = False
        elif name == "auction" and (data or {}).get("status") == "OPEN":
            break
stop.set()
