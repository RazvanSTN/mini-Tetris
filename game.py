import piece_logic
import board
import random

SCORES = {0 : 0, 1 : 100, 2 : 300, 3 : 500, 4 : 800}
T_SPIN_SCORES = {0 : 0, 1 : 300, 2 : 800, 3 : 1600}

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

    # moves down piece if possible, locks it if not, returns number of lines cleared
    def tick(self):
        if not self.piece.move("down", self.board):
            t_spin = self.is_t_spin()
            print("T SPIN!") if t_spin else print("normal lock")
            self.board.lock_piece(self.piece)
            self.can_hold = True
            nlines = self.board.clear_lines()
            self.score += T_SPIN_SCORES[nlines] if t_spin else SCORES[nlines]
            self.get_next_piece()
            # if next piece has invalid starting positions, end game 
            if not self.board.is_valid([(b.x, b.y) for b in self.piece.blocks]):
                self.game_over = True
            return (nlines, t_spin)
        else:
            self.last_move_was_rotation = False
            return (0, False)

    def rotate(self):
        if self.piece.rotate(self.board):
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