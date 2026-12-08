"""LAN and online multiplayer for Pong.

How it works
- The host runs the whole game (ball, paddles, score) and sends the state to
  the other player every frame.
- The client only sends "up / down / still" and draws what the host sends.
- Messages are one JSON object per line over TCP.

Two ways to connect
- Direct: the host listens on port 5555, the client types the host's IP.
  Works on the same network, and over Tailscale / ZeroTier / port forwarding.
- Relay: both players connect out to relay.py running on a server with a
  public address, and meet with a 4-letter room code. No port forwarding.
"""
import json
import os
import random
import socket
import string
import threading
import time

import pygame as pg

from game import PongGame
from gui_blueprint import (BLACK, GREY, HEIGHT, WHITE, WIDTH, draw_button, draw_footer,
                           draw_text, draw_title, handle_global_event, message_screen,
                           surface, text_prompt, present)
from render import draw_court

PORT = 5555
RELAY_PORT = 5556
DEFAULT_RELAY = ""          # put your own relay here, e.g. "relay.example.com"
HELLO = {"t": "hello", "game": "pong", "v": 1}
PEER_TIMEOUT = 5.0          # seconds of silence before we give up on the other player
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")


# ---------------- small helpers ----------------

def load_settings():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_setting(key, value):
    settings = load_settings()
    settings[key] = value
    try:
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
    except OSError:
        pass


def local_ips():
    """IP addresses of this PC, best guess first. gethostbyname(gethostname())
    often returns 127.0.1.1 or a virtual adapter, so ask the OS which address
    it would use to reach the network (nothing is actually sent)."""
    ips = []
    for target in ("8.8.8.8", "10.255.255.255", "192.168.255.255"):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((target, 9))
            ip = s.getsockname()[0]
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
        except OSError:
            pass
        finally:
            s.close()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips or ["127.0.0.1"]


def parse_addr(text, default_port):
    """"host" or "host:port" -> (host, port)"""
    text = text.strip()
    if ":" in text:
        host, _, port = text.rpartition(":")
        try:
            return host, int(port)
        except ValueError:
            pass
    return text, default_port


class NetError(Exception):
    """A problem worth showing to the player. The message says what to do."""


# ---------------- connection ----------------

class Connection:
    """Non-blocking TCP socket that sends and receives JSON lines.
    Call poll() once per frame. No threads needed."""

    def __init__(self, sock):
        sock.setblocking(False)
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass
        self.sock = sock
        self.rbuf = b""
        self.wbuf = b""
        self.closed = False

    def send(self, obj, droppable=False):
        """droppable=True: skip this message if the line is backed up
        (fine for state snapshots, the next one replaces it)."""
        if self.closed or (droppable and len(self.wbuf) > 4096):
            return
        self.wbuf += json.dumps(obj, separators=(",", ":")).encode() + b"\n"
        self._flush()

    def _flush(self):
        if not self.wbuf:
            return
        try:
            sent = self.sock.send(self.wbuf)
            self.wbuf = self.wbuf[sent:]
        except (BlockingIOError, InterruptedError):
            pass
        except OSError:
            self.closed = True

    def poll(self):
        """Returns a list of the messages that arrived since last time."""
        self._flush()
        try:
            while True:
                data = self.sock.recv(4096)
                if not data:
                    self.closed = True
                    break
                self.rbuf += data
        except (BlockingIOError, InterruptedError):
            pass
        except OSError:
            self.closed = True

        messages = []
        while b"\n" in self.rbuf:
            line, self.rbuf = self.rbuf.split(b"\n", 1)
            if line.strip():
                try:
                    messages.append(json.loads(line))
                except ValueError:
                    pass
        if len(self.rbuf) > 65536:      # no newline for a long time: not our protocol
            self.closed = True
        return messages

    def close(self):
        self.closed = True
        try:
            self.sock.close()
        except OSError:
            pass


class _Dial(threading.Thread):
    """Connects in the background so the window never freezes."""

    def __init__(self, host, port):
        super().__init__(daemon=True)
        self.host, self.port = host, port
        self.sock = None
        self.error = None
        self.cancelled = False
        self.start()

    def run(self):
        try:
            sock = socket.create_connection((self.host, self.port), timeout=5)
        except OSError as e:
            self.error = e
            return
        if self.cancelled:
            sock.close()
        else:
            self.sock = sock

    def cancel(self):
        self.cancelled = True
        if self.sock:
            self.sock.close()


def _why(e):
    return getattr(e, "strerror", None) or str(e)


# ---------------- ways to find an opponent ----------------
# Each "waiter" has: title, big (main text), lines (small help text),
# status, poll() -> Connection | None (raises NetError), close().

class DirectHost:
    """Listens on a port and waits for a player who says hello."""

    title = "Host LAN game"

    def __init__(self, port=PORT):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if os.name != "nt":   # on Windows this option would let two programs share the port
            self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.server.bind(("0.0.0.0", port))   # all adapters, not just one
            self.server.listen(2)
        except OSError as e:
            self.server.close()
            raise NetError(f"Port {port} is not available ({_why(e)}). "
                           "Close any other Pong that is hosting and try again.")
        self.server.setblocking(False)
        self.pending = []
        ips = local_ips()
        self.big = ips[0] if port == PORT else f"{ips[0]}:{port}"
        self.lines = ["The other player chooses Join game and types this address.",
                      "Other addresses of this PC: " + ", ".join(ips[1:3]) if len(ips) > 1 else "",
                      "Windows: allow Python through the firewall on private networks."]
        self.status = "Waiting for the other player"

    def poll(self):
        try:
            sock, _ = self.server.accept()
            self.pending.append([Connection(sock), time.time()])
        except (BlockingIOError, InterruptedError, OSError):
            pass
        for entry in list(self.pending):
            conn, started = entry
            for msg in conn.poll():
                if msg.get("t") == "hello" and msg.get("game") == "pong":
                    conn.send({"t": "welcome"})
                    self.pending.remove(entry)
                    return conn
            if conn.closed or time.time() - started > 3:   # strangers and port scanners
                conn.close()
                self.pending.remove(entry)
        return None

    def close(self):
        self.server.close()
        for conn, _ in self.pending:
            conn.close()


class RelayHost:
    """Registers a room on the relay and waits for someone to join it."""

    title = "Host online game"

    def __init__(self, relay_host, relay_port):
        self.code = "".join(random.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(4))
        self.big = self.code
        self.lines = ["The other player chooses Join online and types this room code.",
                      f"Relay: {relay_host}:{relay_port}"]
        self.relay = f"{relay_host}:{relay_port}"
        self.dial = _Dial(relay_host, relay_port)
        self.conn = None
        self.stage = "connect"
        self.started = time.time()
        self.status = "Connecting to the relay"

    def poll(self):
        if self.stage == "connect":
            if self.dial.is_alive():
                return None
            if self.dial.error:
                raise NetError(f"Could not reach the relay at {self.relay} ({_why(self.dial.error)}). "
                               "Check the address and that relay.py is running.")
            self.conn = Connection(self.dial.sock)
            self.conn.send({"t": "host", "code": self.code})
            self.stage = "register"
            self.started = time.time()
            return None

        for msg in self.conn.poll():
            kind = msg.get("t")
            if kind == "err":
                raise NetError(msg.get("m", "The relay refused the room."))
            if self.stage == "register" and kind == "ok":
                self.stage = "wait"
                self.status = "Waiting for the other player"
            elif self.stage in ("register", "wait") and kind == "peer":
                self.stage = "hello"
                self.started = time.time()
            elif self.stage == "hello" and kind == "hello":
                self.conn.send({"t": "welcome"})
                conn, self.conn = self.conn, None
                return conn
        if self.conn and self.conn.closed:
            raise NetError("The relay closed the connection. Try again.")
        if self.stage in ("register", "hello") and time.time() - self.started > 6:
            raise NetError("The relay did not answer. Check that relay.py is running.")
        return None

    def close(self):
        self.dial.cancel()
        if self.conn:
            self.conn.close()


class Joiner:
    """Connects to a host (direct) or to a room on the relay (code given)."""

    def __init__(self, host, port, code=None):
        self.code = code
        self.title = "Join online game" if code else "Join LAN game"
        self.big = code or host
        self.target = f"{host}:{port}"
        self.lines = [f"Connecting to {self.target}"]
        self.dial = _Dial(host, port)
        self.conn = None
        self.stage = "connect"
        self.started = time.time()
        self.status = "Connecting"

    def poll(self):
        if self.stage == "connect":
            if self.dial.is_alive():
                return None
            if self.dial.error:
                where = "the relay" if self.code else "the host"
                raise NetError(f"Could not reach {where} at {self.target} ({_why(self.dial.error)}). "
                               "Check the address and that the host has started.")
            self.conn = Connection(self.dial.sock)
            if self.code:
                self.conn.send({"t": "join", "code": self.code})
                self.stage = "relay"
            else:
                self.conn.send(HELLO)
                self.stage = "welcome"
            self.started = time.time()
            self.status = "Waiting for the host"
            return None

        for msg in self.conn.poll():
            kind = msg.get("t")
            if kind == "err":
                raise NetError(msg.get("m", "The relay refused the room."))
            if self.stage == "relay" and kind == "ok":
                self.conn.send(HELLO)
                self.stage = "welcome"
                self.started = time.time()
            elif self.stage == "welcome" and kind == "welcome":
                conn, self.conn = self.conn, None
                return conn
        if self.conn and self.conn.closed:
            raise NetError("The connection was closed. Check the address and try again.")
        if time.time() - self.started > 8:
            raise NetError("No answer from the host. Check that it is running Pong and waiting for a player.")
        return None

    def close(self):
        self.dial.cancel()
        if self.conn:
            self.conn.close()


# ---------------- waiting screen ----------------

def lobby(waiter):
    """Shows the waiting screen. Returns a Connection, or None if the player
    pressed Back (or something went wrong)."""
    clock = pg.time.Clock()
    back = pg.Rect(WIDTH // 2 - 110, 470, 220, 56)
    while True:
        for event in pg.event.get():
            if handle_global_event(event):
                continue
            leave = (event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE) or (
                event.type == pg.MOUSEBUTTONDOWN and event.button == 1 and back.collidepoint(event.pos))
            if leave:
                waiter.close()
                return None
        try:
            conn = waiter.poll()
        except NetError as e:
            waiter.close()
            message_screen("Can't connect", wrap(str(e)))
            return None
        if conn:
            return conn

        screen = surface()
        screen.fill(BLACK)
        draw_title(screen, waiter.title)
        draw_text(screen, waiter.big, 64, center=(WIDTH // 2, 240))
        dots = "." * (int(time.time() * 2) % 4)
        draw_text(screen, waiter.status + dots, 24, center=(WIDTH // 2, 320), color=GREY)
        for i, line in enumerate(l for l in waiter.lines if l):
            draw_text(screen, line, 18, center=(WIDTH // 2, 372 + i * 28), color=GREY)
        draw_button(screen, back, "Back", back.collidepoint(pg.mouse.get_pos()))
        draw_footer(screen, "Escape also goes back.")
        present()
        clock.tick(60)


def wrap(text, width=54):
    words, lines, line = text.split(), [], ""
    for word in words:
        if len(line) + len(word) + 1 > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + [line]


# ---------------- the actual game over the network ----------------

def _direction(keys, up_keys, down_keys):
    up = any(keys[k] for k in up_keys)
    down = any(keys[k] for k in down_keys)
    return int(down) - int(up)


def run_host_game(conn):
    """Host plays the left paddle (W/S or arrows). The client's input drives the right one."""
    game = PongGame()
    game.reset_game(serve_delay=1.5)
    right_dir = 0
    last_rx = time.time()
    clock = pg.time.Clock()
    while True:
        dt = min(clock.tick(60) / 1000, 0.05)
        for event in pg.event.get():
            if handle_global_event(event):
                continue
            if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                conn.send({"t": "bye"})
                conn.close()
                return
        for msg in conn.poll():
            last_rx = time.time()
            if msg.get("t") == "in":
                try:
                    right_dir = max(-1, min(1, int(msg.get("d", 0))))
                except (TypeError, ValueError):
                    right_dir = 0
            elif msg.get("t") == "bye":
                conn.closed = True
        if conn.closed or time.time() - last_rx > PEER_TIMEOUT:
            conn.close()
            message_screen("Player left", ["The other player disconnected."])
            return

        keys = pg.key.get_pressed()
        left_dir = _direction(keys, (pg.K_w, pg.K_UP), (pg.K_s, pg.K_DOWN))
        game.step(dt, left_dir, right_dir)
        conn.send(game.snapshot(), droppable=True)

        draw_court(surface(), game, you="left")
        present()


def run_client_game(conn):
    """Client plays the right paddle (UP/DOWN or W/S) and draws what the host sends."""
    game = PongGame()
    last_rx = time.time()
    last_dir, last_sent = None, 0.0
    clock = pg.time.Clock()
    while True:
        dt = min(clock.tick(60) / 1000, 0.05)
        for event in pg.event.get():
            if handle_global_event(event):
                continue
            if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                conn.send({"t": "bye"})
                conn.close()
                return
        got_state = False
        for msg in conn.poll():
            last_rx = time.time()
            if msg.get("t") == "s":
                try:
                    game.load_snapshot(msg)
                    got_state = True
                except (KeyError, TypeError, ValueError, IndexError):
                    pass
            elif msg.get("t") == "bye":
                conn.closed = True
        if conn.closed or time.time() - last_rx > PEER_TIMEOUT:
            conn.close()
            message_screen("Host left", ["The connection to the host was lost."])
            return
        if not got_state:
            game.advance_ball(dt)

        keys = pg.key.get_pressed()
        direction = _direction(keys, (pg.K_UP, pg.K_w), (pg.K_DOWN, pg.K_s))
        now = time.time()
        if direction != last_dir or now - last_sent > 0.25:
            conn.send({"t": "in", "d": direction})
            last_dir, last_sent = direction, now

        draw_court(surface(), game, you="right")
        present()


# ---------------- entry points used by the menus ----------------

_ADDRESS_CHARS = set(string.ascii_letters + string.digits + ".:-_")


def host_lan_game():
    try:
        waiter = DirectHost()
    except NetError as e:
        message_screen("Can't host", wrap(str(e)))
        return
    conn = lobby(waiter)
    if conn:
        run_host_game(conn)


def join_lan_game():
    address = text_prompt("Join LAN game", "Address of the host",
                          default=load_settings().get("join_addr", ""),
                          hint="The IP shown on the host's screen, for example 192.168.1.23",
                          allowed=_ADDRESS_CHARS)
    if not address:
        return
    save_setting("join_addr", address)
    host, port = parse_addr(address, PORT)
    conn = lobby(Joiner(host, port))
    if conn:
        run_client_game(conn)


def _ask_relay():
    default = load_settings().get("relay_addr") or DEFAULT_RELAY
    address = text_prompt("Online game", "Address of the host", default=default,
                          hint="The host's public IP (or the server running relay.py)",
                          allowed=_ADDRESS_CHARS)
    if not address:
        return None
    save_setting("relay_addr", address)
    return parse_addr(address, RELAY_PORT)


def host_online_game():
    import relay
    relay.start_bg(RELAY_PORT)      # the relay now runs inside this program
    waiter = RelayHost("127.0.0.1", RELAY_PORT)
    waiter.lines = ["The other player chooses Join online, then types your public IP and this code.",
                    f"Port {RELAY_PORT} (TCP) must be open on your router."]
    conn = lobby(waiter)
    if conn:
        run_host_game(conn)


def join_online_game():
    relay = _ask_relay()
    if not relay:
        return
    code = text_prompt("Join online game", "Room code", hint="The 4 letters shown on the host's screen",
                       allowed=set(string.ascii_uppercase + string.digits), max_len=8, upper=True)
    if not code:
        return
    conn = lobby(Joiner(relay[0], relay[1], code=code))
    if conn:
        run_client_game(conn)