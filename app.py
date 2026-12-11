import os
import re
import sqlite3
import uuid
from datetime import datetime
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "modave_dev_secret_key_change_in_prod")
DB_PATH = os.getenv("DATABASE_PATH", "modave.db")


# ---------------------------------------------------------
# DATABASE HELPER & SCHEMA INITIALIZATION
# ---------------------------------------------------------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    # Users Table (Module 1)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            address TEXT DEFAULT '',
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # Products Table (Module 2)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL CHECK(category IN ('Men', 'Women', 'Kids', 'Accessories')),
            price REAL NOT NULL,
            description TEXT NOT NULL,
            image_url TEXT NOT NULL,
            badge TEXT DEFAULT ''
        )
    """)

    # Product Variants Table: Size + Color + Stock (Module 3)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS product_variants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            size TEXT NOT NULL,
            color TEXT NOT NULL,
            color_hex TEXT NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            UNIQUE(product_id, size, color),
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
        )
    """)

    # Persistent Cart Table (Module 4)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cart_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            variant_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            UNIQUE(user_id, variant_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (variant_id) REFERENCES product_variants(id) ON DELETE CASCADE
        )
    """)

    # Orders & Order Items Tables (Module 5)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            shipping_name TEXT NOT NULL,
            shipping_phone TEXT NOT NULL,
            shipping_address TEXT NOT NULL,
            city TEXT NOT NULL,
            pincode TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            subtotal REAL NOT NULL,
            shipping_fee REAL NOT NULL,
            tax_amount REAL NOT NULL,
            total_amount REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'Confirmed',
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            size TEXT NOT NULL,
            color TEXT NOT NULL,
            unit_price REAL NOT NULL,
            quantity INTEGER NOT NULL,
            line_total REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
        )
    """)

    # Seed Initial Catalogue if Empty
    count = cur.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if count == 0:
        seed_products = [
            (
                "Tailored Linen Nehru Jacket",
                "Men",
                2499.00,
                "Breathable pure-linen structured bandhgala jacket crafted for modern festive and smart-casual styling.",
                "https://images.unsplash.com/photo-1593030761757-71fae45fa0e7?auto=format&fit=crop&w=800&q=80",
                "Bestseller",
                [
                    ("S", "Ivory", "#F5F5DC", 8),
                    ("M", "Ivory", "#F5F5DC", 12),
                    ("L", "Charcoal", "#36454F", 6),
                    ("XL", "Charcoal", "#36454F", 0),
                ],
            ),
            (
                "Oversized Heavyweight Cotton Tee",
                "Men",
                1199.00,
                "240 GSM combed organic cotton drop-shoulder t-shirt with minimalist tonal embroidery.",
                "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=800&q=80",
                "New Arrival",
                [
                    ("S", "Obsidian Black", "#111111", 15),
                    ("M", "Obsidian Black", "#111111", 10),
                    ("L", "Sage Green", "#8A9A5B", 7),
                    ("XL", "Sage Green", "#8A9A5B", 4),
                ],
            ),
            (
                "Pleated Silk-Blend Midi Dress",
                "Women",
                3299.00,
                "Fluid A-line midi silhouette with soft accordion pleats, cinched waist belt, and subtle satin sheen.",
                "https://images.unsplash.com/photo-1595777457583-95e059d581b8?auto=format&fit=crop&w=800&q=80",
                "Trending",
                [
                    ("XS", "Champagne", "#F7E7CE", 5),
                    ("S", "Champagne", "#F7E7CE", 9),
                    ("M", "Burgundy", "#800020", 7),
                    ("L", "Burgundy", "#800020", 3),
                ],
            ),
            (
                "Structured Double-Breasted Blazer",
                "Women",
                3899.00,
                "Sharp tailored blazer with gold-tone buttons and satin lining, built to transition from desk to dinner.",
                "https://images.unsplash.com/photo-1591369822096-ffd140ec948f?auto=format&fit=crop&w=800&q=80",
                "Editor's Pick",
                [
                    ("S", "Camel", "#C19A6B", 6),
                    ("M", "Camel", "#C19A6B", 8),
                    ("L", "Noir", "#1A1A1A", 5),
                ],
            ),
            (
                "Organic Denim Dungaree Set",
                "Kids",
                1499.00,
                "Soft enzyme-washed stretch denim dungaree paired with a striped breathable cotton inner tee.",
                "https://images.unsplash.com/photo-1519238263530-99bdd11df2ea?auto=format&fit=crop&w=800&q=80",
                "Kids Favorite",
                [
                    ("4-5Y", "Indigo Blue", "#2B4C7E", 10),
                    ("6-7Y", "Indigo Blue", "#2B4C7E", 8),
                    ("8-9Y", "Sky Wash", "#87CEEB", 4),
                ],
            ),
            (
                "Festive Cotton Kurta & Pyjama Set",
                "Kids",
                1699.00,
                "Skin-friendly handloom cotton kurta with delicate geometric weave and elasticated trousers.",
                "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?auto=format&fit=crop&w=800&q=80",
                "Limited",
                [
                    ("4-5Y", "Mustard", "#E1AD01", 6),
                    ("6-7Y", "Mustard", "#E1AD01", 5),
                    ("8-9Y", "Teal", "#008080", 0),
                ],
            ),
            (
                "Minimalist Vegan Leather Tote",
                "Accessories",
                2199.00,
                "Structured everyday tote with padded 14-inch laptop sleeve, magnetic clasp, and detachable crossbody strap.",
                "https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=800&q=80",
                "Bestseller",
                [
                    ("One Size", "Espresso", "#4B3621", 11),
                    ("One Size", "Tan", "#D2B48C", 9),
                ],
            ),
            (
                "Classic Chronograph Wristwatch",
                "Accessories",
                4499.00,
                "Brushed stainless steel 40mm dial with sapphire-coated mineral glass and quick-release Italian strap.",
                "https://images.unsplash.com/photo-1524592094714-0f0654e20314?auto=format&fit=crop&w=800&q=80",
                "Luxury",
                [
                    ("One Size", "Silver/Black", "#2C3539", 5),
                    ("One Size", "Gold/Brown", "#8B4513", 3),
                ],
            ),
        ]

        for name, cat, price, desc, img, badge, variants in seed_products:
            cur.execute(
                "INSERT INTO products (name, category, price, description, image_url, badge) VALUES (?, ?, ?, ?, ?, ?)",
                (name, cat, price, desc, img, badge),
            )
            prod_id = cur.lastrowid
            for size, color, color_hex, stock in variants:
                cur.execute(
                    "INSERT INTO product_variants (product_id, size, color, color_hex, stock) VALUES (?, ?, ?, ?, ?)",
                    (prod_id, size, color, color_hex, stock),
                )

    conn.commit()
    conn.close()


# ---------------------------------------------------------
# AUTHENTICATION DECORATOR & VALIDATORS
# ---------------------------------------------------------
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Authentication required. Please log in."}), 401
        return f(*args, **kwargs)

    return decorated


def is_valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email))


def is_valid_phone(phone: str) -> bool:
    return bool(re.match(r"^[6-9]\d{9}$", phone.strip()))


# ---------------------------------------------------------
# ROUTES: STOREFRONT PAGE
# ---------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------
# MODULE 1: USER AUTHENTICATION & PROFILE MANAGEMENT
# ---------------------------------------------------------
@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""

    if len(full_name) < 2:
        return jsonify({"error": "Full name must be at least 2 characters."}), 400
    if not is_valid_email(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if not is_valid_phone(phone):
        return jsonify({"error": "Enter a valid 10-digit Indian mobile number."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long."}), 400

    conn = get_db()
    try:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            return jsonify({"error": "An account with this email already exists."}), 409

        pw_hash = generate_password_hash(password)
        cur = conn.execute(
            "INSERT INTO users (full_name, email, phone, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (full_name, email, phone, pw_hash, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
        user_id = cur.lastrowid
        session["user_id"] = user_id

        return jsonify({
            "message": "Account created successfully.",
            "user": {"id": user_id, "full_name": full_name, "email": email, "phone": phone, "address": ""},
        }), 201
    finally:
        conn.close()


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    conn = get_db()
    try:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user or not check_password_hash(user["password_hash"], password):
            return jsonify({"error": "Invalid email or password."}), 401

        session["user_id"] = user["id"]
        return jsonify({
            "message": "Logged in successfully.",
            "user": {
                "id": user["id"],
                "full_name": user["full_name"],
                "email": user["email"],
                "phone": user["phone"],
                "address": user["address"],
            },
        })
    finally:
        conn.close()


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out successfully."})


@app.route("/api/auth/me", methods=["GET"])
def get_me():
    if "user_id" not in session:
        return jsonify({"user": None})
    conn = get_db()
    try:
        user = conn.execute(
            "SELECT id, full_name, email, phone, address FROM users WHERE id = ?",
            (session["user_id"],),
        ).fetchone()
        return jsonify({"user": dict(user) if user else None})
    finally:
        conn.close()


@app.route("/api/profile", methods=["PUT"])
@login_required
def update_profile():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    phone = (data.get("phone") or "").strip()
    address = (data.get("address") or "").strip()

    if len(full_name) < 2:
        return jsonify({"error": "Full name must be at least 2 characters."}), 400
    if not is_valid_phone(phone):
        return jsonify({"error": "Enter a valid 10-digit Indian mobile number."}), 400

    conn = get_db()
    try:
        conn.execute(
            "UPDATE users SET full_name = ?, phone = ?, address = ? WHERE id = ?",
            (full_name, phone, address, session["user_id"]),
        )
        conn.commit()
        user = conn.execute(
            "SELECT id, full_name, email, phone, address FROM users WHERE id = ?",
            (session["user_id"],),
        ).fetchone()
        return jsonify({"message": "Profile updated successfully.", "user": dict(user)})
    finally:
        conn.close()


# ---------------------------------------------------------
# MODULE 2 & 3: PRODUCT CATALOGUE, SEARCH, FILTER & VARIANTS
# ---------------------------------------------------------
@app.route("/api/products", methods=["GET"])
def list_products():
    category = (request.args.get("category") or "").strip()
    search = (request.args.get("search") or "").strip().lower()

    conn = get_db()
    try:
        query = "SELECT * FROM products WHERE 1=1"
        params = []

        if category and category != "All":
            query += " AND category = ?"
            params.append(category)

        if search:
            query += " AND (LOWER(name) LIKE ? OR LOWER(description) LIKE ? OR LOWER(category) LIKE ?)"
            like_term = f"%{search}%"
            params.extend([like_term, like_term, like_term])

        products = conn.execute(query, params).fetchall()
        result = []
        for p in products:
            variants = conn.execute(
                "SELECT id, size, color, color_hex, stock FROM product_variants WHERE product_id = ?",
                (p["id"],),
            ).fetchall()
            variant_list = [dict(v) for v in variants]
            total_stock = sum(v["stock"] for v in variant_list)

            prod_dict = dict(p)
            prod_dict["variants"] = variant_list
            prod_dict["total_stock"] = total_stock
            prod_dict["in_stock"] = total_stock > 0
            result.append(prod_dict)

        return jsonify({"products": result})
    finally:
        conn.close()


@app.route("/api/products/<int:product_id>", methods=["GET"])
def get_product_detail(product_id):
    conn = get_db()
    try:
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        if not product:
            return jsonify({"error": "Product not found."}), 404

        variants = conn.execute(
            "SELECT id, size, color, color_hex, stock FROM product_variants WHERE product_id = ?",
            (product_id,),
        ).fetchall()
        variant_list = [dict(v) for v in variants]
        total_stock = sum(v["stock"] for v in variant_list)

        data = dict(product)
        data["variants"] = variant_list
        data["total_stock"] = total_stock
        data["in_stock"] = total_stock > 0
        return jsonify({"product": data})
    finally:
        conn.close()


# ---------------------------------------------------------
# MODULE 4: SHOPPING CART MANAGEMENT
# ---------------------------------------------------------
def build_cart_response(conn, user_id):
    rows = conn.execute(
        """
        SELECT c.id AS cart_item_id, c.quantity,
               v.id AS variant_id, v.size, v.color, v.color_hex, v.stock,
               p.id AS product_id, p.name, p.category, p.price, p.image_url
        FROM cart_items c
        JOIN product_variants v ON c.variant_id = v.id
        JOIN products p ON v.product_id = p.id
        WHERE c.user_id = ?
        ORDER BY c.id DESC
        """,
        (user_id,),
    ).fetchall()

    items = []
    subtotal = 0.0
    total_count = 0
    for r in rows:
        line_total = round(r["price"] * r["quantity"], 2)
        subtotal += line_total
        total_count += r["quantity"]
        item = dict(r)
        item["line_total"] = line_total
        items.append(item)

    subtotal = round(subtotal, 2)
    shipping_fee = 0.0 if (subtotal == 0 or subtotal >= 1999) else 99.0
    tax_amount = round(subtotal * 0.05, 2)  # 5% Apparel GST
    total_amount = round(subtotal + shipping_fee + tax_amount, 2)

    return {
        "items": items,
        "summary": {
            "total_items": total_count,
            "subtotal": subtotal,
            "shipping_fee": shipping_fee,
            "tax_amount": tax_amount,
            "total_amount": total_amount,
        },
    }


@app.route("/api/cart", methods=["GET"])
@login_required
def get_cart():
    conn = get_db()
    try:
        return jsonify(build_cart_response(conn, session["user_id"]))
    finally:
        conn.close()


@app.route("/api/cart/add", methods=["POST"])
@login_required
def add_to_cart():
    data = request.get_json(silent=True) or {}
    variant_id = data.get("variant_id")
    quantity = int(data.get("quantity") or 1)

    if not variant_id or quantity < 1:
        return jsonify({"error": "Please select a valid size, colour, and quantity."}), 400

    conn = get_db()
    try:
        variant = conn.execute(
            "SELECT id, stock FROM product_variants WHERE id = ?", (variant_id,)
        ).fetchone()
        if not variant:
            return jsonify({"error": "Selected product variant does not exist."}), 404
        if variant["stock"] <= 0:
            return jsonify({"error": "Selected variant is currently out of stock."}), 400

        existing = conn.execute(
            "SELECT id, quantity FROM cart_items WHERE user_id = ? AND variant_id = ?",
            (session["user_id"], variant_id),
        ).fetchone()

        new_qty = quantity + (existing["quantity"] if existing else 0)
        if new_qty > variant["stock"]:
            return jsonify({
                "error": f"Only {variant['stock']} unit(s) available in stock for this variant."
            }), 400

        if existing:
            conn.execute(
                "UPDATE cart_items SET quantity = ? WHERE id = ?",
                (new_qty, existing["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO cart_items (user_id, variant_id, quantity) VALUES (?, ?, ?)",
                (session["user_id"], variant_id, quantity),
            )

        conn.commit()
        resp = build_cart_response(conn, session["user_id"])
        resp["message"] = "Added to shopping bag."
        return jsonify(resp)
    finally:
        conn.close()


@app.route("/api/cart/update", methods=["PUT"])
@login_required
def update_cart_item():
    data = request.get_json(silent=True) or {}
    cart_item_id = data.get("cart_item_id")
    quantity = int(data.get("quantity") or 0)

    conn = get_db()
    try:
        item = conn.execute(
            """
            SELECT c.id, v.stock
            FROM cart_items c
            JOIN product_variants v ON c.variant_id = v.id
            WHERE c.id = ? AND c.user_id = ?
            """,
            (cart_item_id, session["user_id"]),
        ).fetchone()

        if not item:
            return jsonify({"error": "Cart item not found."}), 404

        if quantity <= 0:
            conn.execute("DELETE FROM cart_items WHERE id = ?", (cart_item_id,))
        else:
            if quantity > item["stock"]:
                return jsonify({
                    "error": f"Maximum available stock is {item['stock']} unit(s)."
                }), 400
            conn.execute("UPDATE cart_items SET quantity = ? WHERE id = ?", (quantity, cart_item_id))

        conn.commit()
        return jsonify(build_cart_response(conn, session["user_id"]))
    finally:
        conn.close()


@app.route("/api/cart/remove/<int:cart_item_id>", methods=["DELETE"])
@login_required
def remove_cart_item(cart_item_id):
    conn = get_db()
    try:
        conn.execute(
            "DELETE FROM cart_items WHERE id = ? AND user_id = ?",
            (cart_item_id, session["user_id"]),
        )
        conn.commit()
        return jsonify(build_cart_response(conn, session["user_id"]))
    finally:
        conn.close()


# ---------------------------------------------------------
# MODULE 5: CHECKOUT & ORDER MANAGEMENT
# ---------------------------------------------------------
@app.route("/api/orders", methods=["POST"])
@login_required
def place_order():
    data = request.get_json(silent=True) or {}
    shipping_name = (data.get("shipping_name") or "").strip()
    shipping_phone = (data.get("shipping_phone") or "").strip()
    shipping_address = (data.get("shipping_address") or "").strip()
    city = (data.get("city") or "").strip()
    pincode = (data.get("pincode") or "").strip()
    payment_method = (data.get("payment_method") or "UPI").strip()

    if len(shipping_name) < 2:
        return jsonify({"error": "Recipient full name is required."}), 400
    if not is_valid_phone(shipping_phone):
        return jsonify({"error": "Valid 10-digit mobile number is required."}), 400
    if len(shipping_address) < 8:
        return jsonify({"error": "Please provide complete street/house address."}), 400
    if len(city) < 2:
        return jsonify({"error": "City is required."}), 400
    if not re.match(r"^\d{6}$", pincode):
        return jsonify({"error": "Enter a valid 6-digit Indian PIN code."}), 400

    conn = get_db()
    try:
        cart_data = build_cart_response(conn, session["user_id"])
        items = cart_data["items"]
        if not items:
            return jsonify({"error": "Your shopping bag is empty."}), 400

        # Re-verify real-time stock before committing order
        for item in items:
            if item["quantity"] > item["stock"]:
                return jsonify({
                    "error": f"Insufficient stock for {item['name']} ({item['size']}, {item['color']})."
                }), 400

        summary = cart_data["summary"]
        order_number = f"MOD-{datetime.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
        created_at = datetime.now().strftime("%d %b %Y, %I:%M %p")

        cur = conn.execute(
            """
            INSERT INTO orders (
                order_number, user_id, shipping_name, shipping_phone, shipping_address,
                city, pincode, payment_method, subtotal, shipping_fee, tax_amount,
                total_amount, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Confirmed', ?)
            """,
            (
                order_number,
                session["user_id"],
                shipping_name,
                shipping_phone,
                shipping_address,
                city,
                pincode,
                payment_method,
                summary["subtotal"],
                summary["shipping_fee"],
                summary["tax_amount"],
                summary["total_amount"],
                created_at,
            ),
        )
        order_id = cur.lastrowid

        for item in items:
            conn.execute(
                """
                INSERT INTO order_items (
                    order_id, product_name, size, color, unit_price, quantity, line_total
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    item["name"],
                    item["size"],
                    item["color"],
                    item["price"],
                    item["quantity"],
                    item["line_total"],
                ),
            )
            # Deduct Inventory Stock
            conn.execute(
                "UPDATE product_variants SET stock = stock - ? WHERE id = ?",
                (item["quantity"], item["variant_id"]),
            )

        # Clear User's Cart
        conn.execute("DELETE FROM cart_items WHERE user_id = ?", (session["user_id"],))
        conn.commit()

        return jsonify({
            "message": "Order placed successfully!",
            "order": {
                "id": order_id,
                "order_number": order_number,
                "shipping_name": shipping_name,
                "shipping_phone": shipping_phone,
                "shipping_address": f"{shipping_address}, {city} - {pincode}",
                "payment_method": payment_method,
                "total_amount": summary["total_amount"],
                "created_at": created_at,
                "items": items,
            },
        }), 201
    finally:
        conn.close()


@app.route("/api/orders", methods=["GET"])
@login_required
def list_orders():
    conn = get_db()
    try:
        orders = conn.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC",
            (session["user_id"],),
        ).fetchall()

        result = []
        for o in orders:
            items = conn.execute(
                "SELECT * FROM order_items WHERE order_id = ?", (o["id"],)
            ).fetchall()
            order_dict = dict(o)
            order_dict["items"] = [dict(i) for i in items]
            result.append(order_dict)

        return jsonify({"orders": result})
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)