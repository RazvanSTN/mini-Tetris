colors = {
    "O_piece" : "yellow",
    "I_piece" : "light_blue",
    "T_piece" : "purple",
    "L_piece" : "orange",
    "J_piece" : "blue",
    "S_piece" : "green",
    "Z_piece" : "red"
    }
initial_positions = { # first pair is rotation axis (pivot)
    "O_piece" : [(5, 21), (5, 20), (6, 21), (6, 20)],
    "I_piece" : [(4, 20), (5, 20), (6, 20), (7, 20)],
    "T_piece" : [(5, 20), (5, 21), (4, 20), (6, 20)],
    "L_piece" : [(5, 20), (4, 20), (6, 20), (6, 21)],
    "J_piece" : [(5, 20), (6, 20), (4, 20), (4, 21)],
    "S_piece" : [(5, 20), (5, 21), (6, 21), (4, 20)],
    "Z_piece" : [(5, 20), (5, 21), (4, 21), (6, 20)]
    }

# standard SRS kick tables
JLSTZ_KICKS = {
    0 : [(0, 0), (-1, 0), (-1,  1), (0, -2), (-1, -2)],
    1 : [(0, 0), ( 1, 0), ( 1, -1), (0,  2), ( 1,  2)],
    2 : [(0, 0), ( 1, 0), ( 1,  1), (0, -2), ( 1, -2)],
    3 : [(0, 0), (-1, 0), (-1, -1), (0,  2), (-1,  2)],
    }
I_KICKS = {
    0 : [(0, 0), (-2, 0), ( 1, 0), (-2, -1), ( 1,  2)],
    1 : [(0, 0), (-1, 0), ( 2, 0), (-1,  2), ( 2, -1)],
    2 : [(0, 0), ( 2, 0), (-1, 0), ( 2,  1), (-1, -2)],
    3 : [(0, 0), ( 1, 0), (-2, 0), ( 1, -2), (-2,  1)],
    }
class Block:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.color = color
    
class Piece:
    def __init__(self, type):
        self.type = type
        self.blocks = [Block(x, y, colors[type]) for x, y in initial_positions[type]]
        self.rotation = 0

    def move(self, direction, board):
        match(direction):
            case "left":
                new_pos = [(b.x - 1, b.y) for b in self.blocks]
                if board.is_valid(new_pos):
                    for b in self.blocks:
                        b.x -= 1
                else:
                    return False

            case "right":
                new_pos = [(b.x + 1, b.y) for b in self.blocks]
                if board.is_valid(new_pos):
                    for b in self.blocks:
                        b.x += 1
                else:
                    return False

            case "down":
                new_pos = [(b.x, b.y - 1) for b in self.blocks]
                if board.is_valid(new_pos):
                    for b in self.blocks:
                        b.y -= 1
                else: 
                    return False
        return True

    def new_positions_rotate(self):
        if self.type == "I_piece":
            center_x = sum(b.x for b in self.blocks) / 4
            center_y = sum(b.y for b in self.blocks) / 4
            dx, dy = [(0, -0.5), (-0.5, 0), (0, 0.5), (0.5, 0)][self.rotation]
            center_x += dx
            center_y += dy
            res = [[round(center_x + (b.y - center_y)), round(center_y - (b.x - center_x))] for b in self.blocks]
        else:
            offset = (self.blocks[0].x, self.blocks[0].y)
            res = [[b.x - offset[0], b.y - offset[1]] for b in self.blocks]
            for pair in res:
                pair[0], pair[1] = pair[1], -pair[0]
                pair[0] += offset[0]
                pair[1] += offset[1]
        return res
    
    def new_positions_rotate_reverse(self):
        if self.type == "I_piece":
            center_x = sum(b.x for b in self.blocks) / 4
            center_y = sum(b.y for b in self.blocks) / 4
            dx, dy = [(-0.5, 0), (0, 0.5), (0.5, 0), (0, -0.5)][self.rotation]
            center_x += dx
            center_y += dy
            res = [[round(center_x + (b.y - center_y)), round(center_y - (b.x - center_x))] for b in self.blocks]
        else:
            offset = (self.blocks[0].x, self.blocks[0].y)
            res = [[b.x - offset[0], b.y - offset[1]] for b in self.blocks]
            for pair in res:
                pair[0], pair[1] = -pair[1], pair[0]
                pair[0] += offset[0]
                pair[1] += offset[1]
        return res
    #direction is 0 if normal rotation, 1 if reverse
    def rotate(self, board, direction):
        if self.type == "O_piece":
            return False
        possible_new_positions = self.new_positions_rotate() if direction == 0 else self.new_positions_rotate_reverse()
        if self.type == "I_piece":
            kick_table = I_KICKS
        else:
            kick_table = JLSTZ_KICKS
        for dx, dy in kick_table[self.rotation]:
            shifted_positions = [(x + dx, y + dy) for x, y in possible_new_positions]
            if board.is_valid(shifted_positions):
                for i, b in enumerate(self.blocks):
                    b.x = shifted_positions[i][0]
                    b.y = shifted_positions[i][1]
                self.rotation = (self.rotation + 1) % 4 if direction == 0 else (self.rotation - 1 + 4) % 4
                return True
        return False