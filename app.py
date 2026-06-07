import os
import random
import json
import time
import heapq
import base64
import math
from collections import deque
from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-in-prod-32chars!!')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///dungeon.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class GameSave(db.Model):
    id           = db.Column(db.Integer, primary_key=True)
    seed         = db.Column(db.String(100), nullable=False)
    player_state = db.Column(db.Text, nullable=False)   # JSON
    maze_state   = db.Column(db.Text, nullable=False)   # JSON
    entity_state = db.Column(db.Text, nullable=False, default='[]')  # JSON
    fog_state    = db.Column(db.Text, nullable=False, default='{}')  # JSON
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)
    turn_count   = db.Column(db.Integer, default=0)
    score        = db.Column(db.Integer, default=0)

class Replay(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    seed       = db.Column(db.String(100), nullable=False)
    moves      = db.Column(db.Text, nullable=False)   # JSON list of moves
    score      = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class LeaderboardEntry(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    seed       = db.Column(db.String(100), nullable=False)
    name       = db.Column(db.String(80), nullable=False)
    score      = db.Column(db.Integer, default=0)
    turns      = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class CustomMap(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(100), nullable=False, unique=True)
    floors     = db.Column(db.Text, nullable=False)  # JSON array of 2D grids
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# ---------------------------------------------------------------------------
# Session store with TTL eviction
# ---------------------------------------------------------------------------

SESSION_TTL_SECONDS = 3600  # 1 hour

class SessionStore:
    def __init__(self):
        self._store = {}       # session_id -> state
        self._timestamps = {}  # session_id -> last_access epoch

    def get(self, session_id):
        if session_id not in self._store:
            return None
        self._timestamps[session_id] = time.time()
        return self._store[session_id]

    def set(self, session_id, state):
        self._store[session_id] = state
        self._timestamps[session_id] = time.time()

    def delete(self, session_id):
        self._store.pop(session_id, None)
        self._timestamps.pop(session_id, None)

    def evict_expired(self):
        now = time.time()
        expired = [sid for sid, ts in self._timestamps.items()
                   if now - ts > SESSION_TTL_SECONDS]
        for sid in expired:
            self.delete(sid)
        return len(expired)

    def __contains__(self, session_id):
        return session_id in self._store

game_sessions = SessionStore()

# ---------------------------------------------------------------------------
# Standalone maze algorithm functions (required by test suite)
# ---------------------------------------------------------------------------

def _init_grid(width, height):
    """Return a grid fully filled with walls (1)."""
    return [[1] * width for _ in range(height)]

def recursive_backtracker(width, height, rng=None):
    """DFS-based perfect maze. Returns 0/1 grid (0 = open)."""
    rng = rng or random
    grid = _init_grid(width, height)
    visited = [[False] * width for _ in range(height)]

    def neighbors(x, y):
        result = []
        for dx, dy in [(0, -2), (0, 2), (-2, 0), (2, 0)]:
            nx, ny = x + dx, y + dy
            if 1 <= nx < width - 1 and 1 <= ny < height - 1 and not visited[ny][nx]:
                result.append((nx, ny))
        return result

    sx, sy = 1, 1
    stack = [(sx, sy)]
    visited[sy][sx] = True
    grid[sy][sx] = 0

    while stack:
        x, y = stack[-1]
        nbrs = neighbors(x, y)
        if nbrs:
            nx, ny = rng.choice(nbrs)
            # Carve passage
            grid[(y + ny) // 2][(x + nx) // 2] = 0
            grid[ny][nx] = 0
            visited[ny][nx] = True
            stack.append((nx, ny))
        else:
            stack.pop()

    return grid


def prim_algorithm(width, height, rng=None):
    """Randomised Prim's. Returns 0/1 grid."""
    rng = rng or random
    grid = _init_grid(width, height)
    in_maze = [[False] * width for _ in range(height)]

    def frontier(x, y):
        result = []
        for dx, dy in [(0, -2), (0, 2), (-2, 0), (2, 0)]:
            nx, ny = x + dx, y + dy
            if 1 <= nx < width - 1 and 1 <= ny < height - 1 and not in_maze[ny][nx]:
                result.append((nx, ny))
        return result

    def passages(x, y):
        result = []
        for dx, dy in [(0, -2), (0, 2), (-2, 0), (2, 0)]:
            nx, ny = x + dx, y + dy
            if 1 <= nx < width - 1 and 1 <= ny < height - 1 and in_maze[ny][nx]:
                result.append((nx, ny))
        return result

    sx, sy = 1, 1
    grid[sy][sx] = 0
    in_maze[sy][sx] = True
    front = frontier(sx, sy)

    while front:
        x, y = rng.choice(front)
        front.remove((x, y))
        if in_maze[y][x]:
            continue
        grid[y][x] = 0
        in_maze[y][x] = True
        pas = passages(x, y)
        if pas:
            px, py = rng.choice(pas)
            grid[(y + py) // 2][(x + px) // 2] = 0
        front.extend(c for c in frontier(x, y) if c not in front)

    return grid


def kruskal_algorithm(width, height, rng=None):
    """Randomised Kruskal's. Returns 0/1 grid."""
    rng = rng or random
    grid = _init_grid(width, height)

    # Union-Find
    parent = {}
    def find(c):
        while parent.get(c, c) != c:
            parent[c] = parent.get(parent.get(c, c), parent.get(c, c))
            c = parent.get(c, c)
        return c
    def union(a, b):
        parent[find(a)] = find(b)

    cells = [(x, y) for y in range(1, height, 2) for x in range(1, width, 2)]
    for c in cells:
        grid[c[1]][c[0]] = 0

    edges = []
    for x, y in cells:
        if x + 2 < width:
            edges.append(((x, y), (x + 2, y), (x + 1, y)))
        if y + 2 < height:
            edges.append(((x, y), (x, y + 2), (x, y + 1)))
    rng.shuffle(edges)

    for a, b, wall in edges:
        if find(a) != find(b):
            union(a, b)
            grid[wall[1]][wall[0]] = 0

    return grid


def wilson_algorithm(width, height, rng=None):
    """Wilson's loop-erased random walk. Returns 0/1 grid."""
    rng = rng or random
    grid = _init_grid(width, height)
    cells = [(x, y) for y in range(1, height, 2) for x in range(1, width, 2)]
    in_maze = set()

    # Seed
    start = rng.choice(cells)
    in_maze.add(start)
    grid[start[1]][start[0]] = 0

    def step_neighbors(x, y):
        result = []
        for dx, dy in [(0, -2), (0, 2), (-2, 0), (2, 0)]:
            nx, ny = x + dx, y + dy
            if 1 <= nx < width - 1 and 1 <= ny < height - 1:
                result.append((nx, ny))
        return result

    remaining = [c for c in cells if c not in in_maze]
    while remaining:
        current = rng.choice(remaining)
        path = [current]
        path_set = {current}
        while current not in in_maze:
            nbrs = step_neighbors(*current)
            current = rng.choice(nbrs)
            if current in path_set:
                # Erase loop
                idx = path.index(current)
                for c in path[idx + 1:]:
                    path_set.discard(c)
                path = path[: idx + 1]
            else:
                path.append(current)
                path_set.add(current)

        # Carve path
        for i in range(len(path) - 1):
            x1, y1 = path[i]
            x2, y2 = path[i + 1]
            grid[y1][x1] = 0
            grid[(y1 + y2) // 2][(x1 + x2) // 2] = 0
            in_maze.add(path[i])
        in_maze.add(path[-1])
        remaining = [c for c in cells if c not in in_maze]

    return grid


def carve_rooms(grid, width, height, n_rooms=5, rng=None):
    """Carve rectangular rooms into an existing grid. Returns list of (cx, cy) centers."""
    rng = rng or random
    centers = []
    for _ in range(n_rooms * 3):   # extra attempts to hit target
        if len(centers) >= n_rooms:
            break
        rw = rng.randint(3, 6)
        rh = rng.randint(3, 5)
        rx = rng.randint(1, width - rw - 1)
        ry = rng.randint(1, height - rh - 1)
        for dy in range(rh):
            for dx in range(rw):
                grid[ry + dy][rx + dx] = 0
        centers.append((rx + rw // 2, ry + rh // 2))
    return centers


def add_special_rooms(grid, width, height, room_centers, rng=None):
    """Overlay special room types. Returns dict of type -> list of (x,y) cells."""
    rng = rng or random
    special = {'treasure': [], 'trap': [], 'save': []}
    types = ['treasure', 'trap', 'save']
    for i, (cx, cy) in enumerate(room_centers):
        if i == 0:
            continue   # keep start room plain
        rtype = types[i % len(types)]
        symbol = {'treasure': 'T', 'trap': 'X', 'save': 'S'}[rtype]
        if 0 <= cy < height and 0 <= cx < width and grid[cy][cx] == 0:
            grid[cy][cx] = {'type': rtype, 'symbol': symbol}
            special[rtype].append((cx, cy))
    return special


def braid_maze(grid, width, height, braid_factor=0.2, rng=None):
    """Remove dead ends randomly to create loops (braiding)."""
    rng = rng or random
    directions = [(0, -1), (0, 1), (-1, 0), (1, 0)]
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            cell = grid[y][x]
            cell_open = (cell == 0) or (isinstance(cell, dict))
            if not cell_open:
                continue
            open_nbrs = sum(
                1 for dx, dy in directions
                if 0 <= y + dy < height and 0 <= x + dx < width
                and (grid[y + dy][x + dx] == 0 or isinstance(grid[y + dy][x + dx], dict))
            )
            if open_nbrs == 1 and rng.random() < braid_factor:
                # Pick a wall neighbour to knock down
                wall_nbrs = [
                    (dx, dy) for dx, dy in directions
                    if 0 <= y + dy < height and 0 <= x + dx < width
                    and grid[y + dy][x + dx] == 1
                ]
                if wall_nbrs:
                    dx, dy = rng.choice(wall_nbrs)
                    grid[y + dy][x + dx] = 0


def _open(cell):
    return cell == 0 or isinstance(cell, dict)


def bfs(grid, width, height, start, end):
    """BFS shortest path. start/end are (x, y). Returns list of (x,y) or None."""
    queue = deque([(start, [start])])
    visited = {start}
    while queue:
        (x, y), path = queue.popleft()
        if (x, y) == end:
            return path
        for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
            nx, ny = x + dx, y + dy
            if (nx, ny) not in visited and 0 <= nx < width and 0 <= ny < height:
                if _open(grid[ny][nx]):
                    visited.add((nx, ny))
                    queue.append(((nx, ny), path + [(nx, ny)]))
    return None


def dfs(grid, width, height, start, end):
    """DFS path (not necessarily shortest). Returns list of (x,y) or None."""
    stack = [(start, [start])]
    visited = {start}
    while stack:
        (x, y), path = stack.pop()
        if (x, y) == end:
            return path
        for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
            nx, ny = x + dx, y + dy
            if (nx, ny) not in visited and 0 <= nx < width and 0 <= ny < height:
                if _open(grid[ny][nx]):
                    visited.add((nx, ny))
                    stack.append(((nx, ny), path + [(nx, ny)]))
    return None


def astar(grid, width, height, start, end):
    """A* shortest path. Returns list of (x,y) or None."""
    def h(a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    heap = [(h(start, end), 0, start, [start])]
    visited = {}
    while heap:
        _, cost, (x, y), path = heapq.heappop(heap)
        if (x, y) == end:
            return path
        if visited.get((x, y), float('inf')) <= cost:
            continue
        visited[(x, y)] = cost
        for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height and _open(grid[ny][nx]):
                nc = cost + 1
                if visited.get((nx, ny), float('inf')) > nc:
                    heapq.heappush(heap, (nc + h((nx, ny), end), nc, (nx, ny), path + [(nx, ny)]))
    return None


def is_solvable(grid, start, end):
    """Return True if a path exists from start to end."""
    width = len(grid[0])
    height = len(grid)
    return bfs(grid, width, height, start, end) is not None


def difficulty_rating(grid, start, end):
    """Return a 1-10 difficulty score based on path length vs grid size."""
    width = len(grid[0])
    height = len(grid)
    path = bfs(grid, width, height, start, end)
    if not path:
        return 10
    open_cells = sum(_open(grid[y][x]) for y in range(height) for x in range(width))
    ratio = len(path) / max(open_cells, 1)
    return max(1, min(10, int(ratio * 20)))


def encode_maze(grid):
    """Encode grid to a compact base64 string."""
    height = len(grid)
    width = len(grid[0])
    flat = []
    for row in grid:
        for cell in row:
            if isinstance(cell, dict):
                flat.append(2)
            elif cell == 0:
                flat.append(0)
            else:
                flat.append(1)
    header = f"{width},{height}:"
    payload = base64.b64encode(bytes(flat)).decode()
    return header + payload


def decode_maze(encoded):
    """Decode a base64-encoded maze. Returns (width, height, grid) or None."""
    try:
        header, payload = encoded.split(':', 1)
        width, height = map(int, header.split(','))
        flat = list(base64.b64decode(payload))
        grid = []
        for y in range(height):
            row = []
            for x in range(width):
                v = flat[y * width + x]
                row.append(0 if v == 0 else (1 if v == 1 else {'type': 'special', 'symbol': 'S'}))
            grid.append(row)
        return width, height, grid
    except Exception:
        return None


def solve_maze(grid, start, end, method='bfs'):
    """Convenience wrapper. method: 'bfs' | 'dfs' | 'astar'."""
    width = len(grid[0])
    height = len(grid)
    fn = {'bfs': bfs, 'dfs': dfs, 'astar': astar}.get(method, bfs)
    return fn(grid, width, height, start, end)


def generate_maze(width, height, algorithm='recursive', seed=None, braid=0.0,
                  rooms=True, n_rooms=5):
    """
    High-level maze factory used by the API and the test suite.
    Returns {grid, width, height, start, end, seed}.
    """
    rng = random.Random(seed) if seed else random
    algo_map = {
        'recursive': recursive_backtracker,
        'prim':      prim_algorithm,
        'kruskal':   kruskal_algorithm,
        'wilson':    wilson_algorithm,
    }
    fn = algo_map.get(algorithm, recursive_backtracker)
    grid = fn(width, height, rng)

    if rooms:
        centers = carve_rooms(grid, width, height, n_rooms=n_rooms, rng=rng)
        add_special_rooms(grid, width, height, centers, rng=rng)

    if braid > 0:
        braid_maze(grid, width, height, braid_factor=braid, rng=rng)

    start = (1, 1)
    end = (width - 2, height - 2)
    # Ensure start/end are open
    grid[start[1]][start[0]] = 0
    grid[end[1]][end[0]] = 0

    return {
        'grid':   grid,
        'width':  width,
        'height': height,
        'start':  list(start),
        'end':    list(end),
        'seed':   seed,
    }

# ---------------------------------------------------------------------------
# Multi-floor MazeGenerator (game engine)
# ---------------------------------------------------------------------------

class MazeGenerator:
    def __init__(self, width, height, floors=3, seed=None):
        self.width  = width
        self.height = height
        self.floors = floors
        self.seed   = str(seed) if seed else str(random.randint(10000, 99999))
        # Use an isolated RNG so global random state is unaffected
        self._rng = random.Random(self.seed)
        self.floors_data = []
        self.portals = []
        self.quests  = []

    def generate_all(self):
        self.floors_data = []
        self.portals     = []
        self.quests      = self._generate_quests()

        for f in range(self.floors):
            self.floors_data.append(self._generate_floor(f))

        self._link_portals()
        return {
            'seed':    self.seed,
            'floors':  self.floors_data,
            'portals': self.portals,
            'quests':  self.quests,
        }

    def _generate_quests(self):
        types   = ['find_item', 'kill_enemy', 'reach_exit', 'collect_gold']
        targets = ['Red Key', 'Blue Key', 'Oil Flask', 'Bomb',
                   'Slime', 'Skeleton', 'Ghost']
        quests = []
        for i in range(self._rng.randint(2, 4)):
            q_type = self._rng.choice(types)
            target = self._rng.choice(targets)
            count  = self._rng.randint(1, 3) if q_type in ('kill_enemy', 'collect_gold') else 1
            quests.append({
                'id':        i,
                'type':      q_type,
                'target':    target,
                'count':     count,
                'completed': False,
                'reward':    self._rng.randint(50, 200),
            })
        return quests

    def _generate_floor(self, floor_idx):
        grid  = [['#'] * self.width for _ in range(self.height)]
        rooms = []

        num_rooms = self._rng.randint(4, 8) + floor_idx
        for _ in range(num_rooms):
            w = self._rng.randint(4, 8)
            h = self._rng.randint(3, 6)
            x = self._rng.randint(1, self.width  - w - 1)
            y = self._rng.randint(1, self.height - h - 1)

            # Check overlap (skip if heavily overlapping)
            overlap = any(
                abs(x - r['x']) < r['w'] and abs(y - r['y']) < r['h']
                for r in rooms
            )
            if overlap and len(rooms) >= 2:
                continue

            r_rand = self._rng.random()
            if floor_idx == self.floors - 1 and r_rand > 0.95:
                room_type = 'BOSS'
            elif r_rand < 0.10:
                room_type = 'TREASURE'
            elif r_rand < 0.20:
                room_type = 'TRAP'
            elif r_rand < 0.30:
                room_type = 'SAVE'
            elif r_rand < 0.35:
                room_type = 'ENEMY_SPAWN'
            elif r_rand < 0.40:
                room_type = 'TRAP_ROOM'
            elif r_rand < 0.45 and floor_idx < self.floors - 1:
                room_type = 'PORTAL_ROOM'
            else:
                room_type = 'STANDARD'

            rooms.append({'x': x, 'y': y, 'w': w, 'h': h,
                          'type': room_type, 'id': len(rooms)})

            for ry in range(y, y + h):
                for rx in range(x, x + w):
                    if 0 <= ry < self.height and 0 <= rx < self.width:
                        grid[ry][rx] = '.'

            # Place room-specific tiles (defined positions, not random at pickup)
            if room_type == 'TRAP' and self._rng.random() < 0.5:
                grid[y + 1][x + 1] = '^'
            elif room_type == 'TREASURE':
                item = self._rng.choice(['$', 'KR', 'KB', 'O', 'B'])
                grid[y + 1][x + 1] = item   # KR/KB = typed keys

        # Corridors between rooms
        for i in range(len(rooms) - 1):
            r1, r2 = rooms[i], rooms[i + 1]
            c1x = r1['x'] + r1['w'] // 2
            c1y = r1['y'] + r1['h'] // 2
            c2x = r2['x'] + r2['w'] // 2
            c2y = r2['y'] + r2['h'] // 2

            cx, cy = c1x, c1y
            while cx != c2x:
                if 0 <= cy < self.height and 0 <= cx < self.width:
                    grid[cy][cx] = '.'
                cx += 1 if c2x > cx else -1
            while cy != c2y:
                if 0 <= cy < self.height and 0 <= cx < self.width:
                    grid[cy][cx] = '.'
                cy += 1 if c2y > cy else -1

        # Portal to next floor
        if floor_idx < self.floors - 1 and rooms:
            r = self._rng.choice(rooms)
            px, py = r['x'] + 1, r['y'] + 1
            if grid[py][px] == '.':
                grid[py][px] = 'P'

        # Exit (last room, fixed position — not random)
        if rooms:
            er = rooms[-1]
            ex = max(er['x'] + 1, er['x'] + er['w'] - 2)
            ey = max(er['y'] + 1, er['y'] + er['h'] - 2)
            grid[ey][ex] = 'E'

        # Doors (keyed to specific colour defined at placement)
        for _ in range(self._rng.randint(1, 3)):
            if rooms:
                r = self._rng.choice(rooms)
                dx = r['x'] + r['w'] // 2
                dy = r['y']
                if (0 <= dy < self.height and 0 <= dx < self.width
                        and grid[dy][dx] == '.'):
                    colour = self._rng.choice(['R', 'B'])
                    grid[dy][dx] = f'D{colour}'

        return {
            'grid':   grid,
            'rooms':  rooms,
            'width':  self.width,
            'height': self.height,
        }

    def _link_portals(self):
        for f in range(self.floors - 1):
            floor_data      = self.floors_data[f]
            next_floor_data = self.floors_data[f + 1]
            p_pos = None
            for y in range(self.height):
                for x in range(self.width):
                    if floor_data['grid'][y][x] == 'P':
                        p_pos = (x, y)
                        break
                if p_pos:
                    break
            if p_pos and next_floor_data['rooms']:
                tr = self._rng.choice(next_floor_data['rooms'])
                self.portals.append({
                    'floor':        f,
                    'x':            p_pos[0],
                    'y':            p_pos[1],
                    'target_floor': f + 1,
                    'target_x':     tr['x'] + 1,
                    'target_y':     tr['y'] + 1,
                })

# ---------------------------------------------------------------------------
# Entity / game helpers
# ---------------------------------------------------------------------------

def generate_entities(maze_data, rng=None):
    rng = rng or random
    entities = []
    for f_idx, floor in enumerate(maze_data['floors']):
        for room in floor['rooms']:
            # Spawn enemies
            if room['type'] == 'ENEMY_SPAWN' or rng.random() < 0.3:
                etype = rng.choice(['SLIME', 'SKELETON', 'GHOST'])
                entities.append({
                    'id':    f"{f_idx}_{len(entities)}",
                    'type':  etype,
                    'floor': f_idx,
                    'x':     room['x'] + 2,
                    'y':     room['y'] + 2,
                    'hp':    20 if etype == 'SLIME' else 40,
                    'state': 'IDLE',
                })
            # Spawn traps
            if room['type'] == 'TRAP_ROOM' or rng.random() < 0.15:
                entities.append({
                    'id':    f"trap_{f_idx}_{len(entities)}",
                    'type':  'TRAP',
                    'floor': f_idx,
                    'x':     room['x'] + room['w']//2,
                    'y':     room['y'] + room['h']//2,
                    'damage': 15,
                    'triggered': False,
                })
            # Spawn portals (special rooms)
            if room['type'] == 'PORTAL_ROOM' and f_idx < len(maze_data['floors']) - 1:
                target_floor = f_idx + 1
                target_room = maze_data['floors'][target_floor]['rooms'][0]
                entities.append({
                    'id':    f"portal_{f_idx}_{len(entities)}",
                    'type':  'PORTAL',
                    'floor': f_idx,
                    'x':     room['x'] + room['w']//2,
                    'y':     room['y'] + room['h']//2,
                    'target_floor': target_floor,
                    'target_x': target_room['x'] + 2,
                    'target_y': target_room['y'] + 2,
                })
    return entities


def update_entities(state, player):
    floors = state['maze']['floors']
    for ent in state['entities']:
        if ent['floor'] != player['floor']:
            continue
        dist = abs(ent['x'] - player['x']) + abs(ent['y'] - player['y'])

        if dist == 1:
            dmg = 5 if ent['type'] == 'SLIME' else 10
            player['hp'] -= dmg
            state['messages'].append(f"{ent['type']} attacks! -{dmg} HP")
            continue

        if dist < 8:
            dx = (1 if player['x'] > ent['x'] else
                  (-1 if player['x'] < ent['x'] else 0))
            dy = (1 if player['y'] > ent['y'] else
                  (-1 if player['y'] < ent['y'] else 0))

            if ent['type'] == 'SLIME' and player['torch_fuel'] > 50:
                dx, dy = -dx, -dy

            nx, ny = ent['x'] + dx, ent['y'] + dy
            fl = floors[ent['floor']]
            if (0 <= ny < fl['height'] and 0 <= nx < fl['width']
                    and fl['grid'][ny][nx] == '.'):
                ent['x'], ent['y'] = nx, ny


def check_quests(state):
    player = state['player']
    kills  = state.get('kill_counts', {})
    for q in player['quests']:
        if q['completed']:
            continue
        if q['type'] == 'collect_gold' and player['score'] >= q['count'] * 10:
            q['completed'] = True
            player['score'] += q['reward']
            state['messages'].append(f"Quest done: {q['target']}! +{q['reward']} pts")
        elif q['type'] == 'kill_enemy':
            if kills.get(q['target'].upper(), 0) >= q['count']:
                q['completed'] = True
                player['score'] += q['reward']
                state['messages'].append(f"Quest done: Kill {q['target']}! +{q['reward']} pts")
        elif q['type'] == 'reach_exit' and state.get('reached_exit'):
            q['completed'] = True
            player['score'] += q['reward']
            state['messages'].append(f"Quest done: Reached exit! +{q['reward']} pts")


def check_win(state):
    """Return True if win condition is met (player on Exit with keys checked)."""
    player = state['player']
    floor  = player['floor']
    x, y   = player['x'], player['y']
    tile   = state['maze']['floors'][floor]['grid'][y][x]
    return tile == 'E'


def check_death(state):
    return state['player']['hp'] <= 0


def fog_key(x, y):
    return f"{x},{y}"


def reveal_fog(state, player, radius=5):
    """Mark tiles within radius as revealed (server-side fog tracking)."""
    fog   = state['fog']
    floor = player['floor']
    if floor not in fog:
        fog[floor] = {}
    floor_fog = fog[floor]
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            if dx * dx + dy * dy <= radius * radius:
                nx, ny = player['x'] + dx, player['y'] + dy
                floor_fog[fog_key(nx, ny)] = True


def sanitize_state(state, full=False):
    """
    Return a client-safe view of state.
    By default only sends fog-revealed tiles, not the full map.
    Pass full=True for saves/loads only.
    """
    if full:
        return state

    player   = state['player']
    fog      = state['fog']
    p_floor  = player['floor']
    floor_fog = fog.get(p_floor, {})
    floor_data = state['maze']['floors'][p_floor]
    grid = floor_data['grid']

    # Build a grid with only revealed tiles visible, others as '#'
    width = floor_data['width']
    height = floor_data['height']
    visible_grid = [['#'] * width for _ in range(height)]
    for key in floor_fog:
        x_str, y_str = key.split(',')
        x, y = int(x_str), int(y_str)
        if 0 <= y < height and 0 <= x < width:
            visible_grid[y][x] = grid[y][x]

    # Include minimal maze structure for rendering
    maze_view = {
        'floors': [{
            'width': floor_data['width'],
            'height': floor_data['height'],
            'grid': visible_grid,
            'rooms': floor_data['rooms'],
        }]
    }

    return {
        'maze':     maze_view,
        'player':   player,
        'entities': [e for e in state['entities'] if e['floor'] == p_floor],
        'messages': state['messages'],
        'game_over': state.get('game_over', False),
        'game_won':  state.get('game_won', False),
    }

# ---------------------------------------------------------------------------
# Flask routes
# ---------------------------------------------------------------------------

@app.route('/')
def index():
    from flask import make_response
    resp = make_response(render_template('index.html'))
    resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    resp.headers['Pragma'] = 'no-cache'
    return resp

@app.route('/editor')
def editor_page():
    return render_template('editor.html')


@app.route('/api/new_game', methods=['POST'])
def new_game():
    game_sessions.evict_expired()

    data = request.json or {}
    seed = data.get('seed') or None
    gen  = MazeGenerator(20, 15, floors=3, seed=seed)
    maze_data = gen.generate_all()

    start_room = maze_data['floors'][0]['rooms'][0]
    start_x = start_room['x'] + start_room['w'] // 2
    start_y = start_room['y'] + start_room['h'] // 2

    rng = random.Random(gen.seed)
    entities = generate_entities(maze_data, rng=rng)

    state = {
        'seed':  gen.seed,
        'maze':  maze_data,
        'player': {
            'floor':     0,
            'x':         start_x,
            'y':         start_y,
            'hp':        100,
            'max_hp':    100,
            'torch_fuel': 100.0,
            'inventory': [],
            'score':     0,
            'turns':     0,
            'quests':    maze_data['quests'],
            'history':   [],
            'angle':     0.0,  # Player facing angle in radians (0 = East)
        },
        'entities':    entities,
        'fog':         {},
        'kill_counts': {},
        'messages':    ['Welcome to the Dungeon!', f"Seed: {gen.seed}"],
        'game_over':   False,
        'game_won':    False,
    }

    reveal_fog(state, state['player'])
    session_id = os.urandom(16).hex()
    game_sessions.set(session_id, state)
    return jsonify({
        'session_id': session_id,
        'seed': gen.seed,
        'state': sanitize_state(state),
    })


@app.route('/api/move', methods=['POST'])
def move():
    data       = request.json or {}
    session_id = data.get('session_id')
    direction  = data.get('direction')   # N S E W
    rotate     = data.get('rotate')      # 'left' or 'right' for turning

    state = game_sessions.get(session_id)
    if state is None:
        return jsonify({'error': 'Invalid or expired session'}), 404

    if state.get('game_over') or state.get('game_won'):
        return jsonify({'message': 'Game already ended.', 'state': sanitize_state(state)})

    player    = state['player']
    maze      = state['maze']
    floor_idx = player['floor']
    floor_data = maze['floors'][floor_idx]
    grid      = floor_data['grid']

    # Handle rotation (for 3D view)
    msg = ''
    turn_processed = False
    
    if rotate:
        if rotate == 'left':
            player['angle'] -= math.pi / 8  # 22.5 degrees
        elif rotate == 'right':
            player['angle'] += math.pi / 8
        # Normalize angle to [0, 2π)
        player['angle'] = player['angle'] % (2 * math.pi)
        msg = f"Facing {player['angle']:.2f} rad"
        turn_processed = True
    else:
        dx, dy = {'N': (0, -1), 'S': (0, 1), 'E': (1, 0), 'W': (-1, 0)}.get(direction, (0, 0))
        new_x, new_y = player['x'] + dx, player['y'] + dy

    # Bounds check
    if not (0 <= new_y < floor_data['height'] and 0 <= new_x < floor_data['width']):
        return jsonify({'message': 'Blocked by wall.', 'state': sanitize_state(state)})

    tile = grid[new_y][new_x]

    if tile == '#':
        msg = 'Blocked.'
    elif isinstance(tile, str) and tile.startswith('D'):
        colour    = tile[1]
        key_needed = 'Red Key' if colour == 'R' else 'Blue Key'
        if key_needed in player['inventory']:
            grid[new_y][new_x] = '.'
            msg = f'Opened {colour} door.'
            turn_processed = True
        else:
            msg = f'Locked! Need {key_needed}.'
    elif tile == 'P':
        portal = next(
            (p for p in maze['portals']
             if p['floor'] == floor_idx and p['x'] == new_x and p['y'] == new_y),
            None
        )
        if portal:
            player['floor'] = portal['target_floor']
            player['x']     = portal['target_x']
            player['y']     = portal['target_y']
            msg = f"Warp! Floor {player['floor'] + 1}."
            turn_processed = True
        else:
            msg = 'Portal unstable…'
    elif tile == 'E':
        player['x'], player['y'] = new_x, new_y
        state['reached_exit'] = True
        # Win condition: no remaining exit quests or quests done
        open_quests = [q for q in player['quests'] if not q['completed']
                       and q['type'] == 'reach_exit']
        if not open_quests or player['floor'] == len(maze['floors']) - 1:
            player['score'] += max(0, 1000 - player['turns'])  # time bonus
            state['game_won'] = True
            msg = '🏆 You escaped the dungeon!'
            _save_replay(state)
        else:
            msg = 'Exit! Keep going…'
        turn_processed = True
    else:
        player['x'], player['y'] = new_x, new_y
        turn_processed = True

        # Item pickup
        if tile == '$':
            player['inventory'].append('Gold')
            grid[new_y][new_x] = '.'
            player['score'] += 10
            msg = 'Picked up Gold! +10'
        elif tile == 'KR':
            player['inventory'].append('Red Key')
            grid[new_y][new_x] = '.'
            msg = 'Picked up Red Key!'
        elif tile == 'KB':
            player['inventory'].append('Blue Key')
            grid[new_y][new_x] = '.'
            msg = 'Picked up Blue Key!'
        elif tile == 'O':
            player['torch_fuel'] = min(100.0, player['torch_fuel'] + 40)
            grid[new_y][new_x] = '.'
            msg = 'Refilled torch! +40 fuel'
        elif tile == 'B':
            player['inventory'].append('Bomb')
            grid[new_y][new_x] = '.'
            msg = 'Picked up Bomb!'
        elif tile == '^':
            player['hp'] -= 10
            grid[new_y][new_x] = '.'
            msg = 'Spike trap! -10 HP'
        elif tile == 'S':
            # Save area restores torch
            player['torch_fuel'] = 100.0
            msg = 'Safe area – torch restored to 100%.'

    if turn_processed:
        player['turns'] += 1
        player['torch_fuel'] = max(0.0, player['torch_fuel'] - 0.5)
        if player['torch_fuel'] == 0:
            msg += ' Torch out!'

        reveal_fog(state, player)
        update_entities(state, player)
        check_quests(state)
        player['history'].append({'dir': direction, 'turn': player['turns']})

        # Death check (after entity attacks)
        if check_death(state):
            state['game_over'] = True
            msg = '💀 You died!'

    state['messages'] = []  # cleared after sanitize collects them
    return jsonify({'message': msg, 'state': sanitize_state(state)})


def _save_replay(state):
    player = state['player']
    try:
        r = Replay(
            seed=state['seed'],
            moves=json.dumps(player['history']),
            score=player['score'],
        )
        db.session.add(r)
        db.session.commit()
    except Exception:
        db.session.rollback()


@app.route('/api/save', methods=['POST'])
def save_game():
    data       = request.json or {}
    session_id = data.get('session_id')
    state      = game_sessions.get(session_id)
    if state is None:
        return jsonify({'error': 'No active game'}), 404

    try:
        player = state['player']
        save   = GameSave(
            seed=state['seed'],
            player_state=json.dumps(player),
            maze_state=json.dumps(state['maze']),
            entity_state=json.dumps(state['entities']),
            fog_state=json.dumps(state['fog']),
            turn_count=player['turns'],
            score=player['score'],
        )
        db.session.add(save)
        db.session.commit()
        return jsonify({'id': save.id, 'message': 'Game saved!'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/load/<int:save_id>', methods=['GET'])
def load_game(save_id):
    save = db.session.get(GameSave, save_id)
    if not save:
        return jsonify({'error': 'Save not found'}), 404

    rng = random.Random(save.seed)
    state = {
        'seed':        save.seed,
        'maze':        json.loads(save.maze_state),
        'player':      json.loads(save.player_state),
        'entities':    json.loads(save.entity_state),
        'fog':         json.loads(save.fog_state),
        'kill_counts': {},
        'messages':    ['Game loaded.'],
        'game_over':   False,
        'game_won':    False,
    }
    session_id = os.urandom(16).hex()
    game_sessions.set(session_id, state)
    return jsonify({'session_id': session_id, 'state': sanitize_state(state)})


@app.route('/api/saves', methods=['GET'])
def list_saves():
    saves = GameSave.query.order_by(GameSave.created_at.desc()).limit(20).all()
    return jsonify([{
        'id':         s.id,
        'seed':       s.seed,
        'score':      s.score,
        'turns':      s.turn_count,
        'created_at': s.created_at.isoformat(),
    } for s in saves])


@app.route('/api/leaderboard', methods=['GET'])
def leaderboard():
    entries = (LeaderboardEntry.query
               .order_by(LeaderboardEntry.score.desc())
               .limit(20).all())
    return jsonify([{
        'name':  e.name,
        'score': e.score,
        'turns': e.turns,
        'seed':  e.seed,
        'date':  e.created_at.isoformat(),
    } for e in entries])


@app.route('/api/leaderboard/submit', methods=['POST'])
def submit_score():
    data = request.json or {}
    name  = str(data.get('name', 'Anonymous'))[:80]
    score = int(data.get('score', 0))
    turns = int(data.get('turns', 0))
    seed  = str(data.get('seed', ''))
    entry = LeaderboardEntry(name=name, score=score, turns=turns, seed=seed)
    db.session.add(entry)
    db.session.commit()
    return jsonify({'ok': True})


# ---------------------------------------------------------------------------
# Editor API Routes
# ---------------------------------------------------------------------------

@app.route('/api/editor/save', methods=['POST'])
def editor_save_map():
    data = request.json or {}
    name = data.get('name', '').strip()
    floors_data = data.get('data', [])
    
    if not name:
        return jsonify({'error': 'Name required'}), 400
    if not floors_data:
        return jsonify({'error': 'No floor data'}), 400
    
    existing = CustomMap.query.filter_by(name=name).first()
    if existing:
        existing.floors = json.dumps(floors_data)
        db.session.commit()
        return jsonify({'message': 'Map updated', 'id': existing.id})
    else:
        new_map = CustomMap(name=name, floors=json.dumps(floors_data))
        db.session.add(new_map)
        db.session.commit()
        return jsonify({'message': 'Map saved', 'id': new_map.id}), 201


@app.route('/api/editor/load', methods=['GET'])
def editor_load_map():
    name = request.args.get('name', '')
    if not name:
        return jsonify({'error': 'Name required'}), 400
    
    custom_map = CustomMap.query.filter_by(name=name).first()
    if not custom_map:
        return jsonify({'error': 'Not found'}), 404
    
    return jsonify({
        'name': custom_map.name,
        'data': json.loads(custom_map.floors)
    })


if __name__ == '__main__':
    debug = os.environ.get('FLASK_DEBUG', 'false').lower() == 'true'
    with app.app_context():
        db.create_all()
    app.run(debug=debug, host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
