"""Pong game logic: no drawing, no keyboard, no network.

Everything is measured in pixels on a fixed 800x600 court and in seconds,
so the game behaves the same at any frame rate. The same PongGame is used by
single player, local two player and the LAN/online host. A LAN client only
loads snapshots of it.
"""
import math
import random

W, H = 800, 600

PADDLE_W, PADDLE_H = 10, 120
PADDLE_X_LEFT = 30
PADDLE_X_RIGHT = W - 30 - PADDLE_W
PADDLE_SPEED = 480.0    # px per speed

BALL_SIZE = 14
BALL_START_SPEED = 300.0    # px per second at the start of a rally
BALL_MAX_SPEED = 2000.0
BALL_ACCEL = 20.0   # extra px/s ganied every sec of a rally
BALL_HIT_BOOST = 1.05   # speed multiplier on every paddle hit
MAX_BOUNCE = math.radians(55)
SERVE_DELAY = 0.9   # seconds the ball waits in the middle

def _clamp(value, low, high):
    return max(low, min(high, value))

class PongGame:
    def __init__(self):
        self.reset_game()

    def reset_game(self, serve_delay=SERVE_DELAY):
        self.score = [0, 0]
        self.left_y = self.right_y = (H - PADDLE_H) / 2
        self.reset_ball(serve_delay)

    def reset_ball(self, serve_delay=SERVE_DELAY):
        """Put the ball in the middle. Every rally starts slow again."""
        self.bx, self.by = W / 2, H / 2
        self.speed = BALL_START_SPEED
        angle = math.radians(random.uniform(15, 40)) * random.choice((-1, 1))
        direction = random.choice((-1, 1))
        self.vx = direction * self.speed * math.cos(angle)
        self.vy = self.speed * math.sin(angle)
        self.serve_timer = serve_delay

    # ----- simulation -----

    def step(self, dt, left_dir, right_dir):
        """Advance the game dt seconds. left_dir/right_dir are -1, 0 or 1
        (or anything in between). Returns a list of events:
        "wall", "hit", "score_left", "score_right"."""
        events = []
        self.left_y = _clamp(self.left_y + left_dir * PADDLE_SPEED * dt, 0, H - PADDLE_H)
        self.right_y = _clamp(self.right_y + right_dir * PADDLE_SPEED * dt, 0, H - PADDLE_H)

        if self.serve_timer > 0:
            self.serve_timer -= dt
            return events

        # The ball gets faster and faster untill somebody scores
        self.speed = min(BALL_MAX_SPEED, self.speed + BALL_ACCEL * dt)
        self._set_speed(self.speed)

        # Move in smapp steps so a fast ball can never jump through a paddle
        steps = max(1, math.ceil(self.speed * dt / 4))
        h = dt / steps
        r = BALL_SIZE / 2
        for _ in range(steps):
            self.bx += self.vx * h
            self.by += self.vy * h

            if self.by < r:
                self.by = r
                self.vy = abs(self.vy)
                events.append("wall")
            elif self.by > H - r:
                self.by = H - r
                self.vy = -abs(self.vy)
                events.append("wall")

            if self.vx < 0 and self._touches(PADDLE_X_LEFT, self.left_y):
                self._bounce(1, self.left_y, PADDLE_X_LEFT + PADDLE_W + r)
                events.append("hit")
            elif self.vx > 0 and self._touches(PADDLE_X_RIGHT, self.right_y):
                self._bounce(-1, self.right_y, PADDLE_X_RIGHT - r)
                events.append("hit")

            if self.bx < -r:
                self.score[1] += 1
                events.append("score_right")
                self.reset_ball()
                break
            if self.bx > W + r:
                self.score[0] += 1
                events.append("score_left")
                self.reset_ball()
                break
        return events

    def _set_speed(self, speed):
        current = math.hypot(self.vx, self.vy)
        if current > 0:
            k = speed / current
            self.vx *= k
            self.vy *= k

    def _touches(self, paddle_x, paddle_y):
        r = BALL_SIZE / 2
        return (self.bx + r > paddle_x and self.bx - r < paddle_x + PADDLE_W
                and self.by + r > paddle_y and self.by - r < paddle_y + PADDLE_H)

    def _bounce(self, direction, paddle_y, new_x):
        """where the baøø hits the paddle decides the angle"""
        rel = (self.by - (paddle_y + PADDLE_H / 2)) / (PADDLE_H / 2)
        angle = _clamp(rel, -1, 1) * MAX_BOUNCE
        self.speed = min(BALL_MAX_SPEED, self.speed * BALL_HIT_BOOST)
        self.vx = direction * self.speed * math.cos(angle)
        self.vy = self.speed * math.sin(angle)
        self.bx = new_x

    # --- network helpers ---

    def snapshot(self):
        return {
            "t": "s",
            "l": round(self.left_y, 1),
            "r": round(self.right_y, 1),
            "b": [round(self.bx, 1), round(self.by, 1), round(self.vx, 1), round(self.vy, 1)],
            "sc": self.score,
            "sv": round(max(0, 0, self.serve_timer), 2)
        }

    def load_snapshot(self, snap):
        self.left_y = float(snap["l"])
        self.right_y = float(snap["r"])
        self.bx, self.by, self.vx, self.vy = (float(v) for v in snap["b"])
        self.score = [int(snap["sc"][0]), int(snap["sc"][1])]
        self.serve_timer = float(snap["sv"])

    def advance_ball(self, dt):
        """ CLIENT SDE: keep the ball mpving smoothly between two snapshots"""
        if self.serve_timer > 0:
            self.serve_timer -= dt
            return
        r = BALL_SIZE / 2
        self.bx += self.vx * dt
        self.by += self.vy * dt
        if self.by < r or self.by > H - r:
            self.by = _clamp(self.by, r, H - r)
            self.vy = -self.vy


    # --- computer opponent ---

    # reaction: seconds between aiming updates, error: aim miss in px,
    # aim: how far from the paddle centre it likes to hit the ball (varies
    # the return angle), speed: share of the human paddle speed

DIFFICULTIES = {
        "easy" : {"reaction": 0.32, "error": 60, "aim": 20, "speed": 0.70},
        "medium": {"reaction": 0.18, "error": 30, "aim": 35, "speed": 0.88},
        "hard": {"reaction": 0.08, "error": 12, "aim": 45, "speed": 1.00},
}

class AIPlayer:
    """Plays the right paddle.

    It predicts where the ball will arrive (including wall bounces), aims
    there with a small error that stays the same for a whole shot, and moves
    smoothly at a limited speed. It never jitters and never teleports, and
    since the ball keeps speeding up it can always be beaten.
    """

    def __init__(self, level="medium"):
        self.cfg = DIFFICULTIES[level]
        self.target = H / 2
        self.timer = 0.0
        self.error = 0.0
        self.was_incoming = False

    def _predict(self, game):
        r = BALL_SIZE / 2
        face = PADDLE_X_RIGHT - r
        t = (face - game.bx) / game.vx
        y = game.by + game.vy * t
        span = H - 2 * r
        y = (y - r) % (2 * span)
        if y > span:
            y = 2 * span - y
        return y + r

    def update(self, game, dt):
        """Returns the paddle direction (-1, 1) for this frame."""
        incoming = game.vx > 0
        if incoming:
            if not self.was_incoming:
                reach = self.cfg["error"] + self.cfg["aim"]
                self.error = random.uniform(-reach, reach)
                self.timer = self.cfg["reaction"]
            self.timer -= dt
            if self.timer <= 0:
                self.target = self._predict(game) + self.error
                self.timer = self.cfg["reaction"]
        else:
            self.target = H / 2
        self.was_incoming = incoming

        diff = self.target - (game.right_y + PADDLE_H / 2)
        limit = self.cfg["speed"]
        return _clamp(diff / (PADDLE_SPEED * max(dt, 0.001)), -limit, limit)