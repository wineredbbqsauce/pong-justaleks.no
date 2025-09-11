import pygame
import math
import os
import random
from gui_blueprint import Button, Menu
from lan import host_lan_game, join_lan_game

pygame.init()

# Window
WIDTH, HEIGHT = 800, 600
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("PONG")

clock = pygame.time.Clock()
FPS = 30

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GREEN = (0, 255, 0)


ORIG_WIDTH, ORIG_HEIGHT = WIDTH, HEIGHT


# ---------------- FONTS -----------------


def get_fonts(height):
    font_size_score = max(16, height // 15)
    font_size_fps = max(12, height // 30)
    font_size_pause = max(32, height // 8)
    font_path = pygame.font.match_font('freesansbold')
    font_score = pygame.font.Font(font_path, font_size_score)
    font_fps = pygame.font.Font(font_path, font_size_fps)
    font_pause = pygame.font.Font(font_path, font_size_pause)
    return font_score, font_fps, font_pause

            ############################################################
            # +------------------------------------------------------+ #
            # |                       STRIKER                        | #
            # +------------------------------------------------------+ #
            ############################################################

def calculate_paddle_speed(width, height):
    base_width, base_height = 800, 600
    base_speed = 14.5

    base_diag = math.hypot(base_width, base_height)
    current_diag = math.hypot(width, height)

    scale = current_diag / base_diag

    return base_speed * max(1.0, scale ** 2)


def calculate_ball_speed(width, height):
    base_width, base_height = 800, 600
    base_speed = 6.0

    base_diag = math.hypot(base_width, base_height)
    current_diag = math.hypot(width, height)

    scale = current_diag / base_diag

    return base_speed * max(1.0, scale ** 2)


class Striker:
    def __init__(self, posx, posy, width, height, speed, color):
        self.posx = posx
        self.posy = posy
        self.width = width
        self.height = height
        self.speed = speed
        self.color = color
        self.geekRect = pygame.Rect(posx, posy, width, height)

    def display(self):
        pygame.draw.rect(screen, self.color, self.geekRect)

    def update(self, yFac):
        self.posy += self.speed * yFac
        if self.posy <= 0:
            self.posy = 0
        elif self.posy + self.height >= HEIGHT:
            self.posy = HEIGHT - self.height
        self.geekRect = pygame.Rect(self.posx, self.posy, self.width, self.height)

    def displayScore(self, font, text, score, x, y, color):
        render = font.render(text+str(score), True, color)
        text_rect = render.get_rect(center=(x, y))
        screen.blit(render, text_rect)

    def getRect(self):
        return self.geekRect

            ############################################################
            # +------------------------------------------------------+ #
            # |                     BALL CLASS                       | #
            # +------------------------------------------------------+ #
            ############################################################

class Ball:
    def __init__(self, posx, posy, radius, speed, speedy, color):
        self.radius = radius
        self.speed = float(speed)
        self.color = color
        self.reset()

    def display(self):
        pygame.draw.circle(screen, self.color, (int(self.posx), int(self.posy)), self.radius)

    def update(self):
        self.posx += self.speed * self.direction
        self.posy += self.speed * math.sin(self.angle)

        # Bounce top/bottom
        if self.posy <= self.radius:
            self.posy = self.radius
            self.angle = -self.angle
        elif self.posy >= HEIGHT - self.radius:
            self.posy = HEIGHT - self.radius
            self.angle = -self.angle

        # Score logic: opposite player gets point
        if self.posx <= self.radius:
            self.reset()
            return 2  # Player 2 scores
        elif self.posx >= WIDTH - self.radius:
            self.reset()
            return 1  # Player 1 scores
        return 0

    def reset(self):
        self.posx = WIDTH // 2
        self.posy = HEIGHT // 2
        self.direction = random.choice([-1, 1])
        self.angle = math.radians(random.choice([-45, 45]))
        self.speed = calculate_ball_speed(WIDTH, HEIGHT)

    def hit(self, paddle):
        paddle_center = paddle.posy + paddle.height / 2
        relative_intersect = (self.posy - paddle_center) / (paddle.height / 2)
        relative_intersect = max(-1, min(1, relative_intersect))
        max_bounce_angle = math.radians(75)
        self.angle = relative_intersect * max_bounce_angle
        self.direction *= -1
        self.speed = min(self.speed + 0.1, 10)

    def getRect(self):
        return pygame.Rect(int(self.posx - self.radius), int(self.posy - self.radius), self.radius*2, self.radius*2)


# ---------------- RESIZE -----------------


def resize_elements(x_scale, y_scale, left_paddle, right_paddle, ball):
    left_paddle.posx = int(30 * x_scale)
    left_paddle.posy = int((ORIG_HEIGHT//2 - 60) * y_scale)
    left_paddle.width = int(10 * x_scale)
    left_paddle.height = int(120 * y_scale)
    left_paddle.speed = calculate_paddle_speed(WIDTH, HEIGHT)
    left_paddle.geekRect = pygame.Rect(left_paddle.posx, left_paddle.posy, left_paddle.width, left_paddle.height)

    right_paddle.posx = int(WIDTH - 40 * x_scale)
    right_paddle.posy = int((ORIG_HEIGHT//2 - 60) * y_scale)
    right_paddle.width = int(10 * x_scale)
    right_paddle.height = int(120 * y_scale)
    right_paddle.speed = calculate_paddle_speed(WIDTH, HEIGHT)
    right_paddle.geekRect = pygame.Rect(right_paddle.posx, right_paddle.posy, right_paddle.width, right_paddle.height)

    ball.radius = int(7 * ((x_scale + y_scale) / 2))
    ball.speed = calculate_ball_speed(WIDTH, HEIGHT)


            ############################################################
            # +------------------------------------------------------+ #
            # |                        MENU                          | #
            # +------------------------------------------------------+ #
            ############################################################


def main_menu(screen):
    menu = Menu(screen, title="PONG")
    single_btn = Button(screen.get_width()//2 - 100, screen.get_height()//2 - 80, 200, 60, "Single Player")
    multi_btn = Button(screen.get_width()//2 - 100, screen.get_height()//2, 200, 60, "Multiplayer")
    quit_btn = Button(screen.get_width()//2 - 100, screen.get_height()//2 + 80, 200, 60, "Quit")
    menu.add_button(single_btn)
    menu.add_button(multi_btn)
    menu.add_button(quit_btn)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit()
            if single_btn.is_clicked(event):
                return "single"
            if multi_btn.is_clicked(event):
                return "multi"
            if quit_btn.is_clicked(event):
                pygame.quit()
                exit()
        menu.draw()

def multiplayer_menu(screen):
    menu = Menu(screen, title="Multiplayer")
    local_btn = Button(screen.get_width()//2 - 100, screen.get_height()//2 - 80, 200, 60, "Local")
    lan_btn = Button(screen.get_width()//2 - 100, screen.get_height()//2, 200, 60, "LAN")
    back_btn = Button(screen.get_width()//2 - 100, screen.get_height()//2 + 80, 200, 60, "Back")
    menu.add_button(local_btn)
    menu.add_button(lan_btn)
    menu.add_button(back_btn)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit()
            if local_btn.is_clicked(event):
                return "local"
            if lan_btn.is_clicked(event):
                return "lan"
            if back_btn.is_clicked(event):
                return "back"
        menu.draw()

def lan_menu(screen):
    menu = Menu(screen, title="LAN Multiplayer")
    host_btn = Button(screen.get_width()//2 - 100, screen.get_height()//2 - 80, 200, 60, "Host Lobby")
    join_btn = Button(screen.get_width()//2 - 100, screen.get_height()//2, 200, 60, "Join Lobby")
    back_btn = Button(screen.get_width()//2 - 100, screen.get_height()//2 + 80, 200, 60, "Back")
    menu.add_button(host_btn)
    menu.add_button(join_btn)
    menu.add_button(back_btn)

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit()
            if host_btn.is_clicked(event):
                return "host"
            if join_btn.is_clicked(event):
                return "join"
            if back_btn.is_clicked(event):
                return "back"
        menu.draw()

            ############################################################
            # +------------------------------------------------------+ #
            # |                      GAME LOOP                       | #
            # +------------------------------------------------------+ #
            ############################################################


def play_game(screen, mode):

    global WIDTH, HEIGHT

    ai_reaction_time = 10  # Higher = slower AI reaction (frames)
    ai_error_chance = 0.15  # 0.0 = perfect, 1.0 = always fails
    ai_timer = 0

    paddle_speed = calculate_paddle_speed(WIDTH, HEIGHT)

    left_paddle = Striker(30, HEIGHT//2 - 60, 10, 120, paddle_speed, WHITE)
    right_paddle = Striker(WIDTH-40, HEIGHT//2 - 60, 10, 120, paddle_speed, WHITE)
    ball = Ball(0, 0, 7, calculate_ball_speed(WIDTH, HEIGHT), 7, WHITE)
    ball.reset()
    geek1Score, geek2Score = 0, 0
    geek1YFac, geek2YFac = 0, 0
    paused = False
    running = True
    font_score, font_fps, font_pause = get_fonts(HEIGHT)
    cooldown = False
    cooldown_start = 0
    cooldown_duration = 400
    fast_mode = False

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit()
            elif event.type == pygame.VIDEORESIZE:
                WIDTH, HEIGHT = event.w, event.h
                screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
                x_scale = WIDTH / ORIG_WIDTH
                y_scale = HEIGHT / ORIG_HEIGHT
                resize_elements(x_scale, y_scale, left_paddle, right_paddle, ball)
                font_score, font_fps, font_pause = get_fonts(HEIGHT)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_w:
                    geek1YFac = -1
                if event.key == pygame.K_s:
                    geek1YFac = 1
                if mode == "multi":
                    if event.key == pygame.K_UP:
                        geek2YFac = -1
                    if event.key == pygame.K_DOWN:
                        geek2YFac = 1
                if event.key == pygame.K_ESCAPE:
                    return  # Back to menu, scores reset automatically
                if event.key == pygame.K_SPACE:
                    paused = not paused

#                                   Toggle Fast Mode

                if event.key == pygame.K_f:
                    fast_mode = not fast_mode
                    if fast_mode:
                        speed_multiplier = 2.5
                    else:
                        speed_multiplier = 1.0
                    
                    left_paddle.speed = paddle_speed * speed_multiplier
                    right_paddle.speed = paddle_speed * speed_multiplier
                    ball.speed = calculate_ball_speed(WIDTH, HEIGHT) * speed_multiplier

#                                   Reset Game
                
                if event.key == pygame.K_r:
                    geek1Score, geek2Score = 0, 0
                    left_paddle.posx = 30
                    left_paddle.posy = HEIGHT//2 - left_paddle.height//2
                    right_paddle.posx = WIDTH - 30 - right_paddle.width
                    right_paddle.posy = HEIGHT//2 - right_paddle.height//2
                    left_paddle.speed = paddle_speed
                    right_paddle.speed = paddle_speed
                    ball.reset()
                
            
            elif event.type == pygame.KEYUP:
                if event.key in [pygame.K_w, pygame.K_s]:
                    geek1YFac = 0
                if mode == "multi" and event.key in [pygame.K_UP, pygame.K_DOWN]:
                    geek2YFac = 0

        if not paused:
            left_paddle.update(geek1YFac)
            if mode == "single":
                ai_timer += 1
                if ai_timer >= ai_reaction_time:
                    ai_timer = 0

                    # AI makes a mistake with some probability

                    if random.random() < ai_error_chance:
                        geek2YFac = random.choice([-1, 0, 1])  # Move randomly
                    else:
                        if ball.posy < right_paddle.posy + right_paddle.height // 2:
                            geek2YFac = -1
                        elif ball.posy > right_paddle.posy + right_paddle.height // 2:
                            geek2YFac = 1
                        else:
                            geek2YFac = 0
            right_paddle.update(geek2YFac)

            point = ball.update()

            if ball.getRect().colliderect(left_paddle.getRect()):
                ball.hit(left_paddle)
            if ball.getRect().colliderect(right_paddle.getRect()):
                ball.hit(right_paddle)

            if point == 1:
                geek1Score += 1
            elif point == 2:
                geek2Score += 1

#                                   DRAW
        screen.fill(BLACK)
        line_color = WHITE
        line_width = max(2, WIDTH // 200)
        dash_height = max(10, HEIGHT // 40)
        gap = dash_height//2
        for y in range(0, HEIGHT, dash_height + gap):
            pygame.draw.rect(screen, line_color, (WIDTH//2 - line_width//2, y, line_width, dash_height))

        left_paddle.display()
        right_paddle.display()
        ball.display()

        score_offset = int(80 * (WIDTH / ORIG_WIDTH))
        score_y = int(40 * (HEIGHT / ORIG_HEIGHT))
        left_paddle.displayScore(font_score, "Score: ", geek1Score, WIDTH//2 - score_offset, score_y, WHITE)
        right_paddle.displayScore(font_score, "Score: ", geek2Score, WIDTH//2 + score_offset, score_y, WHITE)

        fps_text = font_fps.render(f"FPS: {int(clock.get_fps())}", True, GREEN)
        screen.blit(fps_text, (10, 10))

        if paused:
            pause_text = font_pause.render("PAUSED", True, GREEN)
            pause_rect = pause_text.get_rect(center=(WIDTH//2, HEIGHT//2))

            screen.blit(pause_text, pause_rect)

        pygame.display.flip()
        clock.tick(FPS)

# ---------------- MAIN -----------------
def main():
    while True:
        mode = main_menu(screen)
        if mode == "single":
            play_game(screen, mode)
        elif mode == "multi":
            while True:
                multi_mode = multiplayer_menu(screen)
                if multi_mode == "local":
                    play_game(screen, "multi")
                elif multi_mode == "lan":
                    while True:
                        lan_mode = lan_menu(screen)
                        if lan_mode == "host":
                            host_lan_game(screen)
                        elif lan_mode == "join":
                            join_lan_game(screen)
                        elif lan_mode == "back":
                            break
                elif multi_mode == "back":
                    break

if __name__ == "__main__":
    main()
    pygame.quit()
