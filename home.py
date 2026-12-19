import sys
import pygame
import game_loop
import re

pygame.init()

(WIDTH, HEIGHT) = game_loop.WINDOW_SIZE

window = pygame.display.set_mode((WIDTH, HEIGHT))
screen = pygame.Surface((WIDTH, HEIGHT))
pygame.display.set_caption("My Game")
clock = pygame.time.Clock()

title_font = pygame.font.Font(None, 96)
text_font = pygame.font.Font(None, 48) 

keybinds = dict(game_loop.DEFAULT_KEYBINDS)
waiting_for = None
warning_text = ""

REBINDABLE = ["left", "right", "soft_drop", "rotate", "rotate_reverse", "hard_drop", "hold", "pause", "restart"]
key_font = pygame.font.Font(None, 20) 

left_arrow = pygame.Rect(WIDTH // 2 - 180, HEIGHT // 2 - 28, 35, 55)
right_arrow = pygame.Rect(WIDTH // 2 + 145, HEIGHT // 2 - 28, 35, 55)

BG = (20, 24, 40)
BG_DARK = (38, 45, 74)
WHITE = (240, 230, 230)

all_skins = game_loop.load_skins()
skin_names = sorted(all_skins)
selected_skin_index = 0

class Button:

    BTN = (60, 70, 110)
    BTN_HOVER = (90, 105, 160)
    TEXT_COLOUR = (240, 230, 230)

    def __init__(self, text, center, action, size=(300, 60)):
        self.text = text
        self.action = action
        self.rect = pygame.Rect(0, 0, *size)
        self.rect.center = center
        self.font = pygame.font.Font(None, 48)

    def draw(self, surface):
        hovered = self.rect.collidepoint(canvas_pos(pygame.mouse.get_pos()))
        if hovered:
            colour = self.BTN_HOVER
        else:
            colour = self.BTN
        pygame.draw.rect(surface, colour, self.rect, border_radius=10)
        label = self.font.render(self.text, True, self.TEXT_COLOUR)
        surface.blit(label, label.get_rect(center = self.rect.center))

    def clicked(self, event):
        return (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
            and self.rect.collidepoint(canvas_pos(event.pos))
        )


button = [
    Button("Play", (WIDTH // 2, 300), "game"),
    Button("Settings", (WIDTH // 2, 380), "options"),
    Button("Skins", (WIDTH // 2, 460), "skins"),
    Button("Quit", (WIDTH // 2, 540), "quit"),
]

state = "menu"

def canvas_pos(pos):
    return game_loop.window_to_canvas(pos, (WIDTH, HEIGHT))

def display_name(folder_name):
    name = re.sub(r"^\d+\.", "", folder_name)   # remove the "1." prefix
    name = re.sub(r"^skin_", "", name)          # remove the "skin_" prefix
    name = name.replace("_", " ").capitalize()  # "minimalistic" -> "Minimalistic"
    return name + " skin"

def draw_menu():
    screen.fill(BG)
    title = title_font.render("Mini Tetris", True, WHITE)
    screen.blit(title, title.get_rect(center = (WIDTH // 2, 140)))
    for b in button:
        b.draw(screen)

# ================================================================ keybinds

def rebind(keybinds, action, new_key):
    for other, key in keybinds.items():
        if key == new_key and other != action:
            return other
    keybinds[action] = new_key
    return None


def reset_rect():
    rect = pygame.Rect(0, 0, 100, 50)
    rect.center = (WIDTH // 2, HEIGHT - 50)
    return rect


def reset_keybinds():
    global keybinds
    keybinds = dict(game_loop.DEFAULT_KEYBINDS)


def keybind_rect(index):
    rect = pygame.Rect(0, 0, 100, 50)
    rect.center = (WIDTH // 2 + 150, HEIGHT // 2 - 200 + (index - 1) * 60)
    return rect


def draw_keybind(action, index, key, selected):
    label = text_font.render(action.replace("_", " ").capitalize(), True, WHITE)
    y = HEIGHT // 2 - 200 + (index - 1) * 60
    screen.blit(label, label.get_rect(midleft = (WIDTH // 2 - 250, y)))

    rect = keybind_rect(index)
    pygame.draw.rect(screen, BG_DARK, rect)
    if selected:
        pygame.draw.rect(screen, WHITE, rect, 3)
    text = "..." if selected else pygame.key.name(key).upper()
    key_label = key_font.render(text, True, WHITE)
    screen.blit(key_label, key_label.get_rect(center = rect.center))
    
    r_rect = reset_rect()
    pygame.draw.rect(screen, BG_DARK, r_rect)


def draw_settings(text):
    screen.fill(BG)
    msg = text_font.render(text, True, WHITE)
    screen.blit(msg, msg.get_rect(center = (WIDTH // 2, HEIGHT // 2 - 275)))

    for index, action in enumerate(REBINDABLE, start = 1):
        draw_keybind(action, index, keybinds[action], action == waiting_for)

    if warning_text:
        warning = text_font.render(warning_text, True, (255, 120, 120))
        screen.blit(warning, warning.get_rect(center = (WIDTH // 2, HEIGHT // 2)))

    reset_label = text_font.render("Reset", True, WHITE)
    screen.blit(reset_label, reset_label.get_rect(center = (WIDTH // 2, HEIGHT - 50)))

# ================================================================ skins

def draw_skin_menu(text):
    screen.fill(BG)
    msg = text_font.render(text + " (ESC to go back)", True, WHITE)
    screen.blit(msg, msg.get_rect(center = (WIDTH // 2, HEIGHT // 2 - 200)))
    rect = pygame.Rect(0, 0, 200, 200)
    rect.center = (WIDTH // 2, HEIGHT // 2)
    pygame.draw.rect(screen, BG_DARK, rect)

    name = skin_names[selected_skin_index]
    preview = pygame.transform.scale(all_skins[name]["I"], (120, 120))
    screen.blit(preview, preview.get_rect(center = rect.center))

    label = text_font.render(display_name(name), True, WHITE)
    screen.blit(label, label.get_rect(center = (WIDTH // 2, rect.bottom + 40)))
    
    pygame.draw.line(screen, WHITE, (WIDTH // 2 - 150, HEIGHT // 2 - 25), (WIDTH // 2 - 175, HEIGHT // 2), width=10)
    pygame.draw.line(screen, WHITE, (WIDTH // 2 - 175, HEIGHT // 2), (WIDTH // 2 - 150, HEIGHT // 2 + 25), width=10)

    pygame.draw.line(screen, WHITE, (WIDTH // 2 + 150, HEIGHT // 2 - 25), (WIDTH // 2 + 175, HEIGHT // 2), width=10)
    pygame.draw.line(screen, WHITE, (WIDTH // 2 + 175, HEIGHT // 2), (WIDTH // 2 + 150, HEIGHT // 2 + 25), width=10)


def start_game():
    global running
    skin = all_skins[skin_names[selected_skin_index]]
    #screen = pygame.display.set_mode(game_loop.WINDOW_SIZE)
    result = game_loop.run(screen, skin, keybinds)

    #screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.event.clear()
    if result == "quit":
        running = False
 
running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
 
        if state == "menu":
            for b in button:
                if b.clicked(event):
                    if b.action == "quit":
                        running = False
                    elif b.action == "game":
                        start_game()
                    else:
                        state = b.action
        elif state == "skins":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if right_arrow.collidepoint(canvas_pos(event.pos)):
                    selected_skin_index = (selected_skin_index + 1) % len(skin_names)
                if left_arrow.collidepoint(canvas_pos(event.pos)):
                    selected_skin_index = (selected_skin_index - 1) % len(skin_names)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RIGHT:
                    selected_skin_index = (selected_skin_index + 1) % len(skin_names)
                if event.key == pygame.K_LEFT:
                    selected_skin_index = (selected_skin_index - 1) % len(skin_names)
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    state = "menu"
        elif state == "options":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = canvas_pos(event.pos)
                waiting_for = None
                warning_text = ""
                if reset_rect().collidepoint(pos):
                    reset_keybinds()
                for index, action in enumerate(REBINDABLE, start = 1):
                    if keybind_rect(index).collidepoint(pos):
                        waiting_for = action
            elif event.type == pygame.KEYDOWN:
                if waiting_for is not None:
                    if event.key == pygame.K_ESCAPE:
                        waiting_for = None
                        warning_text = ""
                    else:
                        conflict = rebind(keybinds, waiting_for, event.key)
                        if conflict is None:
                            waiting_for = None
                            warning_text = ""
                        else:
                            key_name = pygame.key.name(event.key).upper()
                            warning_text = f"{key_name} is already used"
                elif event.key == pygame.K_ESCAPE:
                    state = "menu"


        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            state = "menu"

    if state == "menu":
        draw_menu()
    elif state == "options":
        draw_settings("Keybinds")
    elif state == "skins":
        draw_skin_menu("Skins")
 
    game_loop.present(screen, BG)
    clock.tick(60)
 
pygame.quit()
sys.exit()