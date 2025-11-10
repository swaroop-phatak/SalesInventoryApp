from flask import Flask, render_template, request, jsonify, send_file
import sqlite3
from datetime import datetime, timedelta
import pandas as pd
import json
import os

app = Flask(__name__)

# Database initialization
def init_db():
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    
    # Products table
    c.execute('''CREATE TABLE IF NOT EXISTS products
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  category TEXT NOT NULL,
                  price REAL NOT NULL,
                  stock INTEGER NOT NULL,
                  reorder_level INTEGER NOT NULL,
                  supplier TEXT NOT NULL,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Sales table
    c.execute('''CREATE TABLE IF NOT EXISTS sales
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  product_id INTEGER NOT NULL,
                  quantity INTEGER NOT NULL,
                  total_price REAL NOT NULL,
                  sale_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (product_id) REFERENCES products (id))''')
    
    # Insert sample data if tables are empty
    c.execute('SELECT COUNT(*) FROM products')
    if c.fetchone()[0] == 0:
        sample_products = [
            ('Laptop Dell XPS 15', 'Electronics', 1299.99, 25, 5, 'Dell Inc.'),
            ('iPhone 14 Pro', 'Electronics', 999.99, 40, 10, 'Apple Inc.'),
            ('Office Chair Premium', 'Furniture', 299.99, 15, 3, 'Office Supplies Co.'),
            ('Wireless Mouse', 'Accessories', 29.99, 100, 20, 'Logitech'),
            ('Gaming Keyboard', 'Accessories', 89.99, 60, 15, 'Razer'),
            ('Monitor 27" 4K', 'Electronics', 449.99, 30, 8, 'Samsung'),
            ('Desk Lamp LED', 'Furniture', 39.99, 50, 10, 'IKEA'),
            ('USB-C Hub', 'Accessories', 49.99, 75, 15, 'Anker'),
            ('Webcam HD', 'Electronics', 79.99, 45, 10, 'Logitech'),
            ('Standing Desk', 'Furniture', 599.99, 12, 3, 'Autonomous')
        ]
        c.executemany('INSERT INTO products (name, category, price, stock, reorder_level, supplier) VALUES (?, ?, ?, ?, ?, ?)', sample_products)
        
        # Sample sales data
        import random
        for i in range(50):
            product_id = random.randint(1, 10)
            quantity = random.randint(1, 5)
            c.execute('SELECT price FROM products WHERE id = ?', (product_id,))
            price = c.fetchone()[0]
            total = price * quantity
            days_ago = random.randint(0, 30)
            sale_date = datetime.now() - timedelta(days=days_ago)
            c.execute('INSERT INTO sales (product_id, quantity, total_price, sale_date) VALUES (?, ?, ?, ?)',
                     (product_id, quantity, total, sale_date))
    
    conn.commit()
    conn.close()

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/dashboard')
def dashboard_data():
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    
    # Total sales
    c.execute('SELECT SUM(total_price) FROM sales')
    total_sales = c.fetchone()[0] or 0
    
    # Total products
    c.execute('SELECT COUNT(*) FROM products')
    total_products = c.fetchone()[0]
    
    # Low stock items
    c.execute('SELECT COUNT(*) FROM products WHERE stock <= reorder_level')
    low_stock = c.fetchone()[0]
    
    # Sales today
    c.execute('SELECT SUM(total_price) FROM sales WHERE DATE(sale_date) = DATE("now")')
    sales_today = c.fetchone()[0] or 0
    
    # Sales trend (last 7 days)
    c.execute('''SELECT DATE(sale_date) as date, SUM(total_price) as total
                 FROM sales
                 WHERE sale_date >= DATE("now", "-7 days")
                 GROUP BY DATE(sale_date)
                 ORDER BY date''')
    sales_trend = [{'date': row[0], 'total': row[1]} for row in c.fetchall()]
    
    # Top products
    c.execute('''SELECT p.name, SUM(s.quantity) as total_qty, SUM(s.total_price) as revenue
                 FROM sales s
                 JOIN products p ON s.product_id = p.id
                 GROUP BY p.id
                 ORDER BY revenue DESC
                 LIMIT 5''')
    top_products = [{'name': row[0], 'quantity': row[1], 'revenue': row[2]} for row in c.fetchall()]
    
    # Category distribution
    c.execute('''SELECT category, COUNT(*) as count
                 FROM products
                 GROUP BY category''')
    categories = [{'category': row[0], 'count': row[1]} for row in c.fetchall()]
    
    conn.close()
    
    return jsonify({
        'total_sales': round(total_sales, 2),
        'total_products': total_products,
        'low_stock': low_stock,
        'sales_today': round(sales_today, 2),
        'sales_trend': sales_trend,
        'top_products': top_products,
        'categories': categories
    })

@app.route('/api/products')
def get_products():
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    c.execute('SELECT * FROM products ORDER BY id DESC')
    products = []
    for row in c.fetchall():
        products.append({
            'id': row[0],
            'name': row[1],
            'category': row[2],
            'price': row[3],
            'stock': row[4],
            'reorder_level': row[5],
            'supplier': row[6],
            'created_at': row[7]
        })
    conn.close()
    return jsonify(products)

@app.route('/api/products', methods=['POST'])
def add_product():
    data = request.json
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    c.execute('INSERT INTO products (name, category, price, stock, reorder_level, supplier) VALUES (?, ?, ?, ?, ?, ?)',
              (data['name'], data['category'], data['price'], data['stock'], data['reorder_level'], data['supplier']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/products/<int:id>', methods=['PUT'])
def update_product(id):
    data = request.json
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    c.execute('UPDATE products SET name=?, category=?, price=?, stock=?, reorder_level=?, supplier=? WHERE id=?',
              (data['name'], data['category'], data['price'], data['stock'], data['reorder_level'], data['supplier'], id))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/products/<int:id>', methods=['DELETE'])
def delete_product(id):
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    c.execute('DELETE FROM products WHERE id=?', (id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/sales')
def get_sales():
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    c.execute('''SELECT s.id, p.name, s.quantity, s.total_price, s.sale_date
                 FROM sales s
                 JOIN products p ON s.product_id = p.id
                 ORDER BY s.sale_date DESC
                 LIMIT 100''')
    sales = []
    for row in c.fetchall():
        sales.append({
            'id': row[0],
            'product': row[1],
            'quantity': row[2],
            'total': row[3],
            'date': row[4]
        })
    conn.close()
    return jsonify(sales)

@app.route('/api/sales', methods=['POST'])
def add_sale():
    data = request.json
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    
    # Check stock
    c.execute('SELECT stock, price FROM products WHERE id=?', (data['product_id'],))
    result = c.fetchone()
    if not result or result[0] < data['quantity']:
        conn.close()
        return jsonify({'success': False, 'error': 'Insufficient stock'}), 400
    
    stock, price = result
    total_price = price * data['quantity']
    
    # Add sale
    c.execute('INSERT INTO sales (product_id, quantity, total_price) VALUES (?, ?, ?)',
              (data['product_id'], data['quantity'], total_price))
    
    # Update stock
    c.execute('UPDATE products SET stock=stock-? WHERE id=?', (data['quantity'], data['product_id']))
    
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/api/export/products')
def export_products():
    conn = sqlite3.connect('inventory.db')
    df = pd.read_sql_query('SELECT * FROM products', conn)
    conn.close()
    
    filename = f'products_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    df.to_csv(filename, index=False)
    return send_file(filename, as_attachment=True)

@app.route('/api/export/sales')
def export_sales():
    conn = sqlite3.connect('inventory.db')
    df = pd.read_sql_query('''SELECT s.id, p.name as product, s.quantity, s.total_price, s.sale_date
                              FROM sales s
                              JOIN products p ON s.product_id = p.id''', conn)
    conn.close()
    
    filename = f'sales_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    df.to_csv(filename, index=False)
    return send_file(filename, as_attachment=True)

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)