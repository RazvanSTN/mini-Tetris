
"""game_loop.py - the pygame side of a single-player match.

Reads the keyboard, tells Game what the player did, and draws the result.
No game rules live here: Game decides what every move means.
"""

import time
import pygame
import piece_logic
import os
import json
from game import Game
from board import GARBAGE_COLOR
from functools import lru_cache


# ---------------------------------------------------------------- layout

CELL = 30
COLS = 10
VISIBLE_ROWS = 20
PREVIEW_CELL = 18
NEXT_COUNT = 4

SIDE_W = 120
LEFT_X = 30

BOARD_X, BOARD_Y = LEFT_X + SIDE_W + 30, 30
BOARD_W, BOARD_H = COLS * CELL, VISIBLE_ROWS * CELL
PANEL_X = BOARD_X + BOARD_W + 30

HOLD_BOX = pygame.Rect(LEFT_X, BOARD_Y + 24, SIDE_W, 4 * PREVIEW_CELL + 24)

SLOT_H = 4 * PREVIEW_CELL + 4

NEXT_BOX = pygame.Rect(
    PANEL_X, BOARD_Y + 24, SIDE_W, NEXT_COUNT * SLOT_H
)

WINDOW_SIZE = (PANEL_X + 190, BOARD_Y + BOARD_H + 30)

OPP_CELL = 24
OPP_X = WINDOW_SIZE[0]
OPP_BOX = pygame.Rect(OPP_X, BOARD_Y + 24, COLS * OPP_CELL, VISIBLE_ROWS * OPP_CELL)
MP_WINDOW_SIZE = (OPP_X + COLS * OPP_CELL + 40, WINDOW_SIZE[1])

STATE_INTERVAL_MS = 50

FPS = 60
SCALE_TO_FIT = True


# ---------------------------------------------------------------- timing

PIECES_PER_LEVEL = 10
START_FALL_INTERVAL = 600
MIN_FALL_INTERVAL = 10
SPEED_INCREASE = 60
DAS_MS = 150
ARR_MS = 50
SOFT_DROP_MS = 40
LOCK_DELAY_MS = 500
MAX_LOCK_RESETS = 10


# ---------------------------------------------------------------- colors

BG = (18, 18, 24)
GRID_LINE = (40, 40, 52)
BOARD_BG = (10, 10, 14)
BORDER = (120, 120, 140)
TEXT = (230, 230, 240)
DIM_TEXT = (140, 140, 160)

BLOCK_COLORS = {
    "yellow": (240, 220, 0),
    "light_blue": (0, 200, 240),
    "purple": (160, 40, 220),
    "orange": (240, 140, 0),
    "blue": (40, 60, 240),
    "green": (40, 210, 60),
    "red": (230, 40, 40),
}

FALLBACK_COLOR = (150, 150, 150)

# ---------------------------------------------------------------- sounds

SOUND_FILES = {
    "hard_drop": "hard_drop.wav",
    "lock": "place_piece.wav",
    "tetris": "tetris.wav",
    "rotate": "rotate.wav",
}
SOUND_VOLUME = 0.1

# ---------------------------------------------------------------- skins

SKINS_DIR = os.path.join(os.path.dirname(__file__), "Skins")

REQUIRED_PIECES = {"I", "J", "L", "O", "S", "T", "Z"}


# ---------------------------------------------------------------- fonts

FONT_PATH = os.path.join(os.path.dirname(__file__), "Fonts", "Roboto-Regular.ttf")


# ---------------------------------------------------------------- settings

HIGHSCORE_FILE = os.path.join(os.path.dirname(__file__), "highscore.txt")
SETTINGS_FILE= os.path.join(os.path.dirname(__file__), "settings.txt")


# ---------------------------------------------------------------- keybinds

DEFAULT_KEYBINDS = {
    "left": pygame.K_LEFT,
    "right": pygame.K_RIGHT,
    "soft_drop": pygame.K_DOWN,
    "rotate": pygame.K_UP,
    "rotate_reverse": pygame.K_z,
    "hard_drop": pygame.K_SPACE,
    "hold": pygame.K_c,
    "pause": pygame.K_ESCAPE,
}

REPEAT_INTERVALS = {
    "left": ARR_MS,
    "right": ARR_MS,
    "soft_drop": SOFT_DROP_MS,
}

highscore = 0

# ================================================================ helpers

def color_of(name):
    return BLOCK_COLORS.get(name, FALLBACK_COLOR)


def cell_rect(x, y):
    """Screen rectangle of the board cell (x, y)."""

    return pygame.Rect(
        BOARD_X + (x - 1) * CELL,
        BOARD_Y + (VISIBLE_ROWS - y) * CELL,
        CELL,
        CELL,
    )


def is_visible(x, y):
    return 1 <= x <= COLS and 1 <= y <= VISIBLE_ROWS


def piece_cells(game):
    return [(b.x, b.y) for b in game.piece.blocks]


def is_grounded(game):
    """True if the current piece cannot move down."""

    return not game.board.is_valid(
        [(x, y - 1) for x, y in piece_cells(game)]
    )


def apply_action(game, action):
    if action == "left":
        game.move_left()

    elif action == "right":
        game.move_right()

    elif action == "soft_drop":
        if not is_grounded(game):
            game.move_down()

    elif action == "rotate":
        game.rotate()
        
    elif action == "rotate_reverse":
        game.rotate_reverse()

    elif action == "hold":
        game.hold()

    elif action == "hard_drop":
        while True:
            _, locked = game.move_down()

            if locked:
                break


def ghost_cells(game):
    cells = piece_cells(game)

    while game.board.is_valid([(x, y - 1) for x, y in cells]):
        cells = [(x, y - 1) for x, y in cells]

    return cells

def snapshot(game):
    cells = [[x, y, c] for x, y, c in game.board.occupied_cells]
    if not game.game_over:
        cells += [[b.x, b.y, b.color] for b in game.piece.blocks]
    return {"type": "state", "cells": cells, "score": game.score}

def menu_options(is_multiplayer, game_over, result):
    if is_multiplayer:
        return ["HOME"] if result else ["RESUME", "HOME"]
    return ["RESTART", "HOME"] if game_over else ["RESUME", "RESTART", "HOME"]

def draw_opponent(screen, opponent, fonts):
    _, small = fonts
    screen.blit(small.render("OPPONENT", True, DIM_TEXT), (OPP_X, BOARD_Y))
    pygame.draw.rect(screen, BOARD_BG, OPP_BOX)
    pygame.draw.rect(screen, BORDER, OPP_BOX.inflate(4, 4), 2)
    if opponent is None:
        return
    for x, y, color in opponent["cells"]:
        if not is_visible(x, y):
            continue
        color = tuple(color) if isinstance(color, list) else color
        rect = pygame.Rect(OPP_BOX.x + (x - 1) * OPP_CELL, OPP_BOX.y + (VISIBLE_ROWS - y) * OPP_CELL, OPP_CELL - 1, OPP_CELL - 1,)
        pygame.draw.rect(screen, color_of(color), rect)
    score = small.render(f"SCORE {opponent['score']}", True, TEXT)
    screen.blit(score, (OPP_X, OPP_BOX.bottom + 12))

def draw_garbage_meter(screen, pending):
    if pending > 0:
        h = min(pending, VISIBLE_ROWS) * CELL
        pygame.draw.rect(screen, (230, 40, 40), (BOARD_X - 14, BOARD_Y + BOARD_H - h, 8, h))

def load_sounds():
    sounds = {}
    if not pygame.mixer.get_init():
        return sounds
    for name, filename in SOUND_FILES.items():
        path = os.path.join(os.path.dirname(__file__), "Sounds", filename)
        try:
            sound = pygame.mixer.Sound(path)
        except (FileNotFoundError, pygame.error):
            print("Could not load sound:", path)
            continue
        sound.set_volume(SOUND_VOLUME)
        sounds[name] = sound
    return sounds

def play(sounds, name):
    if sounds and name in sounds:
        sounds[name].play()


# ================================================================ highscore

def load_highscore():
    highscore = 0
    fd = os.open(HIGHSCORE_FILE, os.O_RDWR | os.O_CREAT)
    try:
        highscore_n = os.read(fd, 50).decode()
        if highscore_n:
            highscore = int(highscore_n)
    except ValueError:        # the file has something that is not a number
        highscore = 0
    finally:
        os.close(fd)
    return highscore

def save_highscore(score):
    fd = os.open(HIGHSCORE_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
    try:
        os.write(fd, str(score).encode())
    finally:
        os.close(fd)

def update_highscore(score, current_highscore):
    if score > current_highscore:
        current_highscore = score
        save_highscore(current_highscore)
    return current_highscore


# ================================================================ settings
def load_settings():
    try:
        with open(SETTINGS_FILE) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}

def save_settings(settings):
    tmp = SETTINGS_FILE + ".tmp"
    try:
        with open(tmp, "w") as f:
            json.dump(settings, f, indent=2)
        os.replace(tmp, SETTINGS_FILE)
    except OSError:
        pass

# ================================================================ lock delay

class LockDelay:
    def __init__(self, game):
        self.new_piece(game.piece)

    def new_piece(self, piece):
        self.piece = piece
        self.timer = 0
        self.resets = 0

    def update(self, game, dt):
        if game.piece is not self.piece:
            self.new_piece(game.piece)

        if not is_grounded(game):
            self.timer = 0
            return False

        self.timer += dt
        return self.timer >= LOCK_DELAY_MS

    def moved(self):
        if self.resets < MAX_LOCK_RESETS:
            self.timer = 0
            self.resets += 1


def perform(game, lock, action, sounds=None):
    if action in ("left", "right", "rotate", "rotate_reverse"):
        was_resting = is_grounded(game)
        before = piece_cells(game)

        apply_action(game, action)

        moved = piece_cells(game) != before
        if moved and action in ("rotate", "rotate_reverse"):
            play(sounds, "rotate")
        if was_resting and piece_cells(game) != before:
            lock.moved()

    else:
        apply_action(game, action)


# ================================================================ announcer

class Announcer:
    def __init__(self, x, y, width):
        self.x = x
        self.y = y
        self.width = width

        self.font = pygame.font.Font(FONT_PATH, 28)

        self.messages = []

        self.status_messages = []

        self.duration = 1000
        self.fade_duration = 700

        self.colors = {
            "TETRIS": (0, 200, 240),
            "T-SPIN": (160, 40, 220),
            "B2B": (255, 215, 100),
            "COMBO": (220, 220, 240)
        }

    def add(self, announcements, now):
        for message in announcements:
            if message.startswith("T_SPIN"):
                _, spin_type = message.split("_SPIN", 1)

                first = self.font.render(
                    "T-SPIN", True, self.colors["T-SPIN"]
                )
                second = self.font.render(
                    spin_type, True, TEXT
                )

                surfaces = [first, second]
                
            else:
                surface = self.font.render(message, True, self.colors.get(message, TEXT))
                surfaces = [surface]
            self.messages.append({"surfaces": surfaces, "start": now})

        # Prevent excessive messages from accumulating
        self.messages = self.messages[-4:]

    def update_status(self, combo, b2b):
        self.status_messages.clear()

        if combo >= 2:
            message = f"COMBO x{combo}"
            color = self.colors["COMBO"]
            surface = self.font.render(message, True, color)
            self.status_messages.append(surface)

        if b2b >= 2:
            message = f"B2B x{b2b}"
            color = self.colors["B2B"]
            surface = self.font.render(message, True, color)
            self.status_messages.append(surface)

    def draw(self, screen, now):
        # Remove expired announcements
        self.messages = [
            message for message in self.messages
            if now - message["start"] < self.duration
        ]

        y_offset = 0

        for surface in self.status_messages:
            rect = surface.get_rect(centerx = self.x + self.width // 2, top = self.y + y_offset)
            screen.blit(surface, rect)
            y_offset += 32 #make constant?

        for message in self.messages:
            elapsed = now - message["start"]

            if elapsed > self.duration - self.fade_duration:                       
               alpha = int(
                   255 * (self.duration - elapsed) / self.fade_duration
               )
            else:
                alpha = 255

            for surface in message["surfaces"]:
                surface.set_alpha(alpha)
                rect = surface.get_rect(centerx = self.x + self.width // 2, top = self.y + y_offset)
                screen.blit(surface, rect)
                y_offset += 32

    def clear(self):
        self.messages.clear()
        self.status_messages.clear()


# ================================================================ announcement detection

def run_tracked(game, announcer, shake, now, action, piece_count, fall_interval, t_spin_possible=True, sounds=None, lock_sound="lock"):
    previous = {
        "piece": game.piece,
        "score": game.score,
        "combo": game.combo,
        "b2b": game.b2b,
        "t_spin": t_spin_possible and game.is_t_spin(),
        "occupied": len(game.board.occupied_cells)
    }

    action()
    
    if game.piece is previous["piece"]:
        return piece_count, fall_interval

    piece_count += 1

    if piece_count % PIECES_PER_LEVEL == 0:
        fall_interval = max(MIN_FALL_INTERVAL, fall_interval - SPEED_INCREASE)

    announcements = []

    lines_cleared = (previous["occupied"] + len(previous["piece"].blocks) - len(game.board.occupied_cells)) // COLS
    play(sounds, "tetris" if lines_cleared == 4 else lock_sound)

    # Tetris and T-spin
    if previous["t_spin"] and lines_cleared > 0:
        t_spin_names = {
            1: "T_SPIN SINGLE",
            2: "T_SPIN DOUBLE",
            3: "T_SPIN TRIPLE"
        }

        t_spin_type = t_spin_names.get(lines_cleared)

        if t_spin_type:
            announcements.append(t_spin_type)

    elif lines_cleared == 4:
        announcements.append("TETRIS")

    announcer.update_status(game.combo, game.b2b)

    if announcements:
        shake.start(now)

    announcer.add(announcements, now)

    return piece_count, fall_interval


# ================================================================ shake

class BoardShake:
    def __init__(self):
        self.start_time = None
        self.duration = 220
        self.strength = 6

    def start(self, now):
        self.start_time = now

    def get_offset(self, now):
        if self.start_time is None:
            return 0

        elapsed = now - self.start_time

        if elapsed >= self.duration:
            self.start_time = None
            return 0

        progress = elapsed / self.duration

        import math
        offset = math.sin(progress * math.pi * 2) * self.strength

        return round(offset)



# ================================================================ skins

def load_skins():
    skins = {}

    if not os.path.isdir(SKINS_DIR):
        raise FileNotFoundError(
            f"Could not find skins folder: {SKINS_DIR}"
        )

    for skin_folder in sorted(os.listdir(SKINS_DIR)):
        folder_path = os.path.join(SKINS_DIR, skin_folder)

        if not os.path.isdir(folder_path):
            continue

        skins[skin_folder] = {}

        for filename in os.listdir(folder_path):
            if filename.lower().endswith(".png"):
                piece_name = filename.split("_")[0].upper()

                image_path = os.path.join(folder_path, filename)

                image = pygame.image.load(image_path).convert_alpha()

                skins[skin_folder][piece_name] = image

        missing = REQUIRED_PIECES - set(skins[skin_folder])

        if missing:
            raise ValueError(
                f"Skin '{skin_folder}' is missing images for: "
                f"{', '.join(sorted(missing))}"
            )

    if not skins:
        raise ValueError(
            f"No skin folders found inside: {SKINS_DIR}"
        )

    return skins

@lru_cache(maxsize=None)
def scaled_image(image, size, dim=False):
    result = pygame.transform.scale(image, size)
    if dim:
        result.fill((85, 85, 85, 255), special_flags=pygame.BLEND_RGBA_MULT)
    return result


# ================================================================ drawing

def paint_cell(screen, rect, piece_type, skin, dim=False):

    # Convert "O_piece" into "O" to match the PNG filename.
    skin_key = piece_type.split("_")[0].upper()

    if skin_key not in skin:
        print("Missing skin image:", skin_key)
        return

    screen.blit(scaled_image(skin[skin_key], rect.size, dim), rect)

def draw_block(screen, x, y, color_name, skin):
    if not is_visible(x, y):
        return

    if color_name == GARBAGE_COLOR:
        piece_type = "garbage_skin"
    else:
        piece_type = next(
            (
                piece
                for piece, color in piece_logic.colors.items()
                if color == color_name
            ),
            None
        )

    if piece_type is None:
        print("Could not identify piece colour:", repr(color_name))
        return

    paint_cell(screen, cell_rect(x, y), piece_type, skin)


def draw_ghost(screen, x, y, color_name):
    if not is_visible(x, y):
        return

    rect = cell_rect(x, y).inflate(-4, -4)

    pygame.draw.rect(
        screen,
        (255, 255, 255),
        rect,
        2
    )


def draw_preview_piece(screen, piece_type, area, skin, dim=False):
    """Draw a piece type centered inside area."""

    piece_type = getattr(piece_type, "type", piece_type)

    cells = piece_logic.initial_positions[piece_type]

    xs = [x for x, _ in cells]
    ys = [y for _, y in cells]

    min_x = min(xs)
    max_y = max(ys)

    width = (max(xs) - min_x + 1) * PREVIEW_CELL
    height = (max(ys) - min(ys) + 1) * PREVIEW_CELL

    left = area.centerx - width // 2
    top = area.centery - height // 2

    for x, y in cells:
        rect = pygame.Rect(
            left + (x - min_x) * PREVIEW_CELL,
            top + (max_y - y) * PREVIEW_CELL,
            PREVIEW_CELL,
            PREVIEW_CELL,
        )

        paint_cell(
            screen,
            rect,
            piece_type,
            skin,
            dim
        )


def draw_box(screen, rect):
    pygame.draw.rect(screen, BOARD_BG, rect)
    pygame.draw.rect(screen, BORDER, rect.inflate(4, 4), 2)


def draw_board(screen, game, skin):
    board_rect = pygame.Rect(
        BOARD_X, BOARD_Y, BOARD_W, BOARD_H
    )

    pygame.draw.rect(screen, BOARD_BG, board_rect)

    for i in range(1, COLS):
        px = BOARD_X + i * CELL

        pygame.draw.line(
            screen,
            GRID_LINE,
            (px, BOARD_Y),
            (px, BOARD_Y + BOARD_H)
        )

    for j in range(1, VISIBLE_ROWS):
        py = BOARD_Y + j * CELL

        pygame.draw.line(
            screen,
            GRID_LINE,
            (BOARD_X, py),
            (BOARD_X + BOARD_W, py)
        )

    # Locked blocks.
    for (x, y, color) in game.board.occupied_cells:
        draw_block(screen, x, y, color, skin)

    # Current piece and ghost.
    if not game.game_over:
        piece_color = game.piece.blocks[0].color

        for x, y in ghost_cells(game):
            draw_ghost(screen, x, y, piece_color)

        for block in game.piece.blocks:
            draw_block(
                screen,
                block.x,
                block.y,
                block.color,
                skin
            )

    pygame.draw.rect(
        screen,
        BORDER,
        board_rect.inflate(4, 4),
        2
    )


def draw_hold(screen, game, fonts, skin):
    _, small = fonts

    screen.blit(
        small.render("HOLD", True, DIM_TEXT),
        (LEFT_X, BOARD_Y)
    )

    draw_box(screen, HOLD_BOX)

    if game.held_piece is not None:
        draw_preview_piece(
            screen,
            game.held_piece,
            HOLD_BOX,
            skin,
            dim=not game.can_hold
        )


def draw_next(screen, game, fonts, skin):
    _, small = fonts

    screen.blit(
        small.render("NEXT", True, DIM_TEXT),
        (PANEL_X, BOARD_Y)
    )

    draw_box(screen, NEXT_BOX)

    for i, piece_type in enumerate(game.next_pieces[:NEXT_COUNT]):
        slot = pygame.Rect(
            NEXT_BOX.x,
            NEXT_BOX.y + i * SLOT_H,
            NEXT_BOX.w,
            SLOT_H
        )

        draw_preview_piece(
            screen,
            piece_type,
            slot,
            skin
        )


def draw_panel(screen, game, fonts, highscore):
    big, small = fonts

    # Score.
    y = HOLD_BOX.bottom + 30

    screen.blit(
        small.render("SCORE", True, DIM_TEXT),
        (LEFT_X, y)
    )

    screen.blit(
        big.render(str(game.score), True, TEXT),
        (LEFT_X, y + 24)
    )

    # Highscore.
    y = HOLD_BOX.bottom + 95
    screen.blit(
        small.render("HIGHSCORE", True, DIM_TEXT),
        (LEFT_X, y)
    )

    screen.blit(
        big.render(str(highscore), True, TEXT),
        (LEFT_X, y + 24)
    )

    # Multipliers.
    

    # Controls.
    y = NEXT_BOX.bottom + 30

    screen.blit(
        small.render("CONTROLS", True, DIM_TEXT),
        (PANEL_X, y)
    )

    lines = [
        "Left/Right  move",
        "Up          rotate",
        "Z           rotate reverse",
        "Down        soft drop",
        "Space       hard drop",
        "C           hold",
        "Esc         pause menu",
    ]

    for i, line in enumerate(lines):
        screen.blit(
            small.render(line, True, TEXT),
            (PANEL_X, y + 26 + i * 22)
        )


def draw_overlay(screen, title, subtitle, fonts):
    big, small = fonts

    shade = pygame.Surface(
        (BOARD_W, BOARD_H),
        pygame.SRCALPHA
    )

    shade.fill((0, 0, 0, 170))

    screen.blit(shade, (BOARD_X, BOARD_Y))

    cx = BOARD_X + BOARD_W // 2
    cy = BOARD_Y + BOARD_H // 2

    title_surface = big.render(title, True, TEXT)
    subtitle_surface = small.render(subtitle, True, DIM_TEXT)

    screen.blit(
        title_surface,
        title_surface.get_rect(center=(cx, cy - 15))
    )

    screen.blit(
        subtitle_surface,
        subtitle_surface.get_rect(center=(cx, cy + 20))
    )

def draw_pause_menu(screen, fonts, selected, options, title):
    big, small = fonts

    shade = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
    shade.fill((0,0,0,190))
    screen.blit(shade, (0,0))

    cx = BOARD_X + BOARD_W // 2
    cy = BOARD_Y + BOARD_H // 2

    title_surface = big.render(title, True, TEXT)
    screen.blit(title_surface, title_surface.get_rect(center = (cx, cy - 100)))

    #options = ["RESTART", "HOME"] if game_over else ["RESUME", "RESTART", "HOME"]

    for i, option in enumerate(options):
        color = (255, 215, 100) if i == selected else TEXT
        prefix = "> " if i == selected else " "
        surface = small.render(prefix + option, True, color)
        screen.blit(surface, surface.get_rect(center = (cx, cy - 30 + i * 45)))

    hint = small.render("UP/DOWN to select | ENTER to confirm", True, DIM_TEXT)
    screen.blit(hint, hint.get_rect(center = (cx, cy + 120)))

# ================================================================ presenting

def canvas_transform(canvas_size):
    screen = pygame.display.get_surface()
    sw, sh = screen.get_size()
    cw, ch = canvas_size
    scale = min(sw / cw, sh / ch) if SCALE_TO_FIT else 1
    return scale, (sw - cw * scale) / 2,  (sh - ch * scale) / 2

def window_to_canvas(pos, canvas_size):
    scale, ox, oy = canvas_transform(canvas_size)
    return ((pos[0] - ox) / scale, (pos[1] - oy) / scale)

def present(canvas, bg=BG):
    screen = pygame.display.get_surface()
    screen.fill(bg)

    scale, ox, oy = canvas_transform(canvas.get_size())
    image = canvas
    if SCALE_TO_FIT:
        size = (int(canvas.get_width() * scale), int(canvas.get_height() * scale))
        image = pygame.transform.smoothscale(canvas, size)

    screen.blit(image, (round(ox), round(oy)))
    pygame.display.flip()


# ================================================================ main loop

def reset_game(seed = None):
    game = Game(seed)
    lock = LockDelay(game)
    return game, lock


def run(screen, skin = None, keybinds=None, conn=None, seed=None):
    is_multiplayer = conn is not None
    keybinds = keybinds or DEFAULT_KEYBINDS
    key_to_action = {
        key: action
        for action, key in keybinds.items()
    }

    clock = pygame.time.Clock()

    fonts = (
        pygame.font.Font(FONT_PATH, 38),
        pygame.font.Font(FONT_PATH, 20)
    )

    sounds = load_sounds()
                
    # Load skins after the display has been initialized.
    selected_skin = skin if skin is not None else next(iter(load_skins().values()))

    canvas = pygame.Surface(MP_WINDOW_SIZE if is_multiplayer else WINDOW_SIZE)

    game, lock = reset_game(seed)
    announcer = Announcer(LEFT_X, HOLD_BOX.bottom + 170, SIDE_W)
    shake = BoardShake()

    piece_count = 0
    fall_interval = START_FALL_INTERVAL

    announcer.clear()
    shake.start_time = None

    paused = False
    menu_selected = 0
    printed_score = False
    gravity_timer = 0
    held = {}
    highscore = load_highscore()

    opponent = None
    result = None
    last_sent = 0
    last_cells = None
    
    while True:
        dt = clock.tick(FPS)
        now = pygame.time.get_ticks()

        # ---------------------------------------------------------- input

        for event in pygame.event.get():

            if event.type == pygame.QUIT:
                if not is_multiplayer:
                    highscore = update_highscore(game.score, highscore)
                return "quit"

            if event.type == pygame.KEYDOWN:

                if paused or game.game_over or result:
                    options = menu_options(is_multiplayer, game.game_over, result)
                    
                    if event.key == pygame.K_UP:
                        menu_selected = (menu_selected - 1) % len(options)
                    elif event.key == pygame.K_DOWN:
                        menu_selected = (menu_selected + 1) % len(options)
                    elif event.key == pygame.K_RETURN:
                        choice = options[menu_selected]

                        if choice == "RESUME":
                            paused = False

                        elif choice == "RESTART":
                            highscore = update_highscore(game.score, highscore)
                            game, lock = reset_game()
                            paused = False
                            menu_selected = 0
                            gravity_timer = 0
                            held.clear()
                            piece_count = 0
                            fall_interval = START_FALL_INTERVAL
                            printed_score = False
                            announcer.clear()
                            shake.start_time = None

                        elif choice == "HOME":
                            if is_multiplayer:
                                if not result:
                                    conn.send({"type": "game_over"})
                            else:
                                highscore = update_highscore(game.score, highscore)
                            return "menu"
 
                    elif event.key == pygame.K_ESCAPE and "RESUME" in options:
                        paused = False
                else:
                    action = key_to_action.get(event.key)

                    if action == "pause":
                        paused = not paused
                        menu_selected = 0
                        held.clear()

                    elif action:
                        if action == "hard_drop":
                            was_grounded = is_grounded(game)
                            piece_count, fall_interval = run_tracked(game, announcer, shake, now, lambda: perform(game, lock, action), piece_count, fall_interval, t_spin_possible=was_grounded, sounds=sounds, lock_sound="hard_drop",)
                        else:
                            perform(game, lock, action, sounds)

                        if action in REPEAT_INTERVALS:
                            held[action] = now + DAS_MS

            elif event.type == pygame.KEYUP:
                held.pop(key_to_action.get(event.key), None)

        # --------------------------------------------------------- network

        if is_multiplayer:
          for msg in conn.poll():
              kind = msg.get("type")
              if kind == "state":
                  opponent = msg
              elif kind == "garbage":
                  game.receive_garbage(msg["lines"])
              elif kind in ("game_over", "disconnected") and not result:
                  result = "win"
                  menu_selected = 0
                  held.clear() 

        # --------------------------------------------------------- update

        if not result and not game.game_over and (is_multiplayer or not paused):
            for action, next_fire in list(held.items()):
                if now >= next_fire and not game.game_over:
                    perform(game, lock, action, sounds)
                    held[action] = now + REPEAT_INTERVALS[action]

            # Gravity.
            gravity_timer += dt
            if gravity_timer >= fall_interval:
                gravity_timer = 0
                if not is_grounded(game):
                    game.tick()

            # Lock delay.
            if not game.game_over and lock.update(game, dt):
                piece_count, fall_interval = run_tracked(game, announcer, shake, now, lambda: game.tick(), piece_count, fall_interval, sounds=sounds,)

        if is_multiplayer:
            if game.garbage_out > 0:
                conn.send({"type": "garbage", "lines": game.garbage_out})
                game.garbage_out = 0

            if game.game_over and not result:
                result = "lose"
                menu_selected = 0
                conn.send({"type": "game_over"})

            if not result and now - last_sent >= STATE_INTERVAL_MS:
                last_sent = now
                snap = snapshot(game)
                if snap["cells"] != last_cells:
                    conn.send(snap)
                    last_cells = snap["cells"]


        # ----------------------------------------------------------- draw

        canvas.fill(BG)

        shake_offset = shake.get_offset(now)
        board_layer = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
        draw_board(board_layer, game, selected_skin)
        canvas.blit(board_layer, (0, shake_offset))

        draw_hold(canvas, game, fonts, selected_skin)
        draw_next(canvas, game, fonts, selected_skin)
        draw_panel(canvas, game, fonts, highscore)
        announcer.draw(canvas, now)

        if is_multiplayer:
            draw_opponent(canvas, opponent, fonts)
            draw_garbage_meter(canvas, game.pending_garbage)

        options = menu_options(is_multiplayer, game.game_over, result)
        if result:
            draw_pause_menu(canvas, fonts, menu_selected, options, "YOU WIN" if result == "win" else "YOU LOSE")

        elif paused:
            draw_pause_menu(canvas, fonts, menu_selected, options, "PAUSED")

        elif game.game_over:
            if printed_score == False:
                highscore = update_highscore(game.score, highscore)
                printed_score = True
            draw_pause_menu(canvas, fonts, menu_selected, options, "GAME OVER")

        present(canvas)


# ================================================================ standalone test

if __name__ == "__main__":

    pygame.init()
    pygame.mixer.init()

    pygame.display.set_caption("Tetris")

    window = pygame.display.set_mode(WINDOW_SIZE)

    try:
        run(window)
    finally:
        pygame.quit()
