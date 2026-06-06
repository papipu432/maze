#!/bin/bash
# Start Dungeon Explorer
echo "Starting Dungeon Explorer..."
echo "Open http://localhost:5000 in your browser"
echo ""
cd "$(dirname "$0")"
pip install flask flask-sqlalchemy --break-system-packages -q 2>/dev/null
python -c "from app import app, db; 
with app.app_context(): db.create_all()
print('Database ready.')"
FLASK_DEBUG=false python app.py
