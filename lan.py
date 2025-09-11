import socket
import pygame

def text_input_box(screen, prompt, default_text=""):
    pygame.font.init()
    font = pygame.font.SysFont(None, 40)
    input_box = pygame.Rect(screen.get_width()//2 - 150, screen.get_height()//2, 300, 50)
    color_inactive = pygame.Color(180, 180, 180)
    color_active = pygame.Color(70, 130, 180)
    color = color_inactive
    active = False
    text = default_text
    done = False

    while not done:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit()
            if event.type == pygame.MOUSEBUTTONDOWN:
                # if the user clicked on the input_box rect.
                if input_box.collidepoint(event.pos):
                    active = not active
                else:
                    active = False
                color = color_active if active else color_inactive
            if event.type == pygame.KEYDOWN:
                if active:
                    if event.key == pygame.K_RETURN:
                        done = True
                    elif event.key == pygame.K_BACKSPACE:
                        text = text[:-1]
                    else:
                        if len(text) < 32:
                            text += event.unicode

        screen.fill((0, 0, 0))
        prompt_surf = font.render(prompt, True, (255, 255, 255))
        screen.blit(prompt_surf, (screen.get_width()//2 - prompt_surf.get_width()//2, screen.get_height()//2 - 60))
        txt_surface = font.render(text, True, (255, 255, 255))
        width = max(300, txt_surface.get_width()+10)
        input_box.w = width
        screen.blit(txt_surface, (input_box.x+5, input_box.y+10))
        pygame.draw.rect(screen, color, input_box, 2)
        pygame.display.flip()
    return text


def host_lan_game(screen):
    host  = socket.gethostbyname(socket.gethostname())
    port = 5555
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((host, port))
    server.listen(1)
    print(f"Hosting on {host}:{port}, waiting for a player to join...")

    waiting = True
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                exit()
        
        screen.fill((0, 0, 0,))
        font = pygame.font.SysFont(None, 48)
        text = font.render(f"Hosting on {host}:{port}", True, (255, 255, 255))
        screen.blit(text, (50, screen.get_height()//2 - 24))
        pygame.display.flip()
        server.settimeout(0.5)
        try:
            conn, addr = server.accept()
            waiting = False
        except socket.timeout:
            continue
    
    # Here you would start your networked game loop and exchange data
    # For now, just close the connection
    conn.close()
    server.close()

def join_lan_game(screen):
    host = text_input_box(screen, "Enter Host IP: ")
    port_str = text_input_box(screen, "Enter Port: ", "5555")

    try:
        port = int(port_str)
    except ValueError:
        port = 5555
    
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        client.connect((host, port))
        print(f"Connected to server host at {host}:{port}")
        connected = True
    except Exception as e:
        print(f"Failed to connect to server: {e}")
        connected = False

    screen.fill((0, 0, 0,))
    font = pygame.font.SysFont(None, 48)
    if connected:
        text = font.render(f"Connected! Press any key to return.", True, (0, 255, 0))
    else:
        text = font.render(f"Failed to connect to {host}:{port}. Press any key.", True, (255, 0, 0))
    screen.blit(text, (50, screen.get_height()//2))
    pygame.display.flip()
    wait_for_key()

    client.close()