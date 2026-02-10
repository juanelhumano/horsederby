import os
from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, join_room, leave_room
import random

# Configuración inicial
app = Flask(__name__, template_folder='.')
app.config['SECRET_KEY'] = 'secret_key_secreta_para_cifrado'

# Configuración para permitir conexiones desde cualquier origen (CORS)
# Importante para evitar problemas en producción
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

# Estado del juego (en memoria)
# Estructura: rooms[room_id] = { 'state': 'waiting', 'players': { sid: { 'name': 'Juan', 'score': 0, 'color': '#Hex' } } }
rooms = {}

# Colores para los caballos
HORSE_COLORS = [
    '#FF5733', '#33FF57', '#3357FF', '#F333FF', 
    '#33FFF5', '#FF3333', '#FFFF33', '#8e44ad'
]

@app.route('/')
def index():
    """Sirve el archivo HTML del juego."""
    return render_template('index.html')

@socketio.on('join_game')
def handle_join(data):
    username = data.get('username')
    room = data.get('room')
    
    if not username or not room:
        return

    join_room(room)
    
    if room not in rooms:
        rooms[room] = {'state': 'waiting', 'players': {}}
    
    # Limite de 8 jugadores
    if len(rooms[room]['players']) >= 8:
        emit('error', {'msg': 'La sala está llena (máx 8)'}, to=request.sid)
        return

    # Asignar color y estado inicial
    player_id = request.sid
    color = HORSE_COLORS[len(rooms[room]['players']) % len(HORSE_COLORS)]
    
    rooms[room]['players'][player_id] = {
        'name': username,
        'score': 0,
        'color': color,
        'finished': False
    }

    # Notificar a todos en la sala la lista actualizada
    emit_room_update(room)

@socketio.on('start_game')
def handle_start(data):
    room = data.get('room')
    if room in rooms and rooms[room]['state'] == 'waiting':
        rooms[room]['state'] = 'playing'
        # Resetear puntajes por si acaso
        for pid in rooms[room]['players']:
            rooms[room]['players'][pid]['score'] = 0
            rooms[room]['players'][pid]['finished'] = False
            
        emit('game_started', {}, room=room)

@socketio.on('throw_ball')
def handle_throw(data):
    room = data.get('room')
    power = data.get('power') # Valor esperado: 10, 20, 30, o 50
    
    if room in rooms and rooms[room]['state'] == 'playing':
        player = rooms[room]['players'].get(request.sid)
        if player and not player['finished']:
            player['score'] += power
            
            # Meta del juego (ejemplo: 1000 puntos)
            GOAL = 1000
            
            if player['score'] >= GOAL:
                player['score'] = GOAL
                player['finished'] = True
                emit('player_won', {'name': player['name']}, room=room)
                rooms[room]['state'] = 'finished'
            
            # Enviar actualización de posiciones a todos
            emit('update_positions', rooms[room]['players'], room=room)

@socketio.on('disconnect')
def handle_disconnect():
    # Buscar en qué sala estaba el jugador y eliminarlo
    for room_id, room_data in rooms.items():
        if request.sid in room_data['players']:
            del room_data['players'][request.sid]
            leave_room(room_id)
            if len(room_data['players']) == 0:
                del rooms[room_id] # Borrar sala si vacía
            else:
                emit_room_update(room_id)
            break

def emit_room_update(room):
    if room in rooms:
        # Convertir diccionario a lista para el frontend
        players_list = []
        for pid, p_data in rooms[room]['players'].items():
            players_list.append({
                'id': pid,
                'name': p_data['name'],
                'score': p_data['score'],
                'color': p_data['color'],
                'is_host': list(rooms[room]['players'].keys())[0] == pid # El primero es host
            })
        emit('room_update', {'players': players_list, 'is_host': False}, room=room)

if __name__ == '__main__':
    socketio.run(app, debug=True)
