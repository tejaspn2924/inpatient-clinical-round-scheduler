from flask import Flask, request, jsonify, send_from_directory
import sqlite3

app = Flask(__name__, static_folder='public')
DB_NAME = 'hospital.db'

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    # Table 1: Patients Directory
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS patients (
            patientId TEXT PRIMARY KEY,
            patientName TEXT,
            wardBed TEXT
        )
    ''')
    # Table 2: Medications & Clinical Rounds linked by patientId
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS medications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patientId TEXT,
            doctor TEXT,
            diet TEXT,
            name TEXT,
            dose TEXT,
            route TEXT,
            slot TEXT,
            meal TEXT,
            notes TEXT,
            administered INTEGER DEFAULT 0
        )
    ''')
    # Pre-seed one sample patient so login works immediately
    cursor.execute('''
        INSERT OR IGNORE INTO patients (patientId, patientName, wardBed)
        VALUES ('IPD-8842', 'Ramesh Rao', 'Ward B - Bed 14')
    ''')
    conn.commit()
    conn.close()

init_db()

@app.route('/')
def serve_frontend():
    return send_from_directory('public', 'index.html')

# POST: Login or Register Patient ID
@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    role = data.get('role')
    patient_id = data.get('patientId', '').strip().upper()
    patient_name = data.get('patientName', '').strip()
    ward_bed = data.get('wardBed', '').strip()
    pin = data.get('pin', '').strip()

    if not patient_id:
        return jsonify({'error': 'Patient ID is required'}), 400

    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM patients WHERE patientId = ?', (patient_id,))
    patient = cursor.fetchone()

    if role == 'doctor':
        if pin != '1234':
            conn.close()
            return jsonify({'error': 'Invalid Doctor PIN (Hint: use 1234)'}), 401
        
        # If patient doesn't exist yet, register them automatically
        if not patient:
            p_name = patient_name if patient_name else f"Patient ({patient_id})"
            w_bed = ward_bed if ward_bed else "General Ward"
            cursor.execute('INSERT INTO patients (patientId, patientName, wardBed) VALUES (?, ?, ?)',
                           (patient_id, p_name, w_bed))
            conn.commit()
            patient = {'patientId': patient_id, 'patientName': p_name, 'wardBed': w_bed}
        else:
            patient = dict(patient)
    else:
        # Patient / Nurse View
        if not patient:
            conn.close()
            return jsonify({'error': f'Patient ID "{patient_id}" not found. Ask Doctor to register first.'}), 404
        patient = dict(patient)

    conn.close()
    return jsonify({'role': role, 'patient': patient})

# GET: Fetch medications for logged-in Patient ID
@app.route('/api/medications/<patient_id>', methods=['GET'])
def get_medications(patient_id):
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM medications WHERE patientId = ?', (patient_id.upper(),))
    rows = cursor.fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])

# POST: Dedicated New Patient Registration
@app.route('/api/register', methods=['POST'])
def register_patient():
    data = request.json
    patient_id = data.get('patientId', '').strip().upper()
    patient_name = data.get('patientName', '').strip()
    ward_bed = data.get('wardBed', '').strip()

    if not patient_id or not patient_name or not ward_bed:
        return jsonify({'error': 'All fields (Patient ID, Name, and Ward/Bed) are required.'}), 400

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM patients WHERE patientId = ?', (patient_id,))
    if cursor.fetchone():
        conn.close()
        return jsonify({'error': f'Patient ID "{patient_id}" already exists. Please use Login.'}), 409

    cursor.execute(
        'INSERT INTO patients (patientId, patientName, wardBed) VALUES (?, ?, ?)',
        (patient_id, patient_name, ward_bed)
    )
    conn.commit()
    conn.close()
    return jsonify({'message': 'Patient registered successfully!', 'patientId': patient_id}), 201

# POST: Add medication in Doctor Round
@app.route('/api/medications', methods=['POST'])
def add_medication():
    data = request.json
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO medications (patientId, doctor, diet, name, dose, route, slot, meal, notes, administered)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
    ''', (
        data.get('patientId').upper(),
        data.get('doctor'),
        data.get('diet'),
        data.get('name'),
        data.get('dose'),
        data.get('route'),
        data.get('slot'),
        data.get('meal'),
        data.get('notes')
    ))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return jsonify({'id': new_id, 'message': 'Saved'}), 201

# PATCH: Toggle administered status
@app.route('/api/medications/<int:med_id>/toggle', methods=['PATCH'])
def toggle_medication(med_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('UPDATE medications SET administered = CASE WHEN administered = 1 THEN 0 ELSE 1 END WHERE id = ?', (med_id,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Updated'})

# DELETE: Remove medication
@app.route('/api/medications/<int:med_id>', methods=['DELETE'])
def delete_medication(med_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM medications WHERE id = ?', (med_id,))
    conn.commit()
    conn.close()
    return jsonify({'message': 'Deleted'})

if __name__ == '__main__':
    print("Server running at http://127.0.0.1:5000")
    app.run(debug=True, port=5000)