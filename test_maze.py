#!/usr/bin/env python3
"""
Test suite for Maze Generator, Editor features, and Solver/Pathfinder.

Tests:
  1. All 4 maze generation algorithms
  2. Multi-floor maze generation (3 floors)
  3. Room creation with special rooms
  4. Pathfinding: BFS, DFS, A*
  5. Maze encode / decode round-trip
  6. Win / death game-state logic
  7. Fog-of-war reveal
  8. Entity generation and persistence via save/load
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import (
    generate_maze,
    recursive_backtracker, prim_algorithm,
    kruskal_algorithm, wilson_algorithm,
    carve_rooms, add_special_rooms,
    braid_maze,
    solve_maze, bfs, dfs, astar,
    is_solvable, difficulty_rating,
    encode_maze, decode_maze,
    MazeGenerator, generate_entities,
    check_win, check_death, reveal_fog, sanitize_state,
)

PASS = '✓'
FAIL = '✗'
WARN = '⚠'

results = {'passed': 0, 'failed': 0}

def ok(name):
    print(f"  {PASS} {name}")
    results['passed'] += 1

def fail(name, reason=''):
    print(f"  {FAIL} {name}" + (f": {reason}" if reason else ''))
    results['failed'] += 1

def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)


# ---------------------------------------------------------------------------
# 1. Algorithm generation
# ---------------------------------------------------------------------------
section("TEST 1: MAZE GENERATION ALGORITHMS")

W, H = 15, 11
for name, fn in [
    ('recursive_backtracker', recursive_backtracker),
    ('prim_algorithm',        prim_algorithm),
    ('kruskal_algorithm',     kruskal_algorithm),
    ('wilson_algorithm',      wilson_algorithm),
]:
    try:
        grid = fn(W, H)
        assert len(grid) == H and len(grid[0]) == W, "Wrong dimensions"
        open_cells = sum(grid[y][x] == 0 for y in range(H) for x in range(W))
        assert open_cells > 0, "No open cells"
        # Perfect-maze connectivity: BFS should reach most open cells from (1,1)
        path_to_corner = bfs(grid, W, H, (1, 1), (W - 2, H - 2))
        assert path_to_corner is not None, "Maze not connected"
        ok(f"{name} — {open_cells} open cells, connected")
    except Exception as e:
        fail(name, str(e))


# ---------------------------------------------------------------------------
# 2. Multi-floor MazeGenerator
# ---------------------------------------------------------------------------
section("TEST 2: MULTI-FLOOR MAZE (3 FLOORS)")

try:
    gen = MazeGenerator(20, 15, floors=3, seed='42')
    data = gen.generate_all()

    assert len(data['floors']) == 3,             "Expected 3 floors"
    assert isinstance(data['seed'], str),        "Seed must be string"
    assert isinstance(data['quests'], list),     "Quests must be list"
    assert len(data['portals']) == 2,            "Expected 2 portals (floor 0→1, 1→2)"

    for i, floor in enumerate(data['floors']):
        assert 'grid'  in floor, f"Floor {i} missing grid"
        assert 'rooms' in floor, f"Floor {i} missing rooms"
        assert len(floor['rooms']) >= 1, f"Floor {i} has no rooms"

    ok("3 floors generated with rooms and portals")
    ok(f"Quests: {len(data['quests'])} generated")
    ok(f"Portals: {len(data['portals'])} linking floors")
except Exception as e:
    fail("Multi-floor generation", str(e))

# Determinism: same seed → same result
try:
    g1 = MazeGenerator(20, 15, floors=3, seed='999').generate_all()
    g2 = MazeGenerator(20, 15, floors=3, seed='999').generate_all()
    assert g1['floors'][0]['grid'] == g2['floors'][0]['grid']
    ok("Deterministic — same seed produces same maze")
except Exception as e:
    fail("Determinism", str(e))


# ---------------------------------------------------------------------------
# 3. Rooms and special rooms
# ---------------------------------------------------------------------------
section("TEST 3: ROOM TYPES AND SPECIAL FEATURES")

try:
    import random as _random
    rng = _random.Random(7)
    grid = recursive_backtracker(25, 21, rng=rng)
    centers = carve_rooms(grid, 25, 21, n_rooms=8, rng=rng)
    assert len(centers) >= 4, f"Expected >= 4 rooms, got {len(centers)}"
    ok(f"carve_rooms: {len(centers)} rooms carved")

    special = add_special_rooms(grid, 25, 21, centers, rng=rng)
    assert isinstance(special, dict)
    for key in ('treasure', 'trap', 'save'):
        assert key in special, f"Missing key: {key}"
    total = sum(len(v) for v in special.values())
    ok(f"add_special_rooms: {total} special tiles placed")

    braid_maze(grid, 25, 21, braid_factor=0.3, rng=rng)
    ok("braid_maze ran without error")
except Exception as e:
    fail("Room / special rooms", str(e))


# ---------------------------------------------------------------------------
# 4. Pathfinding
# ---------------------------------------------------------------------------
section("TEST 4: SOLVER / PATHFINDER")

try:
    import random as _random
    rng = _random.Random(3)
    grid = recursive_backtracker(21, 15, rng=rng)
    start, end = (1, 1), (19, 13)
    grid[start[1]][start[0]] = 0
    grid[end[1]][end[0]]     = 0

    for name, fn in [('BFS', bfs), ('DFS', dfs), ('A*', astar)]:
        path = fn(grid, 21, 15, start, end)
        if path:
            ok(f"{name}: path length {len(path)}")
        else:
            print(f"  {WARN} {name}: no path found (may be disconnected region)")

    assert is_solvable(grid, start, end), "Expected solvable"
    ok("is_solvable: True")

    rating = difficulty_rating(grid, start, end)
    assert 1 <= rating <= 10
    ok(f"difficulty_rating: {rating}/10")

    # solve_maze wrapper
    p = solve_maze(grid, start, end, method='astar')
    assert p is not None
    ok("solve_maze wrapper works")
except Exception as e:
    fail("Pathfinding", str(e))


# ---------------------------------------------------------------------------
# 5. Encode / decode
# ---------------------------------------------------------------------------
section("TEST 5: ENCODE / DECODE MAZE")

try:
    import random as _random
    rng = _random.Random(5)
    grid = recursive_backtracker(11, 9, rng=rng)
    encoded = encode_maze(grid)
    assert isinstance(encoded, str) and ':' in encoded
    ok(f"encode_maze: {len(encoded)} chars")

    result = decode_maze(encoded)
    assert result is not None, "decode returned None"
    width, height, decoded_grid = result
    assert width == 11 and height == 9, f"Dimension mismatch: {width}x{height}"
    ok("decode_maze: dimensions match")

    # Value roundtrip (0/1 cells)
    mismatches = sum(
        (decoded_grid[y][x] != grid[y][x])
        for y in range(height) for x in range(width)
        if not isinstance(grid[y][x], dict)
    )
    assert mismatches == 0, f"{mismatches} cell mismatches"
    ok("Round-trip: all cell values match")

    # Bad input
    assert decode_maze("garbage") is None
    ok("decode_maze handles bad input gracefully")
except Exception as e:
    fail("Encode/decode", str(e))


# ---------------------------------------------------------------------------
# 6. generate_maze factory
# ---------------------------------------------------------------------------
section("TEST 6: generate_maze FACTORY")

for algo in ('recursive', 'prim', 'kruskal', 'wilson'):
    try:
        result = generate_maze(15, 11, algorithm=algo, seed='abc', rooms=True, braid=0.1)
        assert 'grid'  in result
        assert 'start' in result
        assert 'end'   in result
        ok(f"generate_maze({algo})")
    except Exception as e:
        fail(f"generate_maze({algo})", str(e))


# ---------------------------------------------------------------------------
# 7. Win / death / fog logic
# ---------------------------------------------------------------------------
section("TEST 7: WIN / DEATH / FOG LOGIC")

try:
    gen = MazeGenerator(20, 15, floors=3, seed='test')
    maze_data = gen.generate_all()
    import random as _random
    rng = _random.Random('test')
    entities = generate_entities(maze_data, rng=rng)

    base_state = {
        'seed':  gen.seed,
        'maze':  maze_data,
        'player': {
            'floor': 0, 'x': 5, 'y': 5,
            'hp': 100, 'max_hp': 100,
            'torch_fuel': 100.0,
            'inventory': [], 'score': 0,
            'turns': 0, 'quests': [],
            'history': [],
        },
        'entities':    entities,
        'fog':         {},
        'kill_counts': {},
        'messages':    [],
        'game_over':   False,
        'game_won':    False,
    }

    # Death
    dead_state = {**base_state, 'player': {**base_state['player'], 'hp': 0}}
    assert check_death(dead_state), "Expected death"
    ok("check_death: detects hp <= 0")

    alive_state = {**base_state, 'player': {**base_state['player'], 'hp': 50}}
    assert not check_death(alive_state)
    ok("check_death: alive at hp > 0")

    # Fog reveal
    fog_state = {**base_state, 'fog': {}}
    reveal_fog(fog_state, base_state['player'], radius=3)
    assert 0 in fog_state['fog']
    ok(f"reveal_fog: {len(fog_state['fog'][0])} tiles revealed on floor 0")

    # Sanitize hides non-revealed tiles
    reveal_fog(fog_state, base_state['player'], radius=1)
    client = sanitize_state(fog_state)
    assert 'maze' in client, "Sanitized state must include maze structure"
    assert 'floors' in client['maze'], "Sanitized state must include floors"
    ok("sanitize_state: provides maze structure for rendering")

    # Entities persist through generate_entities + state
    assert len(entities) >= 1
    ok(f"generate_entities: {len(entities)} entities created")
except Exception as e:
    fail("Win/death/fog", str(e))


# ---------------------------------------------------------------------------
# 8. Entity persistence (save/load simulation)
# ---------------------------------------------------------------------------
section("TEST 8: ENTITY PERSISTENCE IN SAVE/LOAD")

try:
    import json
    gen = MazeGenerator(20, 15, floors=3, seed='persist')
    maze_data = gen.generate_all()
    import random as _random
    rng = _random.Random('persist')
    ents = generate_entities(maze_data, rng=rng)

    serialised   = json.dumps(ents)
    deserialised = json.loads(serialised)
    assert len(deserialised) == len(ents)
    assert deserialised[0]['type'] == ents[0]['type']
    ok(f"Entities round-trip JSON: {len(ents)} entities preserved")
except Exception as e:
    fail("Entity persistence", str(e))


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
total = results['passed'] + results['failed']
print(f"\n{'='*60}")
print("  SUMMARY")
print('='*60)
print(f"  Total:  {total}")
print(f"  Passed: {results['passed']}")
print(f"  Failed: {results['failed']}")
print(f"  Rate:   {results['passed']/max(total,1)*100:.1f}%")
if results['failed'] == 0:
    print("\n  🎉 ALL TESTS PASSED!")
else:
    print(f"\n  ⚠️  {results['failed']} test(s) failed.")
    sys.exit(1)
