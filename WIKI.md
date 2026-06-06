# 📚 Dungeon Explorer - Technical Wiki

## Table of Contents
1. [Game Architecture](#game-architecture)
2. [Maze Generation Algorithms](#maze-generation-algorithms)
3. [Lighting System](#lighting-system)
4. [Room Types & Mechanics](#room-types--mechanics)
5. [Scoring Algorithm](#scoring-algorithm)
6. [Fog of War Implementation](#fog-of-war-implementation)
7. [Data Models](#data-models)
8. [API Reference](#api-reference)

---

## Game Architecture

### Component Overview

```
┌─────────────────────────────────────────────────────────┐
│                     Frontend (HTML5)                     │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐  │
│  │ Main Canvas │  │ Minimap      │  │ UI Overlay     │  │
│  │ (Rendering) │  │ (Fog of War) │  │ (Score, Torch) │  │
│  └─────────────┘  └──────────────┘  └────────────────┘  │
└─────────────────────────────────────────────────────────┘
                          ↕ HTTP/JSON
┌─────────────────────────────────────────────────────────┐
│                   Backend (Flask)                        │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐  │
│  │ Maze Gen    │  │ Game Logic   │  │ Database       │  │
│  │ Engine      │  │ Processor    │  │ (SQLite)       │  │
│  └─────────────┘  └──────────────┘  └────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

### File Structure
```
/workspace/
├── app.py              # Flask backend application
├── index.html          # Frontend HTML/CSS/JavaScript
├── requirements.txt    # Python dependencies
├── README.md           # Project overview
├── HOWTO.md            # Player guide
├── WIKI.md             # This file - technical documentation
└── instance/
    └── maze.db         # SQLite database
```

---

## Maze Generation Algorithms

### 1. Recursive Backtracker (DFS)
**Characteristics**: Long corridors, low branching factor

**Algorithm**:
```python
def recursive_backtracker(width, height):
    grid = initialize_grid(width, height)
    stack = [(1, 1)]
    visited[1][1] = True
    
    while stack:
        current = stack[-1]
        neighbors = get_unvisited_neighbors(current)
        
        if neighbors:
            next_cell = random.choice(neighbors)
            carve_passage(current, next_cell)
            visited[next_cell] = True
            stack.append(next_cell)
        else:
            stack.pop()
    
    return grid
```

**Complexity**: O(V + E) where V = vertices, E = edges

### 2. Prim's Algorithm
**Characteristics**: More branching, shorter dead ends

**Algorithm**:
```python
def prim_algorithm(width, height):
    grid = initialize_grid(width, height)
    frontier = get_frontier_cells((1, 1))
    visited[1][1] = True
    
    while frontier:
        cell = random.choice(frontier)
        visited[cell] = True
        carve_passage(cell.parent, cell)
        add_new_frontier(cell, frontier)
    
    return grid
```

**Complexity**: O(E log V) with binary heap

### 3. Kruskal's Algorithm
**Characteristics**: Uniform distribution, many short branches

**Algorithm**:
```python
def kruskal_algorithm(width, height):
    grid = initialize_grid(width, height)
    edges = get_all_possible_edges()
    disjoint_set = DisjointSet(grid_size)
    
    random.shuffle(edges)
    
    for edge in edges:
        if not connected(edge.start, edge.end):
            union(edge.start, edge.end)
            carve_passage(edge.start, edge.end)
    
    return grid
```

**Complexity**: O(E log E) or O(E log V)

### 4. Wilson's Algorithm
**Characteristics**: Uniform spanning tree, unbiased

**Algorithm**:
```python
def wilson_algorithm(width, height):
    grid = initialize_grid(width, height)
    visited = set(start_node)
    
    while len(visited) < total_nodes:
        start = unvisited_node()
        path = perform_loop_erased_random_walk(start, visited)
        
        for cell in path:
            visited.add(cell)
            carve_passage(cell.previous, cell)
    
    return grid
```

**Complexity**: O(V) expected time

---

## Lighting System

### Torch Mechanics

#### Fuel Decay Formula
```
fuel_remaining = initial_fuel - (decay_rate × time_elapsed)
decay_rate = base_decay × (1 + difficulty_modifier)
```

#### Light Radius Calculation
```
current_radius = max_radius × (fuel_remaining / 100)
min_radius = 1.0  # Minimum visibility even at 0% fuel
```

#### Darkness Intensity
```
if fuel_remaining > 0:
    darkness = 0.3  # 30% darkness overlay
else:
    darkness = 0.7  # 70% darkness until save area
```

### Implementation Details

```javascript
// Client-side lighting calculation
function updateLighting(playerPos, torchFuel) {
    const radius = calculateLightRadius(torchFuel);
    const gradient = ctx.createRadialGradient(
        playerPos.x, playerPos.y, 0,
        playerPos.x, playerPos.y, radius
    );
    
    gradient.addColorStop(0, 'rgba(0, 0, 0, 0)');
    gradient.addColorStop(0.5, 'rgba(0, 0, 0, 0.3)');
    gradient.addColorStop(1, 'rgba(0, 0, 0, 0.9)');
    
    return gradient;
}
```

---

## Room Types & Mechanics

### Room Type Distribution

| Type | Spawn Rate | Visual Indicator | Effect |
|------|------------|------------------|--------|
| Standard | 60% | Gray floor | None |
| Treasure | 10% | Green glow, sparkle | +100 points |
| Trap | 15% | Red glow, warning particles | -50 points |
| Save Area | 15% | Blue glow, fountain icon | Restore torch to 100% |

### Room Data Structure

```python
class Room:
    def __init__(self, x, y, room_type='standard'):
        self.x = x
        self.y = y
        self.room_type = room_type
        self.visited = False
        self.discovered = False
        self.has_door = False
        self.door_locked = False
        self.treasure_collected = False
        self.trap_triggered = False
        
    def get_properties(self):
        return {
            'type': self.room_type,
            'visited': self.visited,
            'discovered': self.discovered,
            'has_door': self.has_door,
            'door_state': 'locked' if self.door_locked else 'open'
        }
```

### Door System

```python
class Door:
    def __init__(self, room_a, room_b, locked=False):
        self.room_a = room_a
        self.room_b = room_b
        self.locked = locked
        self.key_required = None
        
    def can_pass(self, player_has_key):
        return not self.locked or (self.key_required and player_has_key)
    
    def unlock(self, key):
        if key == self.key_required:
            self.locked = False
            return True
        return False
```

---

## Scoring Algorithm

### Base Scoring

```python
def calculate_score(game_state):
    score = 0
    
    # Exploration points
    score += game_state.rooms_discovered * 10
    
    # Treasure collection
    score += game_state.treasures_collected * 50
    
    # Treasure rooms found
    score += game_state.treasure_rooms_entered * 100
    
    # Trap penalties
    score -= game_state.traps_triggered * 50
    
    # Exit bonus
    if game_state.reached_exit:
        score += 200
    
    return score
```

### Time Bonus

```python
def calculate_time_bonus(completion_time, maze_size):
    base_time = maze_size * 2  # seconds
    if completion_time < base_time * 0.5:
        return 150  # Excellent
    elif completion_time < base_time * 0.75:
        return 100  # Good
    elif completion_time < base_time:
        return 50   # Average
    else:
        return 0    # No bonus
```

### Step Efficiency Bonus

```python
def calculate_efficiency_bonus(steps_taken, optimal_path):
    efficiency = optimal_path / steps_taken  # 0.0 to 1.0
    
    if efficiency >= 0.9:
        return 100  # Perfect path
    elif efficiency >= 0.75:
        return 75   # Great
    elif efficiency >= 0.5:
        return 50   # Good
    elif efficiency >= 0.3:
        return 25   # Fair
    else:
        return 0    # No bonus
```

### Final Score Formula

```
final_score = base_score + time_bonus + efficiency_bonus
```

---

## Fog of War Implementation

### Discovery States

```javascript
const CellState = {
    UNDISCOVERED: 0,  // Completely hidden
    DISCOVERED: 1,    // Seen once, now in fog
    VISIBLE: 2,       // Currently in line of sight
    MEMORY: 3         // Recently visible, fading
};
```

### Line of Sight Algorithm

```python
def calculate_visibility(grid, player_pos, view_radius):
    visible_cells = set()
    
    for angle in range(0, 360, 1):  # Check every degree
        ray = cast_ray(player_pos, angle, view_radius)
        
        for cell in ray:
            visible_cells.add(cell)
            
            if is_wall(cell):
                break  # Ray blocked
    
    return visible_cells
```

### Fog Rendering

```javascript
function renderFogOfWar(ctx, gameState) {
    const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const data = imageData.data;
    
    for (let y = 0; y < grid.height; y++) {
        for (let x = 0; x < grid.width; x++) {
            const cell = grid[x][y];
            const pixelIndex = (y * grid.width + x) * 4;
            
            switch (cell.state) {
                case CellState.UNDISCOVERED:
                    // Completely black
                    data[pixelIndex] = 0;
                    data[pixelIndex + 1] = 0;
                    data[pixelIndex + 2] = 0;
                    data[pixelIndex + 3] = 255;
                    break;
                    
                case CellState.DISCOVERED:
                    // Dimmed colors (fog)
                    applyFogOverlay(data, pixelIndex, 0.5);
                    break;
                    
                case CellState.VISIBLE:
                    // Full visibility
                    break;
            }
        }
    }
    
    ctx.putImageData(imageData, 0, 0);
}
```

---

## Data Models

### Database Schema

```sql
-- Leaderboard entries
CREATE TABLE leaderboard_entry (
    id INTEGER PRIMARY KEY,
    maze_key VARCHAR(64) NOT NULL,
    name VARCHAR(20) NOT NULL,
    time_ms FLOAT NOT NULL,
    steps INTEGER NOT NULL,
    score INTEGER NOT NULL,
    created DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Saved mazes
CREATE TABLE saved_maze (
    id INTEGER PRIMARY KEY,
    short_code VARCHAR(8) UNIQUE NOT NULL,
    maze_code TEXT NOT NULL,
    width INTEGER,
    height INTEGER,
    algorithm VARCHAR(20),
    created DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for performance
CREATE INDEX idx_leaderboard_maze ON leaderboard_entry(maze_key);
CREATE INDEX idx_leaderboard_time ON leaderboard_entry(time_ms);
CREATE INDEX idx_saved_short_code ON saved_maze(short_code);
```

### Game State Serialization

```python
class GameState:
    def __init__(self):
        self.maze = None
        self.player_pos = (0, 0)
        self.torch_fuel = 100.0
        self.score = 0
        self.steps = 0
        self.start_time = None
        self.rooms_discovered = set()
        self.treasures_collected = 0
        self.traps_triggered = 0
        
    def serialize(self):
        return json.dumps({
            'maze': self.maze.to_dict(),
            'player': self.player_pos,
            'torch': self.torch_fuel,
            'score': self.score,
            'steps': self.steps,
            'stats': {
                'rooms_discovered': len(self.rooms_discovered),
                'treasures': self.treasures_collected,
                'traps': self.traps_triggered
            }
        })
    
    @classmethod
    def deserialize(cls, data):
        state = cls()
        obj = json.loads(data)
        state.player_pos = tuple(obj['player'])
        state.torch_fuel = obj['torch']
        state.score = obj['score']
        state.steps = obj['steps']
        return state
```

---

## API Reference

### Endpoints

#### `GET /`
Returns the main game page (index.html)

#### `POST /api/generate`
Generate a new maze

**Request Body**:
```json
{
    "width": 21,
    "height": 21,
    "algorithm": "recursive",
    "braid": 0,
    "rooms": true
}
```

**Response**:
```json
{
    "maze": "...base64 encoded...",
    "width": 21,
    "height": 21,
    "start": [1, 1],
    "end": [19, 19]
}
```

#### `POST /api/save`
Save current game state

**Request Body**:
```json
{
    "maze_code": "...",
    "game_state": "..."
}
```

**Response**:
```json
{
    "short_code": "ABC123",
    "share_url": "/share/ABC123"
}
```

#### `GET /api/load/<short_code>`
Load saved game

**Response**:
```json
{
    "maze": "...",
    "game_state": "..."
}
```

#### `POST /api/leaderboard`
Submit score to leaderboard

**Request Body**:
```json
{
    "maze_key": "...",
    "name": "PlayerName",
    "time_ms": 45000,
    "steps": 150,
    "score": 850
}
```

#### `GET /api/leaderboard/<maze_key>`
Get leaderboard for specific maze

**Response**:
```json
{
    "entries": [
        {
            "name": "Player1",
            "time_ms": 45000,
            "steps": 150,
            "score": 850,
            "created": "2024-01-01T12:00:00Z"
        }
    ]
}
```

---

## Performance Considerations

### Optimization Techniques

1. **Spatial Partitioning**: Grid-based culling for rendering
2. **Ray Casting Optimization**: Bresenham's line algorithm for LOS
3. **Lazy Evaluation**: Only compute visible cells
4. **Delta Compression**: Send only changed state to client
5. **Database Indexing**: Optimized queries for leaderboards

### Memory Management

```python
# Efficient grid representation using bitmasks
class CompactGrid:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        # Each cell uses 1 byte: 4 bits walls, 4 bits state
        self.data = bytearray(width * height)
    
    def get_cell(self, x, y):
        return self.data[y * self.width + x]
    
    def set_cell(self, x, y, value):
        self.data[y * self.width + x] = value
```

---

## Future Enhancements

### Planned Features
- [ ] Multiplayer cooperative mode
- [ ] Procedural item generation
- [ ] Enemy AI system
- [ ] Quest/objective system
- [ ] Achievement tracking
- [ ] Custom maze themes
- [ ] Sound effects and music
- [ ] Mobile touch controls
- [ ] VR support

### Experimental Features
- [ ] Machine learning maze generation
- [ ] Dynamic difficulty adjustment
- [ ] Replay system with ghost data
- [ ] Community maze sharing
- [ ] Seasonal events

---

*Last updated: 2024*
*Version: 1.0.0*
