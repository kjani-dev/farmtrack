from flask import Flask, render_template, request, redirect, url_for, Response, session, send_from_directory
from datetime import datetime
import json
import re
import os
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import io

app = Flask(__name__)
app.secret_key = 'farmtrack-dev-secret-change-later'

USERS_FILE = '/home/farmtrackdev/farmtrack/data/users.json'
DATA_DIR = '/home/farmtrackdev/farmtrack/data'

def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_users(users):
    with open(USERS_FILE, 'w') as f:
        json.dump(users, f)

def user_data_file(username):
    return f'{DATA_DIR}/entries_{username}.json'

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username'].strip().lower()
        password = request.form['password']
        users = load_users()
        if username in users:
            return render_template('signup.html', error='That username is already taken.')
        users[username] = generate_password_hash(password)
        save_users(users)
        session['username'] = username
        return redirect(url_for('dashboard'))
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username'].strip().lower()
        password = request.form['password']
        users = load_users()
        if username not in users or not check_password_hash(users[username], password):
            return render_template('login.html', error='Incorrect username or password.')
        session['username'] = username
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))

@app.route('/')
@login_required
def dashboard():
    return render_template('dashboard.html')

@app.route('/log', methods=['GET', 'POST'])
@login_required
def log_cost():
    data_file = user_data_file(session['username'])
    if request.method == 'POST':
        batch_fields = request.form.getlist('batch_fields')
        if batch_fields:
            crop_type = request.form.get('crop_type', '')
            if crop_type == '__custom__':
                crop_type = request.form.get('custom_crop_type', '').strip()
            input_type = request.form['input_type']
            if input_type == '__custom__':
                input_type = request.form.get('custom_input_type', '').strip()
            quantity = request.form.get('quantity', '')
            quantity_unit = request.form.get('quantity_unit', '')
            herbicide_group = request.form.get('herbicide_group', '')
            if herbicide_group == '__custom__':
                herbicide_group = request.form.get('custom_herbicide_group', '').strip()
            crop_year = request.form.get('crop_year', '').strip()
            if crop_year == '__custom__':
                crop_year = request.form.get('custom_crop_year', '').strip()
            date = request.form['date']
            rate_per_acre = float(request.form.get('cost', 0) or 0)
            if os.path.exists(data_file):
                with open(data_file, 'r') as f:
                    entries = json.load(f)
            else:
                entries = []
            field_acres_lookup = {}
            for e in entries:
                field_acres_lookup[e['field_name']] = e['acres']
            for fname in batch_fields:
                facres = field_acres_lookup.get(fname, '0')
                try:
                    total_cost = round(rate_per_acre * float(facres), 2)
                except ValueError:
                    total_cost = 0
                entries.append({
                    'field_name': fname,
                    'acres': facres,
                    'crop_type': crop_type,
                    'input_type': input_type,
                    'cost': str(total_cost),
                    'quantity': quantity,
                    'quantity_unit': quantity_unit,
                    'herbicide_group': herbicide_group,
                    'crop_year': crop_year,
                    'date': date
                })
            with open(data_file, 'w') as f:
                json.dump(entries, f)
            return redirect(url_for('dashboard'))
        field_name = request.form['field_name']
        if field_name == '__new__':
            field_name = request.form['new_field_name'].strip()
        input_type = request.form['input_type']
        if input_type == '__custom__':
            input_type = request.form.get('custom_input_type', '').strip()
        crop_year = request.form.get('crop_year', '').strip()
        if crop_year == '__custom__':
            crop_year = request.form.get('custom_crop_year', '').strip()
        crop_type = request.form.get('crop_type', '')
        if crop_type == '__custom__':
            crop_type = request.form.get('custom_crop_type', '').strip()
        herbicide_group = request.form.get('herbicide_group', '')
        if herbicide_group == '__custom__':
            herbicide_group = request.form.get('custom_herbicide_group', '').strip()
        entry = {
            'field_name': field_name,
            'acres': request.form['acres'],
            'crop_type': crop_type,
            'input_type': input_type,
            'cost': request.form['cost'],
            'quantity': request.form.get('quantity', ''),
            'quantity_unit': request.form.get('quantity_unit', ''),
            'herbicide_group': herbicide_group,
            'crop_year': crop_year,
            'date': request.form['date']
        }
        if os.path.exists(data_file):
            with open(data_file, 'r') as f:
                entries = json.load(f)
        else:
            entries = []
        entries.append(entry)
        with open(data_file, 'w') as f:
            json.dump(entries, f)
        return redirect(url_for('dashboard'))
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
        existing_fields = sorted(set(
            (e['field_name'], e['acres']) for e in entries
        ), key=lambda x: (0, int(re.search(r'\d+', x[0]).group())) if re.search(r'\d+', x[0]) else (1, x[0]))
    else:
        existing_fields = []
    hidden_file = f'{DATA_DIR}/hidden_fields_{session["username"]}.json'
    if os.path.exists(hidden_file):
        with open(hidden_file, 'r') as f:
            hidden_fields = json.load(f)
    else:
        hidden_fields = []
    existing_fields = [f for f in existing_fields if f[0] not in hidden_fields]
    return render_template('log_cost.html', existing_fields=existing_fields, current_year=datetime.now().year)

@app.route('/view')
@login_required
def view_costs():
    data_file = user_data_file(session['username'])
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []
    fields = {}
    for real_index, entry in enumerate(entries):
        name = entry['field_name']
        if name not in fields:
            fields[name] = {'acres': entry['acres'], 'crop_type': '', 'costs': []}
        if entry.get('crop_type'):
            fields[name]['crop_type'] = entry['crop_type']
        fields[name]['costs'].append({
            'input_type': entry['input_type'],
            'cost': float(entry['cost']),
            'date': entry['date'],
            'quantity': entry.get('quantity', ''),
            'herbicide_group': entry.get('herbicide_group', ''),
            'crop_year': entry.get('crop_year') or entry['date'][:4],
            'real_index': real_index
        })
    hidden_file = f'{DATA_DIR}/hidden_fields_{session["username"]}.json'
    if os.path.exists(hidden_file):
        with open(hidden_file, 'r') as f:
            hidden_fields = json.load(f)
    else:
        hidden_fields = []
    return render_template('view_costs.html', fields=fields, hidden_fields=hidden_fields)

@app.route('/fields/hide', methods=['POST'])
@login_required
def hide_field():
    hidden_file = f'{DATA_DIR}/hidden_fields_{session["username"]}.json'
    field_name = request.form.get('field_name', '')
    if os.path.exists(hidden_file):
        with open(hidden_file, 'r') as f:
            hidden_fields = json.load(f)
    else:
        hidden_fields = []
    if field_name and field_name not in hidden_fields:
        hidden_fields.append(field_name)
    with open(hidden_file, 'w') as f:
        json.dump(hidden_fields, f)
    return redirect(url_for('view_costs'))

@app.route('/fields/unhide', methods=['POST'])
@login_required
def unhide_field():
    hidden_file = f'{DATA_DIR}/hidden_fields_{session["username"]}.json'
    field_name = request.form.get('field_name', '')
    if os.path.exists(hidden_file):
        with open(hidden_file, 'r') as f:
            hidden_fields = json.load(f)
    else:
        hidden_fields = []
    hidden_fields = [f for f in hidden_fields if f != field_name]
    with open(hidden_file, 'w') as f:
        json.dump(hidden_fields, f)
    return redirect(url_for('view_costs'))

def load_grain_prices(username):
    price_file = f'{DATA_DIR}/grainprices_{username}.json'
    if os.path.exists(price_file):
        with open(price_file, 'r') as f:
            return json.load(f)
    return {}

@app.route('/summary')
@login_required
def summary():
    data_file = user_data_file(session['username'])
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []
    fields = {}
    for entry in entries:
        name = entry['field_name']
        if name not in fields:
            fields[name] = {'acres': float(entry['acres']), 'crop_type': '', 'total_cost': 0}
        if entry.get('crop_type'):
            fields[name]['crop_type'] = entry['crop_type']
        fields[name]['total_cost'] += float(entry['cost'])

    grain_prices = load_grain_prices(session['username'])
    for field in fields.values():
        field['cost_per_acre'] = field['total_cost'] / field['acres']
        price = grain_prices.get(field['crop_type']) if field['crop_type'] else None
        if price:
            field['grain_price'] = price
            field['breakeven_yield'] = field['cost_per_acre'] / price
        else:
            field['grain_price'] = None
            field['breakeven_yield'] = None
    input_total = sum(f['total_cost'] for f in fields.values())

    fixed_file = f'{DATA_DIR}/fixedcosts_{session["username"]}.json'
    if os.path.exists(fixed_file):
        with open(fixed_file, 'r') as f:
            fixed_entries = json.load(f)
    else:
        fixed_entries = []
    fixed_total = sum(float(e['cost']) for e in fixed_entries)

    grand_total = input_total + fixed_total
    return render_template('summary.html', fields=fields, grand_total=grand_total, input_total=input_total, fixed_total=fixed_total, grain_prices=grain_prices)

@app.route('/summary/set-price', methods=['POST'])
@login_required
def set_grain_price():
    crop_type = request.form.get('crop_type', '').strip()
    price_raw = request.form.get('price', '').strip()
    if crop_type and price_raw:
        try:
            price = float(price_raw)
        except ValueError:
            price = None
        if price and price > 0:
            price_file = f'{DATA_DIR}/grainprices_{session["username"]}.json'
            prices = load_grain_prices(session['username'])
            prices[crop_type] = price
            with open(price_file, 'w') as f:
                json.dump(prices, f)
    return redirect(url_for('summary'))

@app.route('/delete/<int:index>')
@login_required
def delete_entry(index):
    data_file = user_data_file(session['username'])
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []
    if 0 <= index < len(entries):
        entries.pop(index)
    with open(data_file, 'w') as f:
        json.dump(entries, f)
    return redirect(url_for('view_costs'))

@app.route('/edit/<int:index>', methods=['GET', 'POST'])
@login_required
def edit_entry(index):
    data_file = user_data_file(session['username'])
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []
    if request.method == 'POST':
        input_type = request.form['input_type']
        if input_type == '__custom__':
            input_type = request.form.get('custom_input_type', '').strip()

        crop_type = request.form.get('crop_type', '')
        if crop_type == '__custom_crop__':
            crop_type = request.form.get('custom_crop_type', '').strip()

        herbicide_group = request.form.get('herbicide_group', '')
        if herbicide_group == '__custom_herb__':
            herbicide_group = request.form.get('custom_herbicide_group', '').strip()

        entries[index] = {
            'field_name': request.form['field_name'],
            'acres': request.form['acres'],
            'crop_type': crop_type,
            'input_type': input_type,
            'cost': request.form['cost'],
            'quantity': request.form.get('quantity', ''),
            'quantity_unit': request.form.get('quantity_unit', ''),
            'herbicide_group': herbicide_group,
            'date': request.form['date']
        }
        with open(data_file, 'w') as f:
            json.dump(entries, f)
        return redirect(url_for('view_costs'))
    entry = entries[index]
    known_types = ['Seed','46-0-0 (Urea — Nitrogen)','82-0-0 (NH3 — Nitrogen)','28-0-0 (Liquid — Nitrogen)','11-52-0 (MAP — Phosphate)','0-0-60 (Potash)','20.5-0-0-24 (Sulphur)','MES S15 (13-33-0-15)','Herbicide','Fungicide','Insecticide','PPE',"Labour (Arm's Length)",'Crop Insurance Premium','Fuel & Oil','Equipment Repairs','Custom Work']
    entry['is_custom_input'] = entry.get('input_type') not in known_types
    known_herb_groups = ['Group 1','Group 2','Group 4','Group 6','Group 9','Group 10','Group 14','Group 15','Group 27']
    herb_val = entry.get('herbicide_group', '')
    entry['is_custom_herbicide'] = bool(herb_val) and herb_val not in known_herb_groups

    known_crops = ['Wheat','Canola','Barley','Corn','Soybeans','Oats','Flax','Sunflowers']
    crop_val = entry.get('crop_type', '')
    entry['is_custom_crop'] = bool(crop_val) and crop_val not in known_crops

    return render_template('edit_entry.html', entry=entry, index=index)

@app.route('/equipment', methods=['GET', 'POST'])
@login_required
def equipment():
    data_file = f'{DATA_DIR}/equipment_{session["username"]}.json'
    if request.method == 'POST':
        equipment_type = request.form.get('equipment_type', '')
        if equipment_type == '__custom__':
            equipment_type = request.form.get('custom_equipment_type', '').strip()
        entry = {
            'name': request.form['name'],
            'equipment_type': equipment_type,
            'model': request.form.get('model', ''),
            'year': request.form.get('year', ''),
            'serial_number': request.form.get('serial_number', '')
        }
        if os.path.exists(data_file):
            with open(data_file, 'r') as f:
                equip_list = json.load(f)
        else:
            equip_list = []
        entry['id'] = max((e['id'] for e in equip_list), default=-1) + 1
        equip_list.append(entry)
        with open(data_file, 'w') as f:
            json.dump(equip_list, f)
        return redirect(url_for('equipment'))
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            equip_list = json.load(f)
    else:
        equip_list = []
    return render_template('equipment.html', equip_list=equip_list)

@app.route('/equipment/<int:equip_id>/parts')
@login_required
def equipment_parts(equip_id):
    equip_file = f'{DATA_DIR}/equipment_{session["username"]}.json'
    parts_file = f'{DATA_DIR}/equipment_parts_{session["username"]}.json'
    if os.path.exists(equip_file):
        with open(equip_file, 'r') as f:
            equip_list = json.load(f)
    else:
        equip_list = []
    equip = next((e for e in equip_list if e['id'] == equip_id), None)
    if not equip:
        return redirect(url_for('equipment'))
    if os.path.exists(parts_file):
        with open(parts_file, 'r') as f:
            all_parts = json.load(f)
    else:
        all_parts = []
    indexed = list(enumerate(all_parts))
    filters = [dict(p, real_index=i) for i, p in indexed if p.get('equip_id') == equip_id and p.get('category') == 'filter']
    belts = [dict(p, real_index=i) for i, p in indexed if p.get('equip_id') == equip_id and p.get('category') == 'belt']
    settings = [dict(p, real_index=i) for i, p in indexed if p.get('equip_id') == equip_id and p.get('category') == 'setting']
    return render_template('equipment_parts.html', equip=equip, filters=filters, belts=belts, settings=settings)

@app.route('/equipment/<int:equip_id>/parts/add', methods=['POST'])
@login_required
def equipment_parts_add(equip_id):
    parts_file = f'{DATA_DIR}/equipment_parts_{session["username"]}.json'
    if os.path.exists(parts_file):
        with open(parts_file, 'r') as f:
            all_parts = json.load(f)
    else:
        all_parts = []
    category = request.form.get('category', '')
    if category == 'filter':
        entry = {
            'equip_id': equip_id,
            'category': 'filter',
            'filter_type': request.form.get('filter_type', '').strip(),
            'brand': request.form.get('brand', '').strip(),
            'part_number': request.form.get('part_number', '').strip()
        }
    elif category == 'belt':
        entry = {
            'equip_id': equip_id,
            'category': 'belt',
            'belt_name': request.form.get('belt_name', '').strip(),
            'part_number': request.form.get('belt_part_number', '').strip()
        }
    elif category == 'setting':
        entry = {
            'equip_id': equip_id,
            'category': 'setting',
            'crop_type': request.form.get('crop_type', '').strip(),
            'cylinder': request.form.get('cylinder', '').strip(),
            'fan': request.form.get('fan', '').strip(),
            'concave': request.form.get('concave', '').strip(),
            'sieve': request.form.get('sieve', '').strip()
        }
    else:
        return redirect(url_for('equipment_parts', equip_id=equip_id))
    all_parts.append(entry)
    with open(parts_file, 'w') as f:
        json.dump(all_parts, f)
    return redirect(url_for('equipment_parts', equip_id=equip_id))

@app.route('/equipment/<int:equip_id>/parts/delete/<int:index>')
@login_required
def equipment_parts_delete(equip_id, index):
    parts_file = f'{DATA_DIR}/equipment_parts_{session["username"]}.json'
    if os.path.exists(parts_file):
        with open(parts_file, 'r') as f:
            all_parts = json.load(f)
        if 0 <= index < len(all_parts):
            all_parts.pop(index)
        with open(parts_file, 'w') as f:
            json.dump(all_parts, f)
    return redirect(url_for('equipment_parts', equip_id=equip_id))

@app.route('/equipment/<int:equip_id>')
@login_required
def equipment_detail(equip_id):
    equip_file = f'{DATA_DIR}/equipment_{session["username"]}.json'
    maint_file = f'{DATA_DIR}/maintenance_{session["username"]}.json'

    if os.path.exists(equip_file):
        with open(equip_file, 'r') as f:
            equip_list = json.load(f)
    else:
        equip_list = []
    equip = next((e for e in equip_list if e['id'] == equip_id), None)
    if not equip:
        return redirect(url_for('equipment'))

    if os.path.exists(maint_file):
        with open(maint_file, 'r') as f:
            all_maint = json.load(f)
    else:
        all_maint = []
    maint_records = [m for i, m in enumerate(all_maint) if m['equipment_id'] == equip_id]
    for i, m in enumerate(all_maint):
        m['real_index'] = i
    maint_records = [m for m in all_maint if m['equipment_id'] == equip_id]

    return render_template('equipment_detail.html', equip=equip, maint_records=maint_records)

@app.route('/equipment/<int:equip_id>/delete')
@login_required
def delete_equipment(equip_id):
    equip_file = f'{DATA_DIR}/equipment_{session["username"]}.json'
    maint_file = f'{DATA_DIR}/maintenance_{session["username"]}.json'

    if os.path.exists(equip_file):
        with open(equip_file, 'r') as f:
            equip_list = json.load(f)
        equip_list = [e for e in equip_list if e['id'] != equip_id]
        with open(equip_file, 'w') as f:
            json.dump(equip_list, f)

    if os.path.exists(maint_file):
        with open(maint_file, 'r') as f:
            all_maint = json.load(f)
        all_maint = [m for m in all_maint if m['equipment_id'] != equip_id]
        with open(maint_file, 'w') as f:
            json.dump(all_maint, f)

    return redirect(url_for('equipment'))

@app.route('/equipment/<int:equip_id>/log', methods=['POST'])
@login_required
def log_maintenance(equip_id):
    maint_file = f'{DATA_DIR}/maintenance_{session["username"]}.json'
    if os.path.exists(maint_file):
        with open(maint_file, 'r') as f:
            all_maint = json.load(f)
    else:
        all_maint = []
    service_type = request.form['service_type']
    if service_type == '__custom__':
        service_type = request.form.get('custom_service_type', '').strip()
    part_brand = request.form.get('part_brand', '')
    if part_brand == '__custom__':
        part_brand = request.form.get('custom_part_brand', '').strip()
    entry = {
        'equipment_id': equip_id,
        'service_type': service_type,
        'hours': request.form.get('hours', ''),
        'date': request.form['date'],
        'notes': request.form.get('notes', ''),
        'part_brand': part_brand,
        'part_number': request.form.get('part_number', '') or request.form.get('belt_number', ''),
        'belt_type': request.form.get('belt_type', ''),
        'belt_custom_name': request.form.get('belt_custom_name', '')
    }
    all_maint.append(entry)
    with open(maint_file, 'w') as f:
        json.dump(all_maint, f)
    return redirect(url_for('equipment_detail', equip_id=equip_id))

@app.route('/equipment/<int:equip_id>/delete-log/<int:index>')
@login_required
def delete_maintenance(equip_id, index):
    maint_file = f'{DATA_DIR}/maintenance_{session["username"]}.json'
    if os.path.exists(maint_file):
        with open(maint_file, 'r') as f:
            all_maint = json.load(f)
        if 0 <= index < len(all_maint):
            all_maint.pop(index)
        with open(maint_file, 'w') as f:
            json.dump(all_maint, f)
    return redirect(url_for('equipment_detail', equip_id=equip_id))

@app.route('/bins', methods=['GET', 'POST'])
@login_required
def bins():
    data_file = f'{DATA_DIR}/bins_{session["username"]}.json'
    if request.method == 'POST':
        crop_type = request.form.get('crop_type', '')
        if crop_type == '__custom_bin_crop__':
            crop_type = request.form.get('custom_bin_crop', '').strip()
        entry = {
            'bin_name': request.form['bin_name'],
            'crop_type': crop_type,
            'bushels': request.form['bushels'],
            'moisture': request.form.get('moisture', ''),
            'date': request.form['date'],
            'notes': request.form.get('notes', '').strip()
        }
        if os.path.exists(data_file):
            with open(data_file, 'r') as f:
                entries = json.load(f)
        else:
            entries = []
        entries.append(entry)
        with open(data_file, 'w') as f:
            json.dump(entries, f)
        capacity_val = request.form.get('capacity', '').strip()
        if capacity_val:
            capacity_file = f'{DATA_DIR}/bin_capacity_{session["username"]}.json'
            if os.path.exists(capacity_file):
                with open(capacity_file, 'r') as f:
                    bin_capacity = json.load(f)
            else:
                bin_capacity = {}
            bin_capacity[entry['bin_name']] = float(capacity_val)
            with open(capacity_file, 'w') as f:
                json.dump(bin_capacity, f)
        return redirect(url_for('bins'))
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []
    for i, e in enumerate(entries):
        e['real_index'] = i
        try:
            m = float(e.get('moisture', 0))
            e['moisture_safe'] = 14.5 <= m <= 15.5
        except (ValueError, TypeError):
            e['moisture_safe'] = None
    capacity_file = f'{DATA_DIR}/bin_capacity_{session["username"]}.json'
    if os.path.exists(capacity_file):
        with open(capacity_file, 'r') as f:
            bin_capacity = json.load(f)
    else:
        bin_capacity = {}

    latest_by_bin = {}
    for e in entries:
        name = e['bin_name']
        if name not in latest_by_bin or e['date'] >= latest_by_bin[name]['date']:
            latest_by_bin[name] = e

    bin_status = []
    for name, e in latest_by_bin.items():
        capacity = bin_capacity.get(name)
        bushels = float(e['bushels'])
        fill_pct = (bushels / capacity * 100) if capacity else None
        bin_status.append({
            'name': name,
            'crop_type': e.get('crop_type', ''),
            'bushels': bushels,
            'capacity': capacity,
            'fill_pct': fill_pct,
            'date': e['date']
        })
    def _bin_sort_key(s):
        import re
        return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', s)]
    bin_status.sort(key=lambda b: _bin_sort_key(b['name']))

    total_bushels = sum(b['bushels'] for b in bin_status)
    return render_template('bins.html', entries=entries, total_bushels=total_bushels, bin_status=bin_status)

@app.route('/bins/set-capacity', methods=['POST'])
@login_required
def set_bin_capacity():
    capacity_file = f'{DATA_DIR}/bin_capacity_{session["username"]}.json'
    bin_name = request.form.get('bin_name', '')
    capacity = request.form.get('capacity', '')
    if os.path.exists(capacity_file):
        with open(capacity_file, 'r') as f:
            bin_capacity = json.load(f)
    else:
        bin_capacity = {}
    if bin_name and capacity:
        try:
            bin_capacity[bin_name] = float(capacity)
        except ValueError:
            pass
    with open(capacity_file, 'w') as f:
        json.dump(bin_capacity, f)
    return redirect(url_for('bins'))

BACKUP_SECRET = 'kj-ft-bkp-9284716-winnipeg'

@app.route('/system/run-backup')
def run_backup():
    import shutil
    if request.args.get('key', '') != BACKUP_SECRET:
        return "Forbidden", 403
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_dir = f'{DATA_DIR}/../backups'
    os.makedirs(backup_dir, exist_ok=True)
    shutil.make_archive(f'{backup_dir}/data_backup_{timestamp}', 'zip', DATA_DIR)
    existing = sorted(os.listdir(backup_dir))
    while len(existing) > 14:
        os.remove(os.path.join(backup_dir, existing.pop(0)))
    return "Backup created", 200

@app.route('/system/download-backup')
@login_required
def download_backup():
    if session.get('username') != 'kunj':
        return "Forbidden", 403
    backup_dir = f'{DATA_DIR}/../backups'
    if not os.path.exists(backup_dir) or not os.listdir(backup_dir):
        return "No backups yet", 404
    latest = sorted(os.listdir(backup_dir))[-1]
    return send_from_directory(backup_dir, latest, as_attachment=True)

@app.route('/bins/export', methods=['GET', 'POST'])
@login_required
def export_bins():
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
    if request.method == 'GET':
        return render_template('export_bins_options.html')
    data_file = f'{DATA_DIR}/bins_{session["username"]}.json'
    capacity_file = f'{DATA_DIR}/bin_capacity_{session["username"]}.json'
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []
    if os.path.exists(capacity_file):
        with open(capacity_file, 'r') as f:
            bin_capacity = json.load(f)
    else:
        bin_capacity = {}
    latest_by_bin = {}
    for e in entries:
        name = e['bin_name']
        if name not in latest_by_bin or e['date'] >= latest_by_bin[name]['date']:
            latest_by_bin[name] = e
    header_fill = PatternFill(start_color='2C5F2E', end_color='2C5F2E', fill_type='solid')
    header_font_white = Font(name='Arial', bold=True, size=10, color='FFFFFF')
    thin = Side(style='thin', color='CCCCCC')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    headers = ['Bin Name', 'Crop Type', 'Bushels', 'Capacity (bu)', '% Full', 'Moisture (%)', 'Last Checked']
    mode = request.form.get('mode', 'new')
    uploaded = request.files.get('existing_file')
    if mode == 'update' and uploaded and uploaded.filename:
        wb = openpyxl.load_workbook(uploaded)
        if 'Grain Bins' in wb.sheetnames:
            ws = wb['Grain Bins']
        else:
            ws = wb.create_sheet('Grain Bins')
            for col, label in enumerate(headers, start=1):
                cell = ws.cell(row=1, column=col, value=label)
                cell.font = header_font_white
                cell.fill = header_fill
                cell.border = border
        existing_rows = {}
        for r in range(2, ws.max_row + 1):
            name_cell = ws.cell(row=r, column=1).value
            if name_cell:
                existing_rows[name_cell] = r
        next_row = ws.max_row + 1
    else:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Grain Bins'
        for col, label in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col, value=label)
            cell.font = header_font_white
            cell.fill = header_fill
            cell.border = border
        existing_rows = {}
        next_row = 2
    for name in sorted(latest_by_bin.keys()):
        e = latest_by_bin[name]
        capacity = bin_capacity.get(name)
        bushels = float(e['bushels'])
        fill_pct = round(bushels / capacity * 100, 1) if capacity else ''
        if name in existing_rows:
            row_num = existing_rows[name]
        else:
            row_num = next_row
            next_row += 1
        values = [name, e.get('crop_type', ''), bushels, capacity if capacity else '', fill_pct, e.get('moisture', ''), e.get('date', '')]
        for col, val in enumerate(values, start=1):
            cell = ws.cell(row=row_num, column=col, value=val)
            cell.border = border
    widths = [22, 14, 12, 14, 10, 14, 14]
    for col, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(col)].width = w
    ws.freeze_panes = 'A2'
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return Response(buffer, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment;filename=farmtrack_grain_bins.xlsx'})

@app.route('/bins/delete/<int:index>')
@login_required
def delete_bin(index):
    data_file = f'{DATA_DIR}/bins_{session["username"]}.json'
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []
    if 0 <= index < len(entries):
        entries.pop(index)
    with open(data_file, 'w') as f:
        json.dump(entries, f)
    return redirect(url_for('bins'))

@app.route('/rotation')
@login_required
def rotation():
    data_file = user_data_file(session['username'])
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []

    field_years = {}
    for entry in entries:
        field = entry['field_name']
        crop = entry.get('crop_type', '')
        date = entry.get('date', '')
        if not crop or not date:
            continue
        year = entry.get('crop_year') or date[:4]
        if field not in field_years:
            field_years[field] = {}
        field_years[field][year] = crop

    fields_rotation = {}
    for field, years in field_years.items():
        sorted_years = sorted(years.keys(), reverse=True)
        fields_rotation[field] = [(y, years[y]) for y in sorted_years]

    return render_template('rotation.html', fields_rotation=fields_rotation)

@app.route('/fixed-costs', methods=['GET', 'POST'])
@login_required
def fixed_costs():
    data_file = f'{DATA_DIR}/fixedcosts_{session["username"]}.json'
    if request.method == 'POST':
        category = request.form['category']
        if category == '__custom__':
            category = request.form.get('custom_category', '').strip()
        entry = {
            'category': category,
            'cost': request.form['cost'],
            'notes': request.form.get('notes', ''),
            'date': request.form['date']
        }
        if os.path.exists(data_file):
            with open(data_file, 'r') as f:
                entries = json.load(f)
        else:
            entries = []
        entries.append(entry)
        with open(data_file, 'w') as f:
            json.dump(entries, f)
        return redirect(url_for('fixed_costs'))
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []
    for i, e in enumerate(entries):
        e['real_index'] = i
    total_fixed = sum(float(e['cost']) for e in entries)
    return render_template('fixed_costs.html', entries=entries, total_fixed=total_fixed)

@app.route('/fixed-costs/delete/<int:index>')
@login_required
def delete_fixed_cost(index):
    data_file = f'{DATA_DIR}/fixedcosts_{session["username"]}.json'
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []
    if 0 <= index < len(entries):
        entries.pop(index)
    with open(data_file, 'w') as f:
        json.dump(entries, f)
    return redirect(url_for('fixed_costs'))

@app.route('/download')
@login_required
def download_pdf():
    data_file = user_data_file(session['username'])
    if os.path.exists(data_file):
        with open(data_file, 'r') as f:
            entries = json.load(f)
    else:
        entries = []
    fields = {}
    for entry in entries:
        name = entry['field_name']
        if name not in fields:
            fields[name] = {'acres': float(entry['acres']), 'crop_type': '', 'total_cost': 0}
        if entry.get('crop_type'):
            fields[name]['crop_type'] = entry['crop_type']
        fields[name]['total_cost'] += float(entry['cost'])
    grain_prices = load_grain_prices(session['username'])
    for field in fields.values():
        field['cost_per_acre'] = field['total_cost'] / field['acres']
        price = grain_prices.get(field['crop_type']) if field['crop_type'] else None
        field['breakeven_yield'] = (field['cost_per_acre'] / price) if price else None
    grand_total = sum(f['total_cost'] for f in fields.values())

    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    p.setFont("Helvetica-Bold", 16)
    p.drawString(50, height - 50, "FarmTrack Season Cost Report")
    p.setFont("Helvetica", 12)
    p.drawString(50, height - 70, "Manitoba Farm Input Cost Summary")

    y = height - 120
    p.setFont("Helvetica-Bold", 14)
    p.drawString(50, y, f"Total Season Cost: ${grand_total:.2f}")
    y -= 40

    for field_name, field in fields.items():
        p.setFont("Helvetica-Bold", 13)
        p.drawString(50, y, f"Field: {field_name}")
        y -= 20
        p.setFont("Helvetica", 12)
        crop_line = f"Acres: {field['acres']}"
        if field.get('crop_type'):
            crop_line += f"  |  Crop: {field['crop_type']}"
        p.drawString(50, y, crop_line)
        y -= 20
        p.drawString(50, y, f"Total Cost: ${field['total_cost']:.2f}")
        y -= 20
        p.drawString(50, y, f"Cost Per Acre: ${field['cost_per_acre']:.2f}")
        y -= 20
        if field['breakeven_yield']:
            p.drawString(50, y, f"Breakeven Yield: {field['breakeven_yield']:.1f} bu/acre")
            y -= 20
        y -= 10

    p.save()
    buffer.seek(0)

    return Response(buffer, mimetype='application/pdf',
        headers={'Content-Disposition': 'attachment;filename=farmtrack_report.pdf'})

@app.route('/equipment/export', methods=['GET', 'POST'])
@login_required
def export_equipment():
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
    equip_file = f'{DATA_DIR}/equipment_{session["username"]}.json'
    maint_file = f'{DATA_DIR}/maintenance_{session["username"]}.json'
    if os.path.exists(equip_file):
        with open(equip_file, 'r') as f:
            equip_list = json.load(f)
    else:
        equip_list = []
    if os.path.exists(maint_file):
        with open(maint_file, 'r') as f:
            all_maint = json.load(f)
    else:
        all_maint = []
    if request.method == 'GET':
        return render_template('export_options.html', equip_list=equip_list)
    selected_columns = request.form.getlist('columns')
    if not selected_columns:
        selected_columns = ['date', 'service_type', 'hours', 'notes']
    column_labels = {'date': 'Date', 'service_type': 'Service Type', 'hours': 'Hours', 'notes': 'Notes'}
    label_to_key = {v: k for k, v in column_labels.items()}
    mode = request.form.get('mode', 'new')
    uploaded = request.files.get('existing_file')
    src_wb = None
    if mode == 'update' and uploaded and uploaded.filename:
        src_wb = openpyxl.load_workbook(uploaded)
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    header_fill = PatternFill(start_color='2C5F2E', end_color='2C5F2E', fill_type='solid')
    header_font_white = Font(name='Arial', bold=True, size=10, color='FFFFFF')
    thin = Side(style='thin', color='CCCCCC')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    if not equip_list:
        ws = wb.create_sheet('No Equipment')
        ws['A1'] = 'No equipment logged yet in FarmTrack.'
    else:
        for equip in equip_list:
            sheet_name = equip['name'][:31] if equip['name'] else f"Equipment {equip['id']}"
            existing_records = []
            if src_wb and sheet_name in src_wb.sheetnames:
                old_ws = src_wb[sheet_name]
                headers_found = {}
                for col in range(1, old_ws.max_column + 1):
                    label = old_ws.cell(row=6, column=col).value
                    if label:
                        headers_found[col] = label
                for r in range(7, old_ws.max_row + 1):
                    row_vals = {}
                    has_data = False
                    for col, label in headers_found.items():
                        key = label_to_key.get(label)
                        if key:
                            val = old_ws.cell(row=r, column=col).value
                            row_vals[key] = val
                            if val:
                                has_data = True
                    if has_data:
                        existing_records.append(row_vals)
            new_records = [m for m in all_maint if m['equipment_id'] == equip['id']]
            existing_sig = {(str(r.get('date', '')), str(r.get('service_type', ''))) for r in existing_records}
            for m in new_records:
                sig = (str(m.get('date', '')), str(m.get('service_type', '')))
                if sig not in existing_sig:
                    existing_records.append(m)
                    existing_sig.add(sig)
            existing_records.sort(key=lambda x: str(x.get('date', '')))
            ws = wb.create_sheet(sheet_name)
            ws['A1'] = 'Model'
            ws['B1'] = equip.get('model', '')
            ws['A2'] = 'Type'
            ws['B2'] = equip.get('equipment_type', '')
            ws['A3'] = 'Year'
            ws['B3'] = equip.get('year', '')
            ws['A4'] = 'Serial #'
            ws['B4'] = equip.get('serial_number', '')
            for r in range(1, 5):
                ws.cell(row=r, column=1).font = Font(name='Arial', bold=True, size=10)
            for col, key in enumerate(selected_columns, start=1):
                cell = ws.cell(row=6, column=col, value=column_labels.get(key, key))
                cell.font = header_font_white
                cell.fill = header_fill
                cell.border = border
            row_num = 7
            for rec in existing_records:
                for col, key in enumerate(selected_columns, start=1):
                    cell = ws.cell(row=row_num, column=col, value=rec.get(key, ''))
                    cell.border = border
                row_num += 1
            widths = {'date': 14, 'service_type': 22, 'hours': 10, 'notes': 30}
            for col, key in enumerate(selected_columns, start=1):
                ws.column_dimensions[get_column_letter(col)].width = widths.get(key, 16)
            ws.freeze_panes = 'A7'
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return Response(buffer, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment;filename=farmtrack_equipment_maintenance.xlsx'})


@app.route('/export/all', methods=['GET', 'POST'])
@login_required
def export_all():
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
    if request.method == 'GET':
        return render_template('export_all_options.html')
    categories = request.form.getlist('categories')
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    header_fill = PatternFill(start_color='2C5F2E', end_color='2C5F2E', fill_type='solid')
    header_font_white = Font(name='Arial', bold=True, size=10, color='FFFFFF')
    thin = Side(style='thin', color='CCCCCC')
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    if 'bins' in categories:
        data_file = f'{DATA_DIR}/bins_{session["username"]}.json'
        capacity_file = f'{DATA_DIR}/bin_capacity_{session["username"]}.json'
        if os.path.exists(data_file):
            with open(data_file, 'r') as f:
                entries = json.load(f)
        else:
            entries = []
        if os.path.exists(capacity_file):
            with open(capacity_file, 'r') as f:
                bin_capacity = json.load(f)
        else:
            bin_capacity = {}
        latest_by_bin = {}
        for e in entries:
            name = e['bin_name']
            if name not in latest_by_bin or e['date'] >= latest_by_bin[name]['date']:
                latest_by_bin[name] = e
        ws = wb.create_sheet('Grain Bins')
        headers = ['Bin Name', 'Crop Type', 'Bushels', 'Capacity (bu)', '% Full', 'Moisture (%)', 'Last Checked']
        for col, label in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col, value=label)
            cell.font = header_font_white
            cell.fill = header_fill
            cell.border = border
        row_num = 2
        for name in sorted(latest_by_bin.keys()):
            e = latest_by_bin[name]
            capacity = bin_capacity.get(name)
            bushels = float(e['bushels'])
            fill_pct = round(bushels / capacity * 100, 1) if capacity else ''
            values = [name, e.get('crop_type', ''), bushels, capacity if capacity else '', fill_pct, e.get('moisture', ''), e.get('date', '')]
            for col, val in enumerate(values, start=1):
                cell = ws.cell(row=row_num, column=col, value=val)
                cell.border = border
            row_num += 1
        widths = [22, 14, 12, 14, 10, 14, 14]
        for col, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(col)].width = w
        ws.freeze_panes = 'A2'

    if 'equipment' in categories:
        equip_file = f'{DATA_DIR}/equipment_{session["username"]}.json'
        maint_file = f'{DATA_DIR}/maintenance_{session["username"]}.json'
        if os.path.exists(equip_file):
            with open(equip_file, 'r') as f:
                equip_list = json.load(f)
        else:
            equip_list = []
        if os.path.exists(maint_file):
            with open(maint_file, 'r') as f:
                all_maint = json.load(f)
        else:
            all_maint = []
        column_labels = {'date': 'Date', 'service_type': 'Service Type', 'hours': 'Hours', 'notes': 'Notes'}
        selected_columns = ['date', 'service_type', 'hours', 'notes']
        used_names = set()
        for equip in equip_list:
            base_name = equip['name'][:31] if equip['name'] else f"Equipment {equip['id']}"
            sheet_name = base_name
            n = 2
            while sheet_name in used_names:
                suffix = f" ({n})"
                sheet_name = base_name[:31 - len(suffix)] + suffix
                n += 1
            used_names.add(sheet_name)
            ws = wb.create_sheet(sheet_name)
            ws['A1'] = 'Model'
            ws['B1'] = equip.get('model', '')
            ws['A2'] = 'Type'
            ws['B2'] = equip.get('equipment_type', '')
            ws['A3'] = 'Year'
            ws['B3'] = equip.get('year', '')
            ws['A4'] = 'Serial #'
            ws['B4'] = equip.get('serial_number', '')
            for r in range(1, 5):
                ws.cell(row=r, column=1).font = Font(name='Arial', bold=True, size=10)
            for col, key in enumerate(selected_columns, start=1):
                cell = ws.cell(row=6, column=col, value=column_labels.get(key, key))
                cell.font = header_font_white
                cell.fill = header_fill
                cell.border = border
            records = [m for m in all_maint if m['equipment_id'] == equip['id']]
            records.sort(key=lambda x: str(x.get('date', '')))
            row_num = 7
            for m in records:
                for col, key in enumerate(selected_columns, start=1):
                    cell = ws.cell(row=row_num, column=col, value=m.get(key, ''))
                    cell.border = border
                row_num += 1
            widths = {'date': 14, 'service_type': 22, 'hours': 10, 'notes': 30}
            for col, key in enumerate(selected_columns, start=1):
                ws.column_dimensions[get_column_letter(col)].width = widths.get(key, 16)
            ws.freeze_panes = 'A7'

    if len(wb.sheetnames) == 0:
        ws = wb.create_sheet('Nothing Selected')
        ws['A1'] = 'No categories were selected.'

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return Response(buffer, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment;filename=farmtrack_export_all.xlsx'})

if __name__ == '__main__':
    app.run(debug=True)
