import pygame as pg

from game import AIPlayer, PongGame
from gui_blueprint import (Menu, handle_global_event, init_display, surface, get_theme, present, set_theme)
from lan import host_lan_game, host_online_game, join_lan_game, join_online_game, load_settings, save_setting
from render import draw_court

FPS = 60

# ---------------- game loop (single player and local two player) ----------------
def play_game(mode, level="medium"):
    """mode: "single" (deg mot maskin) eller "multi" (to mot hverandre på samme keyboard).
    Left paddle: W/S (også piler i singleplayer). Right paddle: UP/DOWN """
    game = PongGame()
    ai = AIPlayer(level) if mode == "single" else None
    paused = False
    show_fps = False
    clock =  pg.time.Clock()

    while True:
        dt = min(clock.tick(FPS) / 1000, 0.05) # cap so a stall nnever makes the ball jump

        for event in pg.event.get():
            if handle_global_event(event):
                continue

            if event.type == pg.KEYDOWN:
                if event.key == pg.K_ESCAPE:
                    return              # back to menu, score is dropped
                elif event.key == pg.K_SPACE:
                    paused = not paused
                elif event.key == pg.K_r:
                    game.reset_game()
                elif event.key == pg.K_F3:
                    show_fps = not show_fps


        # get_pressed() sees the keys that are down rn
        # so pressing W and S at the same time wont cause problems or make the paddle stuck
        keys = pg.key.get_pressed()
        if mode == "single":
            left_dir = (keys[pg.K_s] or keys[pg.K_DOWN]) - (keys[pg.K_w] or keys[pg.K_UP])
            right_dir = ai.update(game, dt)
            hints = ("W / S", "")
        else:
            left_dir = keys[pg.K_s] - keys[pg.K_w]
            right_dir = keys[pg.K_DOWN] - keys[pg.K_UP]
            hints = ("W / S", "Up / Down")

        if not paused:
            game.step(dt, left_dir, right_dir)

        draw_court(surface(), game, paused=paused, hints=hints, fps=clock.get_fps() if show_fps else None)
        present()

# ---------------- menus ----------------

def single_player_menu():
    level = Menu("Difficulty", [("Easy", "easy"), ("Medium", "medium"), ("Hard", "hard"), ("Back", "back")], esc="back").run()

    if level != "back":
        play_game("single", level)

def lan_menu():
    while True:
        choice = Menu("LAN game", [("Host game", "host"), ("Join game", "join"), ("Back", "back")], esc="back").run()

        if choice == "host":
            host_lan_game()
        elif choice == "join":
            join_lan_game()
        else: return

def online_menu():
    while True:
        choice = Menu("Online game", [("Host game", "host"), ("Join game", "join"), ("Back", "back")], esc="back").run()

        if choice == "host":
            host_online_game()
        elif choice == "join":
            join_online_game()
        else: return

def multiplayer_menu():
    while True:
        choice = Menu("Multiplayer", [("Two players, one keyboard", "local"), ("LAN", "lan"), ("Online", "online"), ("Back", "back")], esc="back").run()

        if choice == "local":
            play_game("multi")
        elif choice == "lan":
            lan_menu()
        elif choice == "online":
            online_menu()
        else: return

def main():
    pg.init()
    init_display()
    set_theme(load_settings().get("theme", "white"))
    while True:
        color = f"Color: {get_theme().capitalize()}"
        choice = Menu("", [("Single player", "single"), ("Multiplayer", "multi"),
                           (color, "color"), ("Quit", "quit")], logo=True).run()

        if choice == "single":
            single_player_menu()
        elif choice == "multi":
            multiplayer_menu()
        elif choice == "color":
            new = "purple" if get_theme() == "white" else "white"
            set_theme(new)
            save_setting("theme", new)
        else:
            break
    pg.quit()


if __name__ == "__main__":
    main()