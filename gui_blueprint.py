import pygame

DARK_GRAY = (30, 30, 30)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

DEFAULT_FONT = "arial"
DEFAULT_FONT_SIZE = 36
DEFAULT_BUTTON_COLOR = (70, 130, 180)
DEFAULT_HOVER_COLOR = (100, 160, 210)
DEFAULT_TEXT_COLOR = (WHITE)
DEFAULT_BG_COLOR = (DARK_GRAY)

pygame.font.init()

class Button:
    def __init__(self, x, y, width, height, text, font=None, font_size=DEFAULT_FONT_SIZE, color=DEFAULT_BUTTON_COLOR, hover_color=DEFAULT_HOVER_COLOR, text_color=DEFAULT_TEXT_COLOR):

        self.rect = pygame.Rect(x, y, width, height)
        self.text = text
        self.color = color
        self.hover_color = hover_color
        self.text_color = text_color
        self.font = pygame.font.SysFont(font or DEFAULT_FONT, font_size)

    def draw(self, surface):
        mouse_pos = pygame.mouse.get_pos()
        is_hovered = self.rect.collidepoint(mouse_pos)
        color = self.hover_color if is_hovered else self.color
        pygame.draw.rect(surface, color, self.rect, border_radius=10)
        text_surf = self.font.render(self.text, True, self.text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)
    
    def is_clicked(self, event):
        return event.type == pygame.MOUSEBUTTONDOWN and self.rect.collidepoint(event.pos)

class Label:
    def __init__(self, x, y, text, font=None, font_size=DEFAULT_FONT_SIZE, text_color=DEFAULT_TEXT_COLOR):
        self.text = text
        self.text_color = text_color
        self.font = pygame.font.SysFont(font or DEFAULT_FONT, font_size)
        self.x = x
        self.y = y
    
    def draw(self, surface):
        text_surf = self.font.render(self.text, True, self.text_color)
        text_rect = text_surf.get_rect(center=(self.x, self.y))
        surface.blit(text_surf, text_rect)
    
class Menu:
    def __init__(self, screen, title="Main Menu", bg_color =DEFAULT_BG_COLOR):
        self.screen = screen
        self.title = Label(screen.get_width()//2, 100, title, font_size=50)
        self.bg_color = bg_color
        self.buttons = []
    
    def add_button(self, button):
        self.buttons.append(button)
    
    def draw(self):
        self.screen.fill(self.bg_color)
        self.title.draw(self.screen)
        for button in self.buttons:
            button.draw(self.screen)
        pygame.display.flip()

