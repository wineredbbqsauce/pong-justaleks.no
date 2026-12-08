"""Relay for online Pong. Run it on a machine that others can reach:

    python relay.py [port]          (default port 5556, open it for TCP)

The host sends {"t":"host","code":"ABCD"} and the other player sends
{"t":"join","code":"ABCD"}. Once both are there, the relay just passes bytes
between them. It never reads or changes the game messages.
"""
import json
import socket
import sys
import threading
import time

PORT = 5556
MAX_ROOMS = 100
ROOM_TTL = 600          # seconds a room waits for a second player
FIRST_LINE_TIMEOUT = 10

rooms = {}              # code -> (host socket, bytes already read from it, created time)
lock = threading.Lock()


def log(text):
    print(time.strftime("%H:%M:%S"), text, flush=True)


def send(sock, obj):
    try:
        sock.sendall(json.dumps(obj, separators=(",", ":")).encode() + b"\n")
        return True
    except OSError:
        return False


def read_line(sock, buf, limit=512):
    sock.settimeout(FIRST_LINE_TIMEOUT)
    while b"\n" not in buf:
        data = sock.recv(512)
        if not data:
            raise ConnectionError("closed")
        buf += data
        if b"\n" not in buf and len(buf) > limit:
            raise ValueError("line too long")
    line, rest = buf.split(b"\n", 1)
    return line, rest


def alive(sock):
    try:
        sock.setblocking(False)
        return sock.recv(1, socket.MSG_PEEK) != b""
    except BlockingIOError:
        return True
    except OSError:
        return False
    finally:
        try:
            sock.setblocking(True)
        except OSError:
            pass


def purge():
    """Drop rooms that are too old or whose host has gone. Call with the lock held."""
    now = time.time()
    for code in list(rooms):
        sock, _, created = rooms[code]
        if now - created > ROOM_TTL or not alive(sock):
            rooms.pop(code)
            sock.close()


def pipe(src, dst):
    try:
        while True:
            data = src.recv(4096)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        for s in (src, dst):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def handle(conn, addr):
    keep_open = False
    try:
        line, rest = read_line(conn, b"")
        msg = json.loads(line)
        role = msg.get("t")
        code = str(msg.get("code", "")).upper()
        if role not in ("host", "join") or not code.isalnum() or len(code) > 16:
            send(conn, {"t": "err", "m": "That is not a valid room code."})
            return

        if role == "host":
            with lock:
                purge()
                if code in rooms or len(rooms) >= MAX_ROOMS:
                    send(conn, {"t": "err", "m": "That room code is already in use. Try again."})
                    return
                rooms[code] = (conn, rest, time.time())
            send(conn, {"t": "ok"})
            log(f"room {code} opened by {addr[0]}")
            keep_open = True            # the joining player's thread takes over this socket
            return

        with lock:
            purge()
            entry = rooms.pop(code, None)
        if entry is None:
            send(conn, {"t": "err", "m": f"There is no room {code}. Check the code and that the host is waiting."})
            return
        host, host_rest, _ = entry
        send(conn, {"t": "ok"})
        if not send(host, {"t": "peer"}):
            send(conn, {"t": "err", "m": "The host left. Ask them to host again."})
            host.close()
            return
        log(f"room {code}: {addr[0]} joined, game started")
        try:
            if rest:
                host.sendall(rest)
            if host_rest:
                conn.sendall(host_rest)
            conn.settimeout(None)
            host.settimeout(None)
            other = threading.Thread(target=pipe, args=(host, conn), daemon=True)
            other.start()
            pipe(conn, host)
            other.join()
        finally:
            host.close()
        log(f"room {code} closed")
    except (OSError, ValueError, ConnectionError, AttributeError):
        pass
    finally:
        if not keep_open:
            conn.close()

def _listen(port):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if sys.platform != "win32":
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", port))
    server.listen(50)
    return server

def _accept_loop(server):
    while True:
        try:
            conn, addr = server.accept()
        except OSError:
            return
        threading.Thread(target=handle, args=(conn, addr), daemon=True).start()

def serve(port=PORT):
    """Run the relay on its own (python repla.py)"""
    server = _listen(port)
    log(f"relay listening on port {port}")
    _accept_loop(server)

def start_bg(port=PORT):
    """Run the relay inside the game. Returns False if the port is already in use"""
    try:
        server = _listen(port)
    except OSError:
        return False
    threading.Thread(target=_accept_loop, args=(server,), daemon=True).start()
    return True


def main():
    serve(int(sys.argv[1]) if len(sys.argv) > 1 else PORT)


if __name__ == "__main__":
    main()