"""game_loop.py - the pygame side of a single-player match.

Reads the keyboard, tells Game what the player did, and draws the result.
No game rules live here: Game decides what every move means.

Coordinates used by the logic: x = 1..10 (left to right), y = 1.. (bottom to top).
Rows y = 1..20 are visible; spawn rows above 20 are hidden.

Game must provide (besides what it already has):
    game.held_piece   -> None, or a Piece (or piece type string), e.g. "T_piece"
    game.can_hold     -> False once the player already held this turn
    game.next_pieces  -> list of upcoming Pieces (or type strings), at least NEXT_COUNT
    game.hold()       -> swap the current piece with the held one

Lock delay: Game.tick() locks a piece that cannot move down. This file only
calls tick() to lock once the piece has been resting for LOCK_DELAY_MS.
"""
import time
import pygame
import piece_logic
import os
from game import Game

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
NEXT_BOX = pygame.Rect(PANEL_X, BOARD_Y + 24, SIDE_W, NEXT_COUNT * SLOT_H)

WINDOW_SIZE = (PANEL_X + 190, BOARD_Y + BOARD_H + 30)
FPS = 60

# ---------------------------------------------------------------- timing (ms)
GRAVITY_MS = 800      # time between automatic downward steps
DAS_MS = 150          # delay before a held key starts repeating
ARR_MS = 50           # repeat interval for left/right
SOFT_DROP_MS = 40     # repeat interval while soft drop is held
LOCK_DELAY_MS = 500   # how long a resting piece can still be moved before it locks
MAX_LOCK_RESETS = 10  # moves/rotations that restart that timer, per piece

# ---------------------------------------------------------------- colors
BG = (18, 18, 24)
GRID_LINE = (40, 40, 52)
BOARD_BG = (10, 10, 14)
BORDER = (120, 120, 140)
TEXT = (230, 230, 240)
DIM_TEXT = (140, 140, 160)
BLOCK_COLORS = {            # names come from piece_logic.colors
    "yellow": (240, 220, 0),
    "light_blue": (0, 200, 240),
    "purple": (160, 40, 220),
    "orange": (240, 140, 0),
    "blue": (40, 60, 240),
    "green": (40, 210, 60),
    "red": (230, 40, 40),
}
FALLBACK_COLOR = (150, 150, 150)

# ---------------------------------------------------------------- keybinds
# action -> pygame key. The settings screen can pass its own dict to run().
DEFAULT_KEYBINDS = {
    "left": pygame.K_LEFT,
    "right": pygame.K_RIGHT,
    "soft_drop": pygame.K_DOWN,
    "rotate": pygame.K_UP,
    "hard_drop": pygame.K_SPACE,
    "hold": pygame.K_c,
    "pause": pygame.K_p,
    "restart": pygame.K_r,
    "menu": pygame.K_ESCAPE,
}
REPEAT_INTERVALS = {"left": ARR_MS, "right": ARR_MS, "soft_drop": SOFT_DROP_MS}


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
    """True if the current piece cannot move down (floor or a locked block)."""
    return not game.board.is_valid([(x, y - 1) for x, y in piece_cells(game)])


def apply_action(game, action):
    """Translate a player action into calls on Game."""
    if action == "left":
        game.move_left()
    elif action == "right":
        game.move_right()
    elif action == "soft_drop":
        # soft drop never locks a resting piece; only the lock delay
        # or a hard drop does
        if not is_grounded(game):
            game.move_down()
    elif action == "rotate":
        game.rotate()
    elif action == "hold":
        game.hold()
    elif action == "hard_drop":
        # tick() returns None while the piece keeps falling and a line count
        # (an int) once it locks, so this stops right after the lock.
        game.hard_drop()


def ghost_cells(game):
    """Where the current piece would land. Does not modify the game."""
    cells = piece_cells(game)
    while game.board.is_valid([(x, y - 1) for x, y in cells]):
        cells = [(x, y - 1) for x, y in cells]
    return cells


# ================================================================ lock delay
class LockDelay:
    """Timer for a piece that is resting on the floor or on the stack.

    The piece can still be moved or rotated while the timer runs. Each
    successful move restarts it, up to MAX_LOCK_RESETS times per piece, so
    a player cannot stall forever.
    """

    def __init__(self, game):
        self.new_piece(game.piece)

    def new_piece(self, piece):
        self.piece = piece
        self.timer = 0
        self.resets = 0

    def update(self, game, dt):
        """Call once per frame. Returns True when the piece should lock now."""
        if game.piece is not self.piece:      # locked, held, or restarted
            self.new_piece(game.piece)
        if not is_grounded(game):
            self.timer = 0
            return False
        self.timer += dt
        return self.timer >= LOCK_DELAY_MS

    def moved(self):
        """Call after a successful move or rotation of a resting piece."""
        if self.resets < MAX_LOCK_RESETS:
            self.timer = 0
            self.resets += 1


def perform(game, lock, action):
    """apply_action plus the lock-delay rules."""
    if action in ("left", "right", "rotate"):
        was_resting = is_grounded(game)
        before = piece_cells(game)
        apply_action(game, action)
        if was_resting and piece_cells(game) != before:
            lock.moved()
    else:
        apply_action(game, action)


# ================================================================ drawing
def paint_cell(screen, rect, color_name, dim=False):
    """One colored block, used by the board and by the previews."""
    base = color_of(color_name)
    if dim:
        base = tuple(c // 3 for c in base)
    pygame.draw.rect(screen, base, rect)


def draw_block(screen, x, y, color_name):
    if not is_visible(x, y):
        return
    paint_cell(screen, cell_rect(x, y), color_name)


def draw_ghost(screen, x, y, color_name):
    if not is_visible(x, y):
        return
    rect = cell_rect(x, y).inflate(-4, -4)
    pygame.draw.rect(screen, color_of(color_name), rect, 2)


def draw_preview_piece(screen, piece_type, area, dim=False):
    """Draw a piece type centered inside `area` (a pygame.Rect)."""
    piece_type = getattr(piece_type, "type", piece_type)   # accept a Piece or a type string
    cells = piece_logic.initial_positions[piece_type]
    xs = [x for x, _ in cells]
    ys = [y for _, y in cells]
    min_x, max_y = min(xs), max(ys)
    width = (max(xs) - min_x + 1) * PREVIEW_CELL
    height = (max_y - min(ys) + 1) * PREVIEW_CELL
    left = area.centerx - width // 2
    top = area.centery - height // 2
    color_name = piece_logic.colors[piece_type]
    for x, y in cells:
        rect = pygame.Rect(
            left + (x - min_x) * PREVIEW_CELL,
            top + (max_y - y) * PREVIEW_CELL,
            PREVIEW_CELL,
            PREVIEW_CELL,
        )
        paint_cell(screen, rect, color_name, dim)


def draw_box(screen, rect):
    pygame.draw.rect(screen, BOARD_BG, rect)
    pygame.draw.rect(screen, BORDER, rect.inflate(4, 4), 2)


def draw_board(screen, game):
    board_rect = pygame.Rect(BOARD_X, BOARD_Y, BOARD_W, BOARD_H)
    pygame.draw.rect(screen, BOARD_BG, board_rect)

    # grid lines
    for i in range(1, COLS):
        px = BOARD_X + i * CELL
        pygame.draw.line(screen, GRID_LINE, (px, BOARD_Y), (px, BOARD_Y + BOARD_H))
    for j in range(1, VISIBLE_ROWS):
        py = BOARD_Y + j * CELL
        pygame.draw.line(screen, GRID_LINE, (BOARD_X, py), (BOARD_X + BOARD_W, py))

    # locked blocks
    for (x, y, color) in game.board.occupied_cells:
        draw_block(screen, x, y, color)

    # current piece (+ ghost). After game over the new piece overlaps the
    # stack, so it is not drawn.
    if not game.game_over:
        piece_color = game.piece.blocks[0].color
        for x, y in ghost_cells(game):
            draw_ghost(screen, x, y, piece_color)
        for b in game.piece.blocks:
            draw_block(screen, b.x, b.y, b.color)

    pygame.draw.rect(screen, BORDER, board_rect.inflate(4, 4), 2)


def draw_hold(screen, game, fonts):
    _, small = fonts
    screen.blit(small.render("HOLD", True, DIM_TEXT), (LEFT_X, BOARD_Y))
    draw_box(screen, HOLD_BOX)
    if game.held_piece is not None:
        # dimmed while the player cannot swap again this turn
        draw_preview_piece(screen, game.held_piece, HOLD_BOX, dim=not game.can_hold)


def draw_next(screen, game, fonts):
    _, small = fonts
    screen.blit(small.render("NEXT", True, DIM_TEXT), (PANEL_X, BOARD_Y))
    draw_box(screen, NEXT_BOX)
    for i, piece_type in enumerate(game.next_pieces[:NEXT_COUNT]):
        slot = pygame.Rect(NEXT_BOX.x, NEXT_BOX.y + i * SLOT_H, NEXT_BOX.w, SLOT_H)
        draw_preview_piece(screen, piece_type, slot)


def draw_panel(screen, game, fonts):
    big, small = fonts

    # score, under the hold box
    y = HOLD_BOX.bottom + 30
    screen.blit(small.render("SCORE", True, DIM_TEXT), (LEFT_X, y))
    screen.blit(big.render(str(game.score), True, TEXT), (LEFT_X, y + 24))

    # controls, under the next box
    y = NEXT_BOX.bottom + 30
    screen.blit(small.render("CONTROLS", True, DIM_TEXT), (PANEL_X, y))
    lines = [
        "Left/Right  move",
        "Up          rotate",
        "Down        soft drop",
        "Space       hard drop",
        "C           hold",
        "P  pause    R  restart",
        "Esc  menu",
    ]
    for i, line in enumerate(lines):
        screen.blit(small.render(line, True, TEXT), (PANEL_X, y + 26 + i * 22))


def draw_overlay(screen, title, subtitle, fonts):
    big, small = fonts
    shade = pygame.Surface((BOARD_W, BOARD_H), pygame.SRCALPHA)
    shade.fill((0, 0, 0, 170))
    screen.blit(shade, (BOARD_X, BOARD_Y))
    cx = BOARD_X + BOARD_W // 2
    cy = BOARD_Y + BOARD_H // 2
    t = big.render(title, True, TEXT)
    s = small.render(subtitle, True, DIM_TEXT)
    screen.blit(t, t.get_rect(center=(cx, cy - 15)))
    screen.blit(s, s.get_rect(center=(cx, cy + 20)))


# ================================================================ main loop
def run(screen, keybinds=None):
    """Run one single-player match.

    Returns "menu" when the player leaves the match, or "quit" when the
    window is closed, so home.py knows what to do next.
    """
    keybinds = keybinds or DEFAULT_KEYBINDS
    key_to_action = {key: action for action, key in keybinds.items()}

    clock = pygame.time.Clock()
    fonts = (pygame.font.Font(None, 48), pygame.font.Font(None, 26))

    game = Game()
    lock = LockDelay(game)
    paused = False
    printed_score = False
    gravity_timer = 0
    held = {}  # action -> time (ms) of its next auto-repeat

    while True:
        dt = clock.tick(FPS)
        now = pygame.time.get_ticks()

        # ---------------------------------------------------------- input
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"

            if event.type == pygame.KEYDOWN:
                action = key_to_action.get(event.key)
                if action == "menu":
                    return "menu"
                if action == "restart":
                    game, paused, printed_score, gravity_timer, held = Game(), False, False, 0, {}
                elif action == "pause":
                    if not game.game_over:
                        paused = not paused
                        held.clear()
                elif action and not paused and not game.game_over:
                    perform(game, lock, action)
                    if action in REPEAT_INTERVALS:
                        held[action] = now + DAS_MS

            elif event.type == pygame.KEYUP:
                held.pop(key_to_action.get(event.key), None)

        # --------------------------------------------------------- update
        if not paused and not game.game_over:
            for action, next_fire in list(held.items()):
                if now >= next_fire and not game.game_over:
                    perform(game, lock, action)
                    held[action] = now + REPEAT_INTERVALS[action]

            # gravity: only moves a piece that is still falling
            gravity_timer += dt
            if gravity_timer >= GRAVITY_MS:
                gravity_timer = 0
                if not is_grounded(game):
                    game.tick()

            # lock delay: a resting piece locks once its timer runs out
            if not game.game_over and lock.update(game, dt):
                game.tick()      # tick() locks a piece that cannot move down

        # ----------------------------------------------------------- draw
        screen.fill(BG)
        draw_board(screen, game)
        draw_hold(screen, game, fonts)
        draw_next(screen, game, fonts)
        draw_panel(screen, game, fonts)
        if paused:
            draw_overlay(screen, "PAUSED", "press P to resume", fonts)
        elif game.game_over:
            draw_overlay(screen, "GAME OVER", "R restart  |  Esc menu", fonts)
            if printed_score == False:
                print(game.score)
                fd = os.open("highscore.txt", os.O_RDWR | os.O_CREAT)
                highscore_n = os.read(fd, 50).decode()
                if highscore_n:
                    highscore = int(highscore_n)
                if game.score > highscore:
                    os.lseek(fd, 0, os.SEEK_SET)
                    os.write(fd, str.encode(str(game.score)))
                printed_score = True
                os.close(fd)
        pygame.display.flip()


# Lets you test the game without home.py:  python game_loop.py
if __name__ == "__main__":
    pygame.init()
    pygame.display.set_caption("Tetris")
    window = pygame.display.set_mode(WINDOW_SIZE)
    run(window)
    pygame.quit()