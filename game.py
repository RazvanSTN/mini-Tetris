import math

import piece_logic
import board
import random

SCORES = {0 : 0, 1 : 100, 2 : 300, 3 : 500, 4 : 800}
T_SPIN_SCORES = {0 : 0, 1 : 400, 2 : 800, 3 : 1200}

ATTACK_BASE = {0: 0, 1: 0, 2: 1, 3: 2, 4: 4}
T_SPIN_ATTACK_BASE = {0: 0, 1: 2, 2: 4, 3: 6}

def b2b_level(b2b):
    if b2b == 0:
        return 0
    if b2b <= 2:
        return 1
    if b2b <= 7:
        return 2
    if b2b <= 23:
        return 3
    return 4

class Game:
    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.board = board.Board()
        self.score = 0
        self.game_over = False
        self.bag = []
        self.piece = self.get_piece()
        self.next_pieces = [self.get_piece() for i in range(4)]
        self.held_piece = None
        self.can_hold = True
        self.last_move_was_rotation = False
        self.combo = 0
        self.b2b = 0
        self.pending_garbage = 0
        self.garbage_out = 0

    def get_piece(self):
        if not self.bag:
            self.bag = list(piece_logic.initial_positions)
            self.rng.shuffle(self.bag)
        return piece_logic.Piece(self.bag.pop())

    def get_next_piece(self):
        self.piece = self.next_pieces[0]
        self.next_pieces.pop(0)
        self.next_pieces.append(self.get_piece())
        self.last_move_was_rotation = False

    def is_t_spin(self):
        if self.piece.type != "T_piece" or not self.last_move_was_rotation:
            return False
        cx, cy = self.piece.blocks[0].x, self.piece.blocks[0].y
        corners = [(cx - 1, cy - 1), (cx - 1, cy + 1), (cx + 1, cy - 1), (cx + 1, cy + 1)]
        filled = sum(1 for c in corners if not self.board.is_valid([c]))
        return filled >= 3

    # moves down piece if possible, locks it if not, returns number of lines sent and if last input was a lock
    def tick(self):
        if not self.piece.move("down", self.board):
            t_spin = self.is_t_spin()
            self.board.lock_piece(self.piece)
            self.can_hold = True
            nlines = self.board.clear_lines()
            difficult = t_spin or nlines == 4 if (nlines > 0) else False
            b2b_addition = b2b_level(self.b2b) if difficult else 0
            lines_sent = 0
            if nlines > 0:
                attack_base = T_SPIN_ATTACK_BASE[nlines] if t_spin else ATTACK_BASE[nlines]
                attack_base += b2b_addition
                if attack_base == 0:
                    lines_sent = 0 if self.combo < 2 else math.floor(math.log(1 + 1.25 * self.combo))
                else:
                    lines_sent = (attack_base * (4 + self.combo)) // 4
            self.score += T_SPIN_SCORES[nlines] if t_spin else SCORES[nlines]
            if nlines > 0:
                self.combo += 1
                self.b2b = self.b2b + 1 if difficult else 0        
            else:
                self.combo = 0

            # multiplayer section
            cancelled_garbage = min(lines_sent, self.pending_garbage)
            self.pending_garbage -= cancelled_garbage
            self.garbage_out += lines_sent - cancelled_garbage

            if nlines == 0 and self.pending_garbage > 0:
                self.board.add_garbage(self.pending_garbage)
                self.pending_garbage = 0
                if any(cell[1] > 20 for cell in self.board.occupied_cells):
                    self.game_over = True
                    return (lines_sent, True)

            self.get_next_piece()
            # if next piece has invalid starting positions, end game 
            if not self.board.is_valid([(b.x, b.y) for b in self.piece.blocks]):
                self.game_over = True
            return (lines_sent, True)
        else:
            self.last_move_was_rotation = False
            return (0, False)

    def rotate(self):
        if self.piece.rotate(self.board, 0):
            self.last_move_was_rotation = True

    def rotate_reverse(self):
        if self.piece.rotate(self.board, 1):
            self.last_move_was_rotation = True

    def hold(self):
        if not self.can_hold:
            return
        if self.held_piece == None:
            self.held_piece = piece_logic.Piece(self.piece.type)
            self.get_next_piece()
        elif self.can_hold == True:
            self.held_piece, self.piece = piece_logic.Piece(self.piece.type), self.held_piece
        self.last_move_was_rotation = False
        self.can_hold = False

    def move_left(self):
        if self.piece.move("left", self.board):
            self.last_move_was_rotation = False
    def move_right(self):
        if self.piece.move("right", self.board):
            self.last_move_was_rotation = False
    def move_down(self):
        return self.tick()
    def hard_drop(self):
        while self.piece.move("down", self.board):
            self.last_move_was_rotation = False
        return self.tick()

    def receive_garbage(self, n):
        self.pending_garbage += n