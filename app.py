from flask import Flask, render_template, request, send_file, jsonify
import pandas as pd
from io import BytesIO

app = Flask(__name__)

# Simple in-memory store for the uploaded DataFrame
SESSION_DF = {}


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/upload', methods=['POST'])
def upload():
    file = request.files.get('file')
    if not file:
        return jsonify({'error': 'No file uploaded'}), 400

    # Read Excel into pandas DataFrame (first sheet)
    df = pd.read_excel(file)  # uses pandas read_excel[web:2]
    col_names = list(df.columns)

    key = 'current'
    SESSION_DF[key] = df

    return jsonify({
        'key': key,
        'columns': col_names
    })


@app.route('/generate', methods=['POST'])
def generate():
    data = request.json
    key = data.get('key')

    if key not in SESSION_DF:
        return jsonify({'error': 'Session expired or invalid'}), 400

    df = SESSION_DF[key].copy()

    # User inputs
    test_date = data.get('test_date')     # MM/01/YY
    alloc_date = data.get('alloc_date')   # MM/YY

    mapping = data.get('mapping', {})
    tmap = mapping.get('test', {})
    amap = mapping.get('alloc', {})

    # ---------------- Test data ----------------
    test = pd.DataFrame()
    n_rows = len(df)

    # A: Test Date (same for all rows)
    test['Test Date'] = [test_date] * n_rows

    def copy_col_test(target_name, source_name):
        """Copy column from df -> test without As desired logic."""
        if not source_name:
            raise ValueError(f'Mapping missing for {target_name}')
        if source_name not in df.columns:
            raise ValueError(f'Invalid source column for {target_name}')
        test[target_name] = df[source_name]

    # B: UniqueID  (must map to real column)
    copy_col_test('UniqueID', tmap.get('UniqueID'))

    # C: FTHP_Ksc  (must map)
    copy_col_test('FTHP_Ksc', tmap.get('FTHP_Ksc'))

    # D: oil_bopd  (must map)
    copy_col_test('oil_bopd', tmap.get('oil_bopd'))

    # K: liq_blpd  (must map; needed for formula)
    copy_col_test('liq_blpd', tmap.get('liq_blpd'))

    # G: formgas_scmd (must map)
    copy_col_test('formgas_scmd', tmap.get('formgas_scmd'))

    # H: totalgas_scmd (must map)
    copy_col_test('totalgas_scmd', tmap.get('totalgas_scmd'))

    # I: GIP_ksc (must map)
    copy_col_test('GIP_ksc', tmap.get('GIP_ksc'))

    # J: choke (must map)
    copy_col_test('choke', tmap.get('choke'))

    # E: Cond_bopd
    # If mapped: copy; if As desired or empty: fill 0
    cond_src = tmap.get('Cond_bopd')
    if cond_src and cond_src != 'As desired':
        if cond_src not in df.columns:
            raise ValueError('Invalid column for Cond_bopd')
        test['Cond_bopd'] = df[cond_src]
    else:
        test['Cond_bopd'] = 0

    # F: water_bwpd
    # If mapped: copy; if As desired or empty: liq_blpd - oil_bopd
    water_src = tmap.get('water_bwpd')
    if water_src and water_src != 'As desired':
        if water_src not in df.columns:
            raise ValueError('Invalid column for water_bwpd')
        test['water_bwpd'] = df[water_src]
    else:
        test['water_bwpd'] = test['liq_blpd'] - test['oil_bopd']

    # L: O+C_bopd
    # If mapped: copy; if As desired or empty: Cond_bopd + oil_bopd
    oc_src = tmap.get('O+C_bopd')
    if oc_src and oc_src != 'As desired':
        if oc_src not in df.columns:
            raise ValueError('Invalid column for O+C_bopd')
        test['O+C_bopd'] = df[oc_src]
    else:
        test['O+C_bopd'] = test['Cond_bopd'] + test['oil_bopd']

    # Column order
    test = test[
        [
            'Test Date', 'UniqueID', 'FTHP_Ksc', 'oil_bopd',
            'Cond_bopd', 'water_bwpd', 'formgas_scmd',
            'totalgas_scmd', 'GIP_ksc', 'choke',
            'liq_blpd', 'O+C_bopd'
        ]
    ]

    # ---------------- Allocation data ----------------
    alloc = pd.DataFrame()
    n_alloc = n_rows

    def copy_col_alloc_required(target_name, source_name):
        """Copy column for required fields (no As desired)."""
        if not source_name:
            raise ValueError(f'Mapping missing for {target_name}')
        if source_name not in df.columns:
            raise ValueError(f'Invalid source column for {target_name}')
        alloc[target_name] = df[source_name]

    # A: UniqueID (required)
    copy_col_alloc_required('UniqueID', amap.get('UniqueID'))

    # B: Cluster
    # If mapped: copy; if As desired or empty: keep column blank for all rows
    cluster_src = amap.get('Cluster')
    if cluster_src and cluster_src != 'As desired':
        if cluster_src not in df.columns:
            raise ValueError('Invalid column for Cluster')
        alloc['Cluster'] = df[cluster_src]
    else:
        alloc['Cluster'] = [''] * n_alloc

    # C: Field
    # If mapped: copy; if As desired or empty: keep column blank for all rows
    field_src = amap.get('Field')
    if field_src and field_src != 'As desired':
        if field_src not in df.columns:
            raise ValueError('Invalid column for Field')
        alloc['Field'] = df[field_src]
    else:
        alloc['Field'] = [''] * n_alloc

    # D: Platform (required)
    copy_col_alloc_required('Platform', amap.get('Platform'))

    # E: Year (required)
    copy_col_alloc_required('Year', amap.get('Year'))

    # F: Halfyear (required)
    copy_col_alloc_required('Halfyear', amap.get('Halfyear'))

    # G: Quarter (required)
    copy_col_alloc_required('Quarter', amap.get('Quarter'))

    # H: Date (MM/YY constant)
    alloc['Date'] = [alloc_date] * n_alloc

    # I: Fdays (required)
    copy_col_alloc_required('Fdays', amap.get('Fdays'))

    # J: FBHP (required)
    copy_col_alloc_required('FBHP', amap.get('FBHP'))

    # K: SBHP
    # If mapped: copy; if As desired or empty: keep column blank for all rows
    sbhp_src = amap.get('SBHP')
    if sbhp_src and sbhp_src != 'As desired':
        if sbhp_src not in df.columns:
            raise ValueError('Invalid column for SBHP')
        alloc['SBHP'] = df[sbhp_src]
    else:
        alloc['SBHP'] = [''] * n_alloc

    # L: Mgas_M3 (required)
    copy_col_alloc_required('Mgas_M3', amap.get('Mgas_M3'))

    # M: MCond_m3 (0 if As desired or empty)
    mcond_src = amap.get('MCond_m3')
    if mcond_src and mcond_src != 'As desired':
        if mcond_src not in df.columns:
            raise ValueError('Invalid column for MCond_m3')
        alloc['MCond_m3'] = df[mcond_src]
    else:
        alloc['MCond_m3'] = 0

    # N: MCond_T (0 if As desired or empty)
    mcondt_src = amap.get('MCond_T')
    if mcondt_src and mcondt_src != 'As desired':
        if mcondt_src not in df.columns:
            raise ValueError('Invalid column for MCond_T')
        alloc['MCond_T'] = df[mcondt_src]
    else:
        alloc['MCond_T'] = 0

    # O: Moil_m3 (required)
    copy_col_alloc_required('Moil_m3', amap.get('Moil_m3'))

    # P: Moil_T (required)
    copy_col_alloc_required('Moil_T', amap.get('Moil_T'))

    # Q: Mwater_m3 (required)
    copy_col_alloc_required('Mwater_m3', amap.get('Mwater_m3'))

    # R: Mliq_m3 (required)
    copy_col_alloc_required('Mliq_m3', amap.get('Mliq_m3'))

    # S: Mo+c_m3
    # If mapped: copy; if As desired or empty: MCond_m3 + Moil_m3
    moc_src = amap.get('Mo+c_m3')
    if moc_src and moc_src != 'As desired':
        if moc_src not in df.columns:
            raise ValueError('Invalid column for Mo+c_m3')
        alloc['Mo+c_m3'] = df[moc_src]
    else:
        alloc['Mo+c_m3'] = alloc['MCond_m3'] + alloc['Moil_m3']

    alloc = alloc[
        [
            'UniqueID', 'Cluster', 'Field', 'Platform',
            'Year', 'Halfyear', 'Quarter', 'Date',
            'Fdays', 'FBHP', 'SBHP', 'Mgas_M3',
            'MCond_m3', 'MCond_T', 'Moil_m3', 'Moil_T',
            'Mwater_m3', 'Mliq_m3', 'Mo+c_m3'
        ]
    ]

    # ------------- Write to single XLSX with 2 sheets -------------
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:  # writes both sheets[web:14]
        test.to_excel(writer, sheet_name='Test data', index=False)
        alloc.to_excel(writer, sheet_name='Allocation data', index=False)
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name='result.xlsx',
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


if __name__ == '__main__':
    app.run(debug=True)
