# 🧙‍♂️ Dungeon Explorer: A Roguelike Maze Adventure

A feature-rich, browser-based roguelike maze game with dynamic lighting, procedural generation, and strategic gameplay elements.

## ✨ Features

### Core Gameplay
- **Procedural Maze Generation**: Multiple algorithms (Recursive Backtracker, Prim's, Kruskal's, Wilson's)
- **Dynamic Lighting System**: Torch mechanic with limited fuel that degrades over time
- **Fog of War**: Unexplored areas remain hidden until discovered
- **Minimap**: Real-time minimap with fog-of-war visualization

### Advanced Room Types
- **Treasure Rooms**: Bonus point opportunities (green glow)
- **Trap Rooms**: Hazardous areas that reduce points (red glow)
- **Save Areas**: Safe zones that restore torch fuel to 100%
- **Standard Rooms**: Regular navigation spaces
- **Door Systems**: Locked/unlocked doors between certain rooms

### Scoring System
- Points awarded for exploration and treasure collection
- Penalties for triggering traps
- Time and step efficiency bonuses
- Leaderboard integration

### Visual Effects
- Dynamic torch light radius that shrinks as fuel depletes
- Darkness intensifies (70%) when torch runs out until next save area
- Color-coded room types for easy identification
- Smooth animations for movement and lighting

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- pip package manager

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd dungeon-explorer
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Run the application:
```bash
python app.py
```

4. Open your browser and navigate to `http://localhost:5000`

## 🎮 How to Play

See [HOWTO.md](HOWTO.md) for detailed gameplay instructions.

## 📖 Documentation

See [WIKI.md](WIKI.md) for comprehensive documentation on game mechanics, algorithms, and technical details.

## 🛠️ Technologies Used

- **Backend**: Flask, Flask-SQLAlchemy
- **Frontend**: HTML5 Canvas, JavaScript (ES6+)
- **Database**: SQLite
- **Maze Algorithms**: Recursive Backtracker, Prim's, Kruskal's, Wilson's

## 📝 License

MIT License

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.
