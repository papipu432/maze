# 🎮 How to Play: Dungeon Explorer

## Getting Started

### Launch the Game
1. Start the server: `python app.py`
2. Open your browser to `http://localhost:5000`
3. Click "New Game" to begin your adventure

## Controls

### Movement
- **Arrow Keys** or **WASD**: Move up, down, left, right
- **Click on adjacent cells**: Point-and-click movement

### Game Actions
- **Spacebar**: Use item/interact (future feature)
- **M**: Toggle minimap visibility
- **H**: Show/hide help screen
- **P**: Pause game

## Game Mechanics

### 🕯️ Torch System
Your torch is your lifeline in the dark dungeon!

- **Torch Fuel**: Starts at 100% when you enter a Save Area
- **Fuel Decay**: Decreases gradually as you explore
- **Light Radius**: Shrinks as fuel depletes
- **Out of Fuel**: Darkness increases to 70% visibility until you reach a Save Area
- **Save Areas**: Blue-glowing rooms that restore torch to 100%

**Strategy**: Plan your route between Save Areas carefully. Don't venture too far without knowing where the next safe zone is!

### 🗺️ Fog of War
- Unexplored areas are completely hidden
- Recently explored areas fade into darkness
- Your current vision shows what's immediately around you
- Use the minimap to track discovered areas

### 🏆 Scoring System

| Action | Points |
|--------|--------|
| Enter new room | +10 |
| Find Treasure Room | +100 |
| Collect treasure | +50 |
| Trigger Trap Room | -50 |
| Reach exit | +200 |
| Time bonus (fast completion) | +50-150 |
| Step efficiency bonus | +20-100 |

### 🏛️ Room Types

#### Standard Room (Gray)
- Regular navigation space
- No special effects

#### Treasure Room (Green Glow 💚)
- Contains valuable treasures
- Awards bonus points upon entry
- Rare spawn rate

#### Trap Room (Red Glow ❤️‍🔥)
- Dangerous area with traps
- Penalties applied when entered
- Watch for visual cues before entering!

#### Save Area (Blue Glow 💙)
- Safe haven in the dungeon
- Restores torch fuel to 100%
- No penalties can occur here
- Essential for long expeditions

#### Door Systems
- Some rooms have doors between them
- Doors may be locked or unlocked
- Future feature: keys to unlock doors

### 🧭 Minimap
- Shows discovered areas in gray
- Current position marked with arrow
- Fog of war covers unexplored regions
- Toggle with 'M' key

## Winning Strategies

### Early Game
1. **Orient yourself**: Take note of your starting position
2. **Find nearby Save Area**: Locate the nearest blue room
3. **Explore systematically**: Use wall-following or systematic search patterns
4. **Mark mental notes**: Remember locations of treasure rooms

### Mid Game
1. **Manage torch fuel**: Don't let it drop below 30% without heading to a Save Area
2. **Balance risk/reward**: Treasure rooms are worth it, but avoid unnecessary traps
3. **Map efficiently**: Try to discover the entire maze layout

### Late Game
1. **Plan your exit route**: Know how to reach the goal efficiently
2. **Optimize path**: Minimize steps for bonus points
3. **Speed run**: Complete quickly for time bonuses

## Tips & Tricks

💡 **Pro Tips:**
- Save Areas are your best friend - always know where the nearest one is
- Treasure rooms often cluster in certain areas
- Trap rooms usually have visual warning signs
- The minimap is invaluable for navigation
- Practice different maze algorithms for varied experiences

⚠️ **Common Mistakes:**
- Ignoring torch fuel until it's too late
- Rushing into unknown rooms without caution
- Not using the minimap effectively
- Forgetting to plan escape routes

## Difficulty Settings

(To be implemented)
- **Easy**: Larger torch radius, slower decay, fewer traps
- **Normal**: Balanced gameplay
- **Hard**: Smaller torch, faster decay, more traps
- **Nightmare**: Minimal visibility, rapid decay, maximum danger

## Leaderboards

Compete for the best scores:
- Fastest completion times
- Highest point totals
- Most efficient paths (fewest steps)

Good luck, explorer! The dungeon awaits... 🗝️
