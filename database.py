import sqlite3
import os

DB_NAME = os.getenv("DATABASE_NAME", "modave.db")

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Users Table (Module 1)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            address TEXT DEFAULT '',
            city TEXT DEFAULT '',
            pincode TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # 2. Products Table (Module 2)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL CHECK(category IN ('Men', 'Women', 'Kids', 'Accessories')),
            price REAL NOT NULL,
            description TEXT NOT NULL,
            image_url TEXT NOT NULL,
            badge TEXT DEFAULT ''
        )
    ''')

    # 3. Product Variants Table (Module 3 - Size, Colour & Stock Accuracy)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS product_variants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            size TEXT NOT NULL,
            colour TEXT NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
            UNIQUE(product_id, size, colour)
        )
    ''')

    # 4. Orders Table (Module 5)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            shipping_name TEXT NOT NULL,
            shipping_phone TEXT NOT NULL,
            shipping_address TEXT NOT NULL,
            shipping_city TEXT NOT NULL,
            shipping_pincode TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            subtotal REAL NOT NULL,
            shipping_fee REAL NOT NULL,
            total_amount REAL NOT NULL,
            status TEXT DEFAULT 'Confirmed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    # 5. Order Items Table (Module 5)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            variant_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            size TEXT NOT NULL,
            colour TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
        )
    ''')

    # Seed Initial Fashion Catalogue if empty
    cursor.execute("SELECT COUNT(*) FROM products")
    if cursor.fetchone()[0] == 0:
        sample_products = [
            ("Structured Linen Blazer", "Men", 3499.00,
             "Tailored breathable European linen blend blazer designed for sharp smart-casual styling.",
             "https://images.unsplash.com/photo-1594938298603-c8148c4dae35?auto=format&fit=crop&w=800&q=80", "Bestseller"),
            ("Oversized Supima Cotton Tee", "Men", 1199.00,
             "Heavyweight 240 GSM Supima cotton t-shirt with a relaxed drop-shoulder silhouette.",
             "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=800&q=80", "New Arrival"),
            ("Pleated Satin Midi Dress", "Women", 2899.00,
             "Fluid drape satin midi dress with subtle waist cinching and minimalist evening elegance.",
             "https://images.unsplash.com/photo-1595777457583-95e059d581b8?auto=format&fit=crop&w=800&q=80", "Trending"),
            ("High-Waist Tailored Trousers", "Women", 2199.00,
             "Wide-leg crepe trousers engineered for all-day comfort from desk to dinner.",
             "https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?auto=format&fit=crop&w=800&q=80", ""),
            ("Organic Cotton Denim Jacket", "Kids", 1699.00,
             "Soft-washed durable organic denim jacket with easy snap buttons for everyday play.",
             "https://images.unsplash.com/photo-1519238263530-99bdd11df2ea?auto=format&fit=crop&w=800&q=80", "Kids Pick"),
            ("Essential Chino Co-ord Set", "Kids", 1399.00,
             "Breathable cotton shirt and stretch chino shorts combo crafted for active comfort.",
             "https://images.unsplash.com/photo-1503919545889-aef636e10ad4?auto=format&fit=crop&w=800&q=80", ""),
            ("Minimalist Chronograph Watch", "Accessories", 4299.00,
             "Brushed stainless steel case with Italian vegan leather strap and sapphire-coated glass.",
             "https://images.unsplash.com/photo-1524592094714-0f0654e20314?auto=format&fit=crop&w=800&q=80", "Limited"),
            ("Structured Crossbody Tote", "Accessories", 2499.00,
             "Architectural pebbled-finish crossbody bag with detachable strap and magnetic closure.",
             "https://images.unsplash.com/photo-1584917865442-de89df76afd3?auto=format&fit=crop&w=800&q=80", "Editor's Choice")
        ]

        cursor.executemany(
            "INSERT INTO products (name, category, price, description, image_url, badge) VALUES (?, ?, ?, ?, ?, ?)",
            sample_products
        )

        # Variants (product_id, size, colour, stock)
        variants = [
            # Product 1: Men Blazer
            (1, "S", "Beige", 5), (1, "M", "Beige", 8), (1, "L", "Beige", 4),
            (1, "M", "Navy", 6), (1, "L", "Navy", 0),
            # Product 2: Men Tee
            (2, "S", "Obsidian Black", 12), (2, "M", "Obsidian Black", 15), (2, "L", "Obsidian Black", 10),
            (2, "M", "Ivory", 7), (2, "XL", "Ivory", 3),
            # Product 3: Women Dress
            (3, "XS", "Emerald", 4), (3, "S", "Emerald", 7), (3, "M", "Emerald", 5),
            (3, "S", "Champagne", 6), (3, "M", "Champagne", 0),
            # Product 4: Women Trousers
            (4, "S", "Charcoal", 9), (4, "M", "Charcoal", 11), (4, "L", "Charcoal", 6),
            (4, "M", "Sand", 5),
            # Product 5: Kids Denim Jacket
            (5, "4-6Y", "Classic Blue", 8), (5, "6-8Y", "Classic Blue", 6), (5, "8-10Y", "Classic Blue", 4),
            # Product 6: Kids Co-ord
            (6, "4-6Y", "Olive", 10), (6, "6-8Y", "Olive", 7), (6, "8-10Y", "Mustard", 5),
            # Product 7: Watch
            (7, "One Size", "Tan / Silver", 6), (7, "One Size", "Midnight Black", 4),
            # Product 8: Bag
            (8, "One Size", "Cognac", 8), (8, "One Size", "Jet Black", 5)
        ]

        cursor.executemany(
            "INSERT INTO product_variants (product_id, size, colour, stock) VALUES (?, ?, ?, ?)",
            variants
        )

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("MODAVÉ database initialized successfully.")