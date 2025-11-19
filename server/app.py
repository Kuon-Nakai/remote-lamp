from flask import Flask, render_template, jsonify, request
from typing import Dict, Optional, Any
from socket import socket
from lamp import Lamp

app = Flask(__name__)

# Reference to lamps dictionary from main.py
_lamps_dict: Optional[Dict[socket, Lamp]] = None

def set_lamps_dict(lamps_dict: Dict[socket, Lamp]):
    """Set the lamps dictionary reference from main.py"""
    global _lamps_dict
    _lamps_dict = lamps_dict

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/ping')
def ping():
    return jsonify({'status': 'ok', 'message': 'pong'})

@app.route('/api/lamps')
def get_lamps():
    """Get list of all connected lamps"""
    if _lamps_dict is None:
        return jsonify({'lamps': []})
    
    lamps_list = []
    for conn, lamp in _lamps_dict.items():
        try:
            # Get connection address info
            addr = conn.getpeername() if hasattr(conn, 'getpeername') else ('unknown', 0)
            lamps_list.append({
                'id': id(conn),  # Use connection object id as identifier
                'name': lamp.name if lamp.name else f"Lamp-{addr[0]}",
                'connected': lamp.connected,
                'state': lamp.state,
                'manual': lamp.manual,
                'address': f"{addr[0]}:{addr[1]}" if addr[0] != 'unknown' else 'unknown',
                # 'last_note': lamp.last_note if hasattr(lamp, 'last_note') else '',
                # 'mic_state': lamp.mic_state if hasattr(lamp, 'mic_state') else None,
                # 'ambient_light': lamp.ambient_light if hasattr(lamp, 'ambient_light') else None,
                'last_note': '',
                'mic_state': None,
                'ambient_light': None
            })
        except Exception as e:
            continue
    
    return jsonify({'lamps': lamps_list})

@app.route('/api/lamp/<int:lamp_id>/control', methods=['POST'])
def control_lamp(lamp_id):
    """Control a lamp: switch, mode, or trigger"""
    if _lamps_dict is None:
        return jsonify({'error': 'No lamps available'}), 404
    
    # Find lamp by connection id
    lamp = None
    for conn, l in _lamps_dict.items():
        if id(conn) == lamp_id:
            lamp = l
            break
    
    if lamp is None:
        return jsonify({'error': 'Lamp not found'}), 404
    
    if not lamp.connected:
        return jsonify({'error': 'Lamp not connected'}), 400
    
    data = request.get_json()
    action = data.get('action')
    
    try:
        if action == 'switch_on':
            lamp.force_set(True)
            return jsonify({'status': 'ok', 'message': 'Lamp turned on'})
        elif action == 'switch_off':
            lamp.force_set(False)
            return jsonify({'status': 'ok', 'message': 'Lamp turned off'})
        elif action == 'auto_mode':
            lamp.auto_mode()
            return jsonify({'status': 'ok', 'message': 'Switched to auto mode'})
        elif action == 'manual_mode':
            lamp.force_set(lamp.state)  # Keep current state but switch to manual
            return jsonify({'status': 'ok', 'message': 'Switched to manual mode'})
        elif action == 'trigger':
            lamp.trigger()
            return jsonify({'status': 'ok', 'message': 'Trigger sent'})
        elif action == 'request_sensors':
            # lamp.request_sensor_status()
            return jsonify({'status': 'ok', 'message': 'Sensor status requested'})
        else:
            return jsonify({'error': 'Invalid action'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def run(host:str = '0.0.0.0', port:int = 5000):
    app.run(host, port, debug=False, use_reloader=False)

if __name__ == '__main__':
    run()
