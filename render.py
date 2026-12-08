"""Draws the court. Used by local play, the LAN/online host and the client."""
import pygame as pg

from game import (BALL_SIZE, PADDLE_H, PADDLE_W, PADDLE_X_LEFT, PADDLE_X_RIGHT)
from gui_blueprint import (BLACK, DIM, GREY, HEIGHT, WHITE, WIDTH, draw_score, draw_text)

SQUARE_BALL = False  # the original ball is a square; set false for a round one

def draw_court(surf, game, you=None, paused=False, fps=None, hints=None):
    """you: "left" or "right" marks the paddle the player controls.
    hints: optional (left_text, right_text) key hints shown at the bottom.
    fps: show this number in the corner when given."""
    surf.fill(BLACK)

    # center line
    for y in range(0, HEIGHT, 26):
        pg.draw.rect(surf, WHITE, (WIDTH // 2 - 3, y, 6, 14))

    draw_score(surf, game.score[0], WIDTH // 2 - 100, 28)
    draw_score(surf, game.score[1], WIDTH // 2 + 100, 28)

    pg.draw.rect(surf, WHITE, (PADDLE_X_LEFT, int(game.left_y), PADDLE_W, PADDLE_H))
    pg.draw.rect(surf, WHITE, (PADDLE_X_RIGHT, int(game.right_y), PADDLE_W, PADDLE_H))

    # the ball blinks while it waits to be served

    if game.serve_timer <= 0 or int(game.serve_timer * 10) % 2 == 0:
        r = BALL_SIZE // 2
        if SQUARE_BALL:
            pg.draw.rect(surf, WHITE, (int(game.bx) - r, int(game.by) - r, BALL_SIZE, BALL_SIZE))
        else:
            pg.draw.circle(surf, WHITE, (int(game.bx), int(game.by)), r)

    if hints:
        draw_text(surf, hints[0], 18, center=(PADDLE_X_LEFT + 60, HEIGHT - 20), color=DIM)
        draw_text(surf, hints[1], 18, center=(PADDLE_X_RIGHT - 50, HEIGHT - 20), color=DIM)

    if you:
        x = PADDLE_X_LEFT + PADDLE_W // 2 if you == "left" else PADDLE_X_RIGHT + PADDLE_W // 2
        y = int(game.left_y if you == "left" else game.right_y)
        draw_text(surf, "you", 18, center=(x + (28 if you == "left" else -28), y + PADDLE_H // 2), color=GREY)

    if fps is not None:
        draw_text(surf, f"{fps:.0f} fps", 16, topleft=(8, 6), color=GREY)

    if paused:
        box = pg.Rect(0, 0, 260, 90)
        box.center = (WIDTH // 2, HEIGHT // 2)
        pg.draw.rect(surf, BLACK, box)
        pg.draw.rect(surf, WHITE, box, 2)
        draw_text(surf, "Paused", 36, center=box.center)