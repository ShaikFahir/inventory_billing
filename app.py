from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

# ---------------------- DATABASE SETUP ---------------------- #
def init_db():
    with sqlite3.connect('database.db') as conn:
        cursor = conn.cursor()

        # Ensure products table has the new structure
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT,
                price REAL NOT NULL,
                quantity INTEGER NOT NULL
            );
        ''')

        # Add reorder_level column if not exists
        try:
            cursor.execute("ALTER TABLE products ADD COLUMN reorder_level INTEGER DEFAULT 5;")
        except sqlite3.OperationalError:
            pass

        # Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            );
        ''')

        cursor.execute("SELECT * FROM users WHERE username = 'Fahir'")
        if not cursor.fetchone():
            cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", ('Fahir', 'admin123'))
        conn.commit()

# ---------------------- AUTH ROUTES ---------------------- #
@app.route('/')
def home():
    return render_template('login.html')

@app.route('/login', methods=['POST'])
def login():
    username = request.form['username']
    password = request.form['password']
    with sqlite3.connect('database.db') as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        user = cursor.fetchone()
        if user:
            session['user'] = username
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error="Invalid Credentials")

@app.route('/dashboard')
def dashboard():
    if 'user' in session:
        return render_template('dashboard.html', username=session['user'])
    return redirect(url_for('home'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

# ---------------------- INVENTORY ROUTES ---------------------- #
@app.route('/inventory')
def inventory():
    if 'user' not in session:
        return redirect(url_for('home'))
    with sqlite3.connect('database.db') as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM products")
        products = cursor.fetchall()
    return render_template('inventory.html', products=products)

@app.route('/add_product', methods=['POST'])
def add_product():
    if 'user' not in session:
        return redirect(url_for('home'))

    name = request.form['name']
    category = request.form['category']
    price = float(request.form['price'])
    quantity = int(request.form['quantity'])
    reorder_level = int(request.form['reorder_level'])

    with sqlite3.connect('database.db') as conn:
        conn.execute("INSERT INTO products (name, category, price, quantity, reorder_level) VALUES (?, ?, ?, ?, ?)",
                     (name, category, price, quantity, reorder_level))
        conn.commit()
    flash("Product added successfully!", 'success')
    return redirect(url_for('inventory'))

@app.route('/delete_product/<int:product_id>')
def delete_product(product_id):
    if 'user' not in session:
        return redirect(url_for('home'))
    with sqlite3.connect('database.db') as conn:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        conn.commit()
    return redirect(url_for('inventory'))

# ---------------------- BILLING ROUTES ---------------------- #
@app.route('/billing')
def billing():
    if 'user' not in session:
        return redirect(url_for('home'))
    cart = session.get('cart', [])
    grand_total = sum(item['price'] * item['quantity'] for item in cart)
    return render_template('billing.html', cart=cart, grand_total=grand_total)

@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    if 'user' not in session:
        return redirect(url_for('home'))

    search_term = request.form['search_term'].strip()
    quantity = int(request.form['quantity'])

    with sqlite3.connect('database.db') as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM products
            WHERE LOWER(name)=? OR LOWER(category)=?
        """, (search_term.lower(), search_term.lower()))
        product = cursor.fetchone()

        if not product:
            flash("Product not found.", 'danger')
            return redirect(url_for('billing'))

        if product[4] < quantity:
            flash("Insufficient stock!", 'danger')
            return redirect(url_for('billing'))

        # Check reorder level
        reorder_level = product[5] if len(product) > 5 else None
        if reorder_level is not None and (product[4] - quantity) <= reorder_level:
            flash(f"Warning: '{product[1]}' is at or below reorder level!", 'warning')

        # Update inventory
        cursor.execute("UPDATE products SET quantity = quantity - ? WHERE id = ?", (quantity, product[0]))
        conn.commit()

    # Add to cart
    cart = session.get('cart', [])
    for item in cart:
        if item['id'] == product[0]:
            item['quantity'] += quantity
            break
    else:
        cart.append({
            'id': product[0],
            'name': product[1],
            'price': product[3],
            'quantity': quantity
        })
    session['cart'] = cart
    flash("Item added to cart successfully!", 'success')
    return redirect(url_for('billing'))

@app.route('/clear_cart')
def clear_cart():
    session.pop('cart', None)
    return redirect(url_for('billing'))

# ---------------------- MAIN ---------------------- #
if __name__ == '__main__':
    init_db()
    app.run(debug=True)
