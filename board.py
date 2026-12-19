import random

GARBAGE_COLOR = "gray"

class Board:
    def __init__(self):
        self.occupied_cells = []

    def lock_piece(self, piece):
        for b in piece.blocks:
            self.occupied_cells.append([b.x, b.y, b.color])

    def is_block_in_board(self, pos_tuple):
        return any((x, y) == pos_tuple for x, y, _ in self.occupied_cells)

    def is_valid(self, possible_positions):
        for (x, y) in possible_positions:
            if not 1 <= x <= 10 or not 1 <= y or self.is_block_in_board((x, y)):
                return False
        return True
    
    def clear_lines(self):
        ncleared = 0
        lines = [0] * 25 # counts how many blocks are on a line
        for pos in self.occupied_cells:
            lines[pos[1]] += 1
        to_delete = []
        to_lower = [0] * 25 # to_lower[i] = x means line i needs to go down x rows
        for y, line_count in enumerate(lines):
            if line_count == 10:
                ncleared += 1
                for item in self.occupied_cells:
                    if item[1] == y:
                        to_delete.append(item) #save to_delete items first so as not to change list while iterating
                for i in range(y, 25):
                    to_lower[i] += 1
        for item in to_delete:
            self.occupied_cells.remove(item)
        for block in self.occupied_cells:
            block[1] -= to_lower[block[1]]
        return ncleared

    def add_garbage(self, lines):
        heights = {x: 0 for x in range(1, 11)}
        for x, y, _ in self.occupied_cells:
            heights[x] = max(heights[x], y)

        lowest = min(heights.values())
        hole = random.choice([x for x, h in heights.items() if h == lowest])
        
        for block in self.occupied_cells:
            block[1] += lines
        for y in range(1, lines + 1):
            for x in range(1, 11):
                if x != hole:
                    self.occupied_cells.append([x, y, GARBAGE_COLOR])