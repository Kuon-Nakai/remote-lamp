from flask import Flask, render_template, jsonify, request
from typing import Dict, Optional, Any
from socket import socket
from lamp import Lamp
from data_record import CSVDataSource, RecordEntry  # 添加：导入数据记录模块，用于读取操作记录

app = Flask(__name__)

# Reference to lamps dictionary from main.py
_lamps_dict: Optional[Dict[socket, Lamp]] = None
# 添加：数据源引用，用于读取操作记录
_data_src: Optional[CSVDataSource] = None

def set_lamps_dict(lamps_dict: Dict[socket, Lamp]):
    """Set the lamps dictionary reference from main.py"""
    global _lamps_dict
    _lamps_dict = lamps_dict

def set_data_source(data_src: CSVDataSource):
    """设置数据源引用，用于读取操作记录"""
    global _data_src
    _data_src = data_src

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
            
            # 获取最新的 ADC 数据（模拟电压值）
            # adc1q 存储声音传感器数据，adc2q 存储光线传感器数据
            # 数据格式为 tuple[float, int]，其中 float 是时间戳，int 是ADC原始读数
            # ADC配置：12位ADC，最大值4095，参考电压3.3V
            ADC_MAX_VALUE = 4095  # 12位ADC最大值
            ADC_REF_VOLTAGE = 3.3  # 参考电压（V）
            
            adc1_value = None  # 声音传感器电压值
            adc2_value = None  # 光线传感器电压值
            adc1_max = None
            adc1_min = None
            if hasattr(lamp, 'adc1q') and len(lamp.adc1q) > 0:
                # 获取队列中最后一个值（最新的）
                # tuple[0] = float (时间戳)
                # tuple[1] = int (ADC原始读数，0-4095)
                adc_raw = lamp.adc1q[-1][1]  # 取 tuple 中的第二个元素（ADC原始读数）
                # 转换为电压值：电压 = (ADC值 / 4095) * 3.3
                adc1_value = (adc_raw / ADC_MAX_VALUE) * ADC_REF_VOLTAGE
                
                adc_raws = [x[1] for x in lamp.adc1q]
                adc1_max = (max(adc_raws) / ADC_MAX_VALUE) * ADC_REF_VOLTAGE
                adc1_min = (min(adc_raws) / ADC_MAX_VALUE) * ADC_REF_VOLTAGE
            if hasattr(lamp, 'adc2q') and len(lamp.adc2q) > 0:
                adc_raw = lamp.adc2q[-1][1]  # 取 tuple 中的第二个元素（ADC原始读数）
                adc2_value = (adc_raw / ADC_MAX_VALUE) * ADC_REF_VOLTAGE
            
            lamps_list.append({
                'id': id(conn),  # Use connection object id as identifier
                'name': lamp.name if lamp.name else f"Lamp-{addr[0]}",
                'connected': lamp.connected,
                'state': lamp.state,
                'manual': lamp.manual,
                'address': f"{addr[0]}:{addr[1]}" if addr[0] != 'unknown' else 'unknown',
                'mic_state': lamp.mic_state if hasattr(lamp, 'mic_state') else None,
                'ambient_light': lamp.amb_light if hasattr(lamp, 'amb_light') else None,
                'adc1_value': adc1_value,
                'adc1_max_value': adc1_max,
                'adc1_min_value': adc1_min,
                'adc2_value': adc2_value,  # 添加：光线传感器电压值
                'amb_adc_thr': getattr(lamp, 'amb_adc_thr', 3474),
                'mic_adc_thr': getattr(lamp, 'mic_adc_thr', 30),
                'last_note': '',
            })
        except Exception as e:
            continue
        finally:
            lamp.adc1q.clear()
            lamp.adc2q.clear()
    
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
            lamp.sync_request(full_sync=False)
            return jsonify({'status': 'ok', 'message': 'Sensor status requested'})
        elif action == 'set_pwm':
            lamp.set_PWM_duty(float(data.get('value')) / 100)
            return jsonify({'status': 'ok', 'message': 'PWM duty set'})
        elif action == 'set_amb_thr':
            lamp.set_amb_adc_thr(int(data.get('value')))
            return jsonify({'status': 'ok', 'message': '环境光阈值已设置'})
        elif action == 'set_mic_thr':  # 添加：设置声音阈值
            lamp.set_mic_adc_thr(int(data.get('value')))
            return jsonify({'status': 'ok', 'message': '声音阈值已设置'})
        else:
            return jsonify({'error': 'Invalid action'}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/lamp/<int:lamp_id>/records', methods=['GET'])
def get_lamp_records(lamp_id):
    """获取指定设备的最近操作记录"""
    if _data_src is None:
        return jsonify({'records': []})
    
    # 从查询参数获取要读取的记录数量，默认10条
    n = request.args.get('n', 10, type=int)
    records = _data_src.read(n)
    
    # 将记录转换为字典格式返回
    records_list = []
    for record in records:
        records_list.append({
            'event': record.event,      # 事件类型（如 state_on, state_off）
            'note': record.note,        # 备注信息
            'timestamp': record.timestamp,  # 时间戳（Unix时间）
        })
    
    return jsonify({'records': records_list})

def run(host:str = '0.0.0.0', port:int = 5000):
    app.run(host, port, debug=False, use_reloader=False)

if __name__ == '__main__':
    run()
