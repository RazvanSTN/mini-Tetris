import sys
import os


os.environ["SDL_VIDEO_WINDOW_POS"] = "0,0"

if sys.platform == "win32":
    import ctypes
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import pygame
import re
import random
import game_loop
import multiplayer

pygame.init()

(WIDTH, HEIGHT) = game_loop.WINDOW_SIZE

desktop_w, desktop_h = pygame.display.get_desktop_sizes()[0]
window = pygame.display.set_mode((desktop_w, desktop_h), pygame.NOFRAME)

screen = pygame.Surface((WIDTH, HEIGHT))
pygame.display.set_caption("My Game")
clock = pygame.time.Clock()

title_font = pygame.font.Font(None, 96)
text_font = pygame.font.Font(None, 48) 

keybinds = dict(game_loop.DEFAULT_KEYBINDS)
waiting_for = None
warning_text = ""
warning_until = 0
saved_until = 0

REBINDABLE = ["left", "right", "soft_drop", "rotate", "rotate_reverse", "hard_drop", "hold"]
key_font = pygame.font.Font(None, 20) 
ip_font = pygame.font.Font(os.path.join(os.path.dirname(__file__), "Fonts", "Roboto-Regular.ttf"), 28)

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
    Button("Play", (WIDTH // 2, 300), "play"),
    Button("Settings", (WIDTH // 2, 380), "settings"),
    Button("Quit", (WIDTH // 2, 460), "quit"),
]

settings_button = [
    Button("Skins", (WIDTH // 2, HEIGHT // 2 - 20), "skins"),
    Button("Keybinds", (WIDTH // 2, HEIGHT // 2 + 60), "keybinds"),
    Button("Sounds", (WIDTH // 2, HEIGHT // 2 + 140), "sounds"),
]

BACK_TO = {
    "play" : "menu",
    "multiplayer" : "play",
    "host" : "multiplayer",
    "join" : "multiplayer",
    "lobby" : "multiplayer",
    "settings" : "menu",
    "skins" : "settings",
    "keybinds" : "settings",
    "sounds" : "settings",

}

class TextField:
    def __init__(self, label, center, text="", max_len = 5, chars="0123456789"):
        self.label = label
        self.rect = pygame.Rect(0, 0, 300, 50)
        self.rect.center = center
        self.text = text
        self.max_len = max_len
        self.chars = chars
        self.focused = False

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.focused = self.rect.collidepoint(canvas_pos(event.pos))
        elif event.type == pygame.KEYDOWN and self.focused:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.unicode and event.unicode in self.chars and len(self.text) < self.max_len:
                self.text += event.unicode  

    def draw(self, surface):
        label = key_font.render(self.label, True, WHITE)
        surface.blit(label, label.get_rect(bottomleft = (self.rect.left, self.rect.top - 4)))
        pygame.draw.rect(surface, BG_DARK, self.rect, border_radius=6)
        if self.focused:
            pygame.draw.rect(surface, WHITE, self.rect, 2, border_radius=6)
        txt = ip_font.render(self.text, True, WHITE)
        surface.blit(txt, txt.get_rect(midleft = (self.rect.left + 12, self.rect.centery)))

play_button = [
    Button("Solo", (WIDTH // 2, HEIGHT // 2 - 40), "solo"),
    Button("Multiplayer", (WIDTH // 2, HEIGHT // 2 + 40), "multiplayer"),
]

multiplayer_button = [
    Button("Host", (WIDTH // 2, HEIGHT // 2 - 40), "host"),
    Button("Join", (WIDTH // 2, HEIGHT // 2 + 40), "join"),
]

host_port_field = TextField("Port", (WIDTH // 2, HEIGHT // 2 - 20), "5555")
join_ip_field = TextField("Host IP", (WIDTH // 2, HEIGHT // 2 - 80), "", 15, "0123456789.")
join_port_field = TextField("Port", (WIDTH // 2, HEIGHT // 2 + 20), "5555")
host_confirm = Button("Start hosting", (WIDTH // 2, HEIGHT // 2 + 100), "confirm_host")
join_confirm = Button("Connect", (WIDTH // 2, HEIGHT // 2 + 120), "confirm_join")

conn = None
is_host = False
status_text = ""
error_text = ""

def parse_port(text):
    try:
        port = int(text)
    except ValueError:
        return None
    return port if 1024 <= port <= 65535 else None

def close_connection():
    global conn
    if conn is not None:
        conn.close()
        conn = None

def start_multiplayer(seed):
    global running, state
    skin = all_skins[skin_names[selected_skin_index]]
    result = game_loop.run(screen, skin, keybinds, conn=conn, seed=seed)
    pygame.event.clear()
    close_connection()
    state = "menu"
    if result == "quit":
        running = False

def start_host():
    global conn, is_host, state, status_text, error_text
    is_host = True
    port = parse_port(host_port_field.text)
    if port is None:
        error_text = "Incorrect port"
        return
    try:
        conn = multiplayer.Connection.host(port)
    except OSError:
        error_text = "Could not open port"
        return
    try:
        ip = multiplayer.get_ip()
    except OSError:
        ip = "unknown IP"
    error_text = ""
    status_text = f"Waiting for opponent ... ({ip}:{port})"
    state = "lobby"

def start_join():
    global conn, is_host, state, status_text, error_text
    is_host = False
    port = parse_port(join_port_field.text)
    if port is None or not join_ip_field.text:
        error_text = "Enter an IP and a port"
        return
    conn = multiplayer.Connection.join(join_ip_field.text, port)
    error_text = ""
    status_text = f"Connecting to {join_ip_field.text}:{port}..."
    state = "lobby"

def draw_screen(title, buttons=(), fields=()):
    screen.fill(BG)
    msg = text_font.render(title, True, WHITE)
    screen.blit(msg, msg.get_rect(center = (WIDTH // 2, HEIGHT // 2 - 275)))
    for f in fields:
        f.draw(screen)
    for b in buttons:
        b.draw(screen)
    if error_text:
        err = key_font.render(error_text, True, (255, 120, 120))
        screen.blit(err, err.get_rect(center = (WIDTH // 2, HEIGHT // 2 + 190)))

def draw_lobby():
    screen.fill(BG)
    text = "Connected!" if conn and conn.status == "connected" else status_text
    msg = text_font.render(text, True, WHITE)
    screen.blit(msg, msg.get_rect(center = (WIDTH // 2, HEIGHT // 2)))
    hint = key_font.render("ESC to cancel", True, WHITE)
    screen.blit(hint, hint.get_rect(center = (WIDTH // 2, HEIGHT // 2 + 50)))

volume = game_loop.SOUND_VOLUME
muted = False
dragging_volume = False

SLIDER_RECT = pygame.Rect(0, 0, 300, 10)
SLIDER_RECT.center = (WIDTH // 2, HEIGHT // 2 - 20)
SLIDER_HIT = SLIDER_RECT.inflate(30, 40)

SOUND_FONT = pygame.font.Font(game_loop.FONT_PATH, 40)

mute_button = Button("Mute", (WIDTH // 2, HEIGHT // 2 + 60), "mute")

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


def draw_play_menu(text):
    screen.fill(BG)
    msg = text_font.render(text, True, WHITE)
    screen.blit(msg, msg.get_rect(center = (WIDTH // 2, HEIGHT // 2 - 275)))
    for b in play_button:
        b.draw(screen)

# ================================================================ settings

def draw_settings(text):
    screen.fill(BG)
    msg = text_font.render(text, True, WHITE)
    screen.blit(msg, msg.get_rect(center = (WIDTH // 2, HEIGHT // 2 - 275)))
    for b in settings_button:
        b.draw(screen)
    

# ================================================================ keybinds

def rebind(keybinds, action, new_key):
    conflict = None 
    for other, key in keybinds.items():
        if key == new_key and other != action:
            keybinds[other] = None
            conflict = other
    keybinds[action] = new_key
    return conflict


def reset_rect():
    rect = pygame.Rect(0, 0, 100, 50)
    rect.center = (WIDTH // 2 - 70, HEIGHT - 50)
    return rect

def save_rect():
    rect = pygame.Rect(0, 0, 100, 50)
    rect.center = (WIDTH // 2 + 70, HEIGHT - 50)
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
    if selected:
        text = "..."
    elif key is None:
        text = "NONE"
    else:
        text = "..." if selected else pygame.key.name(key).upper()
    key_label = key_font.render(text, True, WHITE)
    screen.blit(key_label, key_label.get_rect(center = rect.center))


def draw_keybinds_menu(text):
    screen.fill(BG)
    msg = text_font.render(text, True, WHITE)
    screen.blit(msg, msg.get_rect(center = (WIDTH // 2, HEIGHT // 2 - 275)))

    for index, action in enumerate(REBINDABLE, start = 1):
        draw_keybind(action, index, keybinds[action], action == waiting_for)

    now = pygame.time.get_ticks()
    if warning_text and now < warning_until:
        warning = text_font.render(warning_text, True, (255, 120, 120))
        screen.blit(warning, warning.get_rect(center = (WIDTH // 2, HEIGHT // 2)))

    r = reset_rect()
    pygame.draw.rect(screen, BG_DARK, r, border_radius=8)
    label = text_font.render("Reset", True, WHITE)
    screen.blit(label, label.get_rect(center = r.center))

    s = save_rect()
    dirty = keybinds != saved_keybinds
    hovered = s.collidepoint(canvas_pos(pygame.mouse.get_pos()))
    if dirty:
        color = (120, 135, 190) if hovered else (90, 105, 160)
        text_color = WHITE
    else:
        color = (30, 35, 58)
        text_color = (100, 105, 130)
    pygame.draw.rect(screen, color, s, border_radius=8)
    label = text_font.render("Save", True, text_color)
    screen.blit(label, label.get_rect(center = s.center))

    if now < saved_until:
        saved = text_font.render("Saved", True, WHITE)
        box = saved.get_rect(center = (WIDTH // 2, HEIGHT // 2)).inflate(40, 24)
        pygame.draw.rect(screen, BG_DARK, box, border_radius=10)
        pygame.draw.rect(screen, WHITE, box, 2, border_radius=10)
        screen.blit(saved, saved.get_rect(center = box.center))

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


# ================================================================ sound

def apply_volume():
    game_loop.SOUND_VOLUME = 0 if muted else volume

def set_volume_from_x(x):
    global volume, muted
    volume = (x - SLIDER_RECT.left) / SLIDER_RECT.width
    volume = max(0.0, min(1.0, volume))
    muted = False
    apply_volume()

def draw_sounds_menu(text):
    screen.fill(BG)
    msg = text_font.render(text + " (ESC to go back)", True, WHITE)
    screen.blit(msg, msg.get_rect(center = (WIDTH // 2, HEIGHT // 2 - 275)))

    shown = 0 if muted else volume
    label = SOUND_FONT.render(f"Volume: {round(shown * 100)}%", True, WHITE)
    screen.blit(label, label.get_rect(center = (WIDTH // 2, SLIDER_RECT.top - 50)))

    fill_color = (110, 110, 130) if muted else (90, 105, 160)
    pygame.draw.rect(screen, BG_DARK, SLIDER_RECT, border_radius=5)
    filled = SLIDER_RECT.copy()
    filled.width = int(SLIDER_RECT.width * shown)
    pygame.draw.rect(screen, fill_color, filled, border_radius=5)
    knob_x = SLIDER_RECT.left + int(SLIDER_RECT.width * shown)
    pygame.draw.circle(screen, WHITE, (knob_x, SLIDER_RECT.centery), 14)

    mute_button.text = "Unmute" if muted else "Mute"
    mute_button.draw(screen)

def start_game():
    global running
    skin = all_skins[skin_names[selected_skin_index]]
    result = game_loop.run(screen, skin, keybinds)

    pygame.event.clear()
    if result == "quit":
        running = False

def save_all_settings():
    game_loop.save_settings({
        "keybinds": saved_keybinds,
        "skin": skin_names[selected_skin_index],
        "volume": volume,
        "muted": muted,
    })

saved = game_loop.load_settings()
saved_binds = saved.get("keybinds")
if isinstance(saved_binds, dict):
    for action in keybinds:
        if action in saved_binds:
            value = saved_binds.get(action)
            if value is None or isinstance(value, int):
                keybinds[action] = value
used = [k for k in keybinds.values() if k is not None]
if len(set(used)) != len(used):
    keybinds = dict(game_loop.DEFAULT_KEYBINDS)
saved_keybinds = dict(keybinds)

if saved.get("skin") in skin_names:
    selected_skin_index = skin_names.index(saved["skin"])

if isinstance(saved.get("volume"), (int, float)):
    volume = max(0.0, min(1.0, float(saved["volume"])))
muted = saved.get("muted") is True
apply_volume() 

 
running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            close_connection()
            running = False

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if not (state == "keybinds" and waiting_for is not None):
                if state in ("skins", "keybinds", "sounds"):
                    save_all_settings()
                if state == "lobby":
                    close_connection()
                error_text = ""
                state = BACK_TO.get(state, state)
                continue

        if state == "menu":
            for b in button:
                if b.clicked(event):
                    if b.action == "quit":
                        running = False
                    else:
                        state = b.action
        
        elif state == "play":
            for b in play_button:
                if b.clicked(event):
                    if b.action == "solo":
                        start_game()
                        state = "menu"
                    else:
                        state = b.action

        elif state == "multiplayer":
            for b in multiplayer_button:
                if b.clicked(event):
                    error_text = ""
                    state = b.action

        elif state == "host":
            host_port_field.handle(event)
            if host_confirm.clicked(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN):
                start_host()

        elif state == "join":
            join_ip_field.handle(event)
            join_port_field.handle(event)
            if join_confirm.clicked(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN):
                start_join()

        elif state == "settings":
            for b in settings_button:
                if b.clicked(event):
                    state = b.action
                    waiting_for = None
                    warning_text = ""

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

        elif state == "keybinds":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = canvas_pos(event.pos)
                waiting_for = None
                warning_text = ""
                if reset_rect().collidepoint(pos):
                    reset_keybinds()
                elif save_rect().collidepoint(pos) and keybinds != saved_keybinds:
                    saved_keybinds = dict(keybinds)
                    save_all_settings()
                    saved_until = pygame.time.get_ticks() + 1500
                for index, action in enumerate(REBINDABLE, start = 1):
                    if keybind_rect(index).collidepoint(pos):
                        waiting_for = action
            elif event.type == pygame.KEYDOWN and waiting_for is not None:
                if event.key == pygame.K_ESCAPE:
                    waiting_for = None
                else:
                    conflict = rebind(keybinds, waiting_for, event.key)
                    if conflict:
                        key_name = pygame.key.name(event.key).upper()
                        old = conflict.replace("_", " ").capitalize()
                        warning_text = f"{key_name} taken from {old}"
                        warning_until = pygame.time.get_ticks() + 3000
                    else:
                        warning_until = 0
                    waiting_for = None

        elif state == "sounds":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = canvas_pos(event.pos)
                if SLIDER_HIT.collidepoint(pos):
                    dragging_volume = True
                    set_volume_from_x(pos[0])
                elif mute_button.clicked(event):
                    muted = not muted
                    apply_volume()
            elif event.type == pygame.MOUSEMOTION and dragging_volume:
                set_volume_from_x(canvas_pos(event.pos)[0])
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                dragging_volume = False

    if state == "lobby" and conn is not None:
        if conn.status == "failed":
            close_connection()
            error_text = "Could not connect to that host"
            state = "join"
        elif conn.status == "closed":
            close_connection()
            error_text = "Connection lost"
            state = "multiplayer"
        elif conn.status == "connected":
            if is_host:
                seed = random.getrandbits(32)
                conn.send({"type": "start", "seed": seed})
                start_multiplayer(seed)
            else:
                messages = conn.poll()
                for i, msg in enumerate(messages):
                    if msg.get("type") == "start":
                        for later in messages[i + 1:]:
                            conn.incoming.put(later)
                        start_multiplayer(msg["seed"])
                        break

    if state == "menu":
        draw_menu()
    elif state == "play":
        draw_screen("Play", play_button)
    elif state == "multiplayer":
        draw_screen("Multiplayer", multiplayer_button)
    elif state == "host":
        draw_screen("Host a game", [host_confirm], [host_port_field])
    elif state == "join":
        draw_screen("Join a game", [join_confirm], [join_ip_field, join_port_field])
    elif state == "lobby":
        draw_lobby()
    elif state == "settings":
        draw_settings("Settings")
    elif state == "skins":
        draw_skin_menu("Skins")
    elif state == "keybinds":
        draw_keybinds_menu("Keybinds")
    elif state == "sounds":
        draw_sounds_menu("Sounds")

    game_loop.present(screen, BG)
    clock.tick(60)

save_all_settings()
pygame.quit()
sys.exit()