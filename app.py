from flask import Flask, render_template, request, jsonify
import pandas as pd
from datetime import datetime

app = Flask(__name__, template_folder="templates", static_folder="static")

import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "data.csv")
df = pd.read_csv(CSV_PATH)

# Convert Month names to numbers
month_map = {
    'January': 1, 'February': 2, 'March': 3, 'April': 4,
    'May': 5, 'June': 6, 'July': 7, 'August': 8,
    'September': 9, 'October': 10, 'November': 11, 'December': 12
}

df['month_num'] = df['Month'].map(month_map)
df['date'] = pd.to_datetime(df[['Year', 'month_num', 'Day']].rename(columns={'month_num': 'month', 'Day': 'day'}))

print("✅ CSV loaded successfully!")
print(f"📊 Total rows: {len(df)}")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/get-lots', methods=['POST'])
def get_lots():
    try:
        data = request.json
        from_date = datetime.strptime(data['from_date'], '%Y-%m-%d')
        to_date = datetime.strptime(data['to_date'], '%Y-%m-%d')
        
        # Filter data by date range
        filtered_df = df[(df['date'] >= from_date) & (df['date'] <= to_date)]
        
        # Get unique stock numbers
        lots = sorted(filtered_df['old_stock_num'].unique().tolist())
        
        return jsonify({'lots': lots, 'count': len(lots)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/get-inwards', methods=['POST'])
def get_inwards():
    try:
        data = request.json
        lot_number = data['lot_number']
        
        # Filter by lot number
        filtered_df = df[df['old_stock_num'] == lot_number]
        
        # Get unique inward IDs with their dates
        inwards_data = filtered_df.groupby('inward_id').agg({
            'date': 'first',
            'SUP_NAME': 'first',
            'item_name': 'first'
        }).reset_index()
        
        inwards = []
        for _, row in inwards_data.iterrows():
            inwards.append({
                'id': row['inward_id'],
                'date': row['date'].strftime('%d-%b-%Y'),
                'supplier': row['SUP_NAME'],
                'item': row['item_name'][:50] + '...' if len(row['item_name']) > 50 else row['item_name']
            })
        
        return jsonify({'inwards': inwards})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
@app.route('/print/<inward_id>')
def print_bill(inward_id):
    filtered_df = df[df['inward_id'] == inward_id].copy()

    if filtered_df.empty:
        return "No bill found"

    first_row = filtered_df.iloc[0]

    header = {
        'stock_no': first_row['old_stock_num'],
        'date': first_row['date'].strftime('%d-%m-%y'),
        'supplier_name': first_row['SUP_NAME'],
        'item_name': first_row['item_name'],
    }

    materials = []
    total_value = 0
    total_wages = 0

    for idx, row in filtered_df.iterrows():
        value = row['quantity'] * row['stone_rate']
        total_value += value
        total_wages += row['stone_wages']

        materials.append({
            'sn': idx + 1,
            'label': row['label'],
            'self': 'Y' if row['label'] else '',
            'quantity': row['quantity'],
            'rate': row['stone_rate'],
            'value': value
        })

    return render_template("print_bill.html",
                           header=header,
                           materials=materials,
                           total_value=total_value,
                           total_wages=total_wages)


@app.route('/api/get-bill-data', methods=['POST'])
def get_bill_data():
    try:
        data = request.json
        inward_id = data['inward_id']
        
        # Filter by inward ID
        filtered_df = df[df['inward_id'] == inward_id].copy()
        
        if filtered_df.empty:
            return jsonify({'error': 'No data found'}), 404
        
        # Get header information
        first_row = filtered_df.iloc[0]
        header = {
            'stock_no': first_row['old_stock_num'],
            'date': first_row['date'].strftime('%d-%m-%y'),
            'supplier_name': first_row['SUP_NAME'],
            'item_name': first_row['item_name'],
            'sum_of_quan': int(first_row['Sum of quan']),
            'sum_of_sadakar': float(first_row['Sum of sadakar_rate']),
            'sum_of_selection': float(first_row['Sum of selection']) if pd.notna(first_row['Sum of selection']) else 0,
            'sum_of_base_rate': float(first_row['Sum of base_rate'])
        }
        
        # Prepare materials data
        materials = []
        total_value = 0
        total_wages = 0
        
        for idx, row in filtered_df.iterrows():
            # Skip rows with empty label and zero values
            if pd.isna(row['label']) or row['label'] == '':
                if row['stone_rate'] == 0 and row['stone_wages'] == 0:
                    continue
            
            value = row['quantity'] * row['stone_rate']
            total_value += value
            total_wages += row['stone_wages']
            
            materials.append({
                'id': int(idx),
                'label': str(row['label']) if pd.notna(row['label']) else '',
                'self': 'Y' if pd.notna(row['label']) and str(row['label']).strip() != '' else '',
                'quantity': int(row['quantity']),
                'rate': float(row['stone_rate']),
                'value': float(value),
                'wages': float(row['stone_wages']),
                'stone_id': int(row['stone_id'])
            })
        
        return jsonify({
            'header': header,
            'materials': materials,
            'total_value': float(total_value),
            'total_wages': float(total_wages)
        })
    except Exception as e:
        print(f"Error in get_bill_data: {str(e)}")
        return jsonify({'error': str(e)}), 500
    

server = app
