import sqlite3
import datetime
import random

def create_complex_database(db_name: str = "example.db"):
    """
    Create a more complete and complex SQLite database for thoroughly testing your SQL agent.
    
    Schema:
    - customers: customer details (with premium status and registration date)
    - products: products with categories, prices, stock, and launch dates
    - orders: orders with status, dates, and total amounts
    - order_items: line items (many-to-many relationship)
    
    Data:
    - 10 customers from various countries
    - 10 products across categories (Electronics, Home Appliances, Sports, Books)
    - 50 orders spread across 2024–2025
    - Multiple items per order, realistic quantities and calculated totals
    """
    conn = sqlite3.connect(db_name)
    cursor = conn.cursor()

    # Customers table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS customers (
        customer_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT UNIQUE,
        country TEXT NOT NULL,
        registration_date DATE NOT NULL,
        is_premium BOOLEAN NOT NULL DEFAULT 0
    )
    """)

    # Products table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS products (
        product_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price REAL NOT NULL,
        stock_quantity INTEGER NOT NULL,
        launch_date DATE
    )
    """)

    # Orders table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL,
        order_date DATETIME NOT NULL,
        total_amount REAL NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('pending', 'shipped', 'delivered', 'cancelled')),
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    )
    """)

    # Order items table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS order_items (
        order_item_id INTEGER PRIMARY KEY,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        unit_price REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(order_id),
        FOREIGN KEY (product_id) REFERENCES products(product_id)
    )
    """)

    # Insert customers
    customers = [
        (1, "Alice Johnson", "alice@example.com", "USA", "2023-01-15", 1),
        (2, "Bob Smith", "bob@example.com", "Canada", "2023-02-20", 0),
        (3, "Charlie Brown", "charlie@example.com", "UK", "2023-03-10", 1),
        (4, "Diana Prince", "diana@example.com", "Germany", "2023-04-05", 0),
        (5, "Ethan Hunt", "ethan@example.com", "France", "2023-05-12", 1),
        (6, "Fiona Gallagher", "fiona@example.com", "Australia", "2023-06-18", 0),
        (7, "George Costanza", "george@example.com", "USA", "2023-07-22", 1),
        (8, "Hannah Montana", "hannah@example.com", "USA", "2023-08-30", 0),
        (9, "Ian Malcolm", "ian@example.com", "UK", "2023-09-14", 1),
        (10, "Julia Roberts", "julia@example.com", "Canada", "2023-10-25", 0),
    ]
    cursor.executemany("INSERT OR REPLACE INTO customers VALUES (?, ?, ?, ?, ?, ?)", customers)

    # Insert products
    products = [
        (101, "Laptop Pro", "Electronics", 1499.99, 50, "2023-01-01"),
        (102, "Wireless Mouse", "Electronics", 49.99, 200, "2023-02-01"),
        (103, "Mechanical Keyboard", "Electronics", 129.99, 150, "2023-02-15"),
        (104, "Noise-Cancelling Headphones", "Electronics", 299.99, 80, "2023-03-01"),
        (105, "Coffee Maker", "Home Appliances", 89.99, 100, "2023-04-01"),
        (106, "Running Shoes", "Sports", 119.99, 120, "2023-05-01"),
        (107, "Yoga Mat", "Sports", 39.99, 300, "2023-05-15"),
        (108, "Fiction Novel", "Books", 19.99, 500, "2023-06-01"),
        (109, "Cookbook", "Books", 34.99, 200, "2023-07-01"),
        (110, "Desk Lamp", "Home Appliances", 59.99, 150, "2023-08-01"),
    ]
    cursor.executemany("INSERT OR REPLACE INTO products VALUES (?, ?, ?, ?, ?, ?)", products)

    # Generate 50 realistic orders
    random.seed(42)  # Reproducible data
    statuses = ['pending', 'shipped', 'delivered', 'cancelled']
    start_date = datetime.datetime(2024, 1, 1)
    end_date = datetime.datetime(2025, 12, 30)

    order_id = 1
    for _ in range(50):
        customer_id = random.randint(1, 10)
        order_date = start_date + datetime.timedelta(days=random.randint(0, (end_date - start_date).days))
        num_items = random.randint(1, 5)
        total_amount = 0.0

        # Insert order (temporary total 0)
        cursor.execute("""
        INSERT INTO orders (order_id, customer_id, order_date, total_amount, status)
        VALUES (?, ?, ?, 0.0, ?)
        """, (order_id, customer_id, order_date.strftime('%Y-%m-%d %H:%M:%S'), random.choice(statuses)))

        # Add order items
        for _ in range(num_items):
            product_id = random.choice([p[0] for p in products])
            quantity = random.randint(1, 5)
            cursor.execute("SELECT price FROM products WHERE product_id = ?", (product_id,))
            unit_price = cursor.fetchone()[0]
            subtotal = quantity * unit_price
            total_amount += subtotal

            cursor.execute("""
            INSERT INTO order_items (order_id, product_id, quantity, unit_price)
            VALUES (?, ?, ?, ?)
            """, (order_id, product_id, quantity, unit_price))

        # Update total_amount
        cursor.execute("UPDATE orders SET total_amount = ? WHERE order_id = ?", (round(total_amount, 2), order_id))
        order_id += 1

    conn.commit()
    conn.close()
    print(f"Complex database '{db_name}' created successfully!")
    print("   - 10 customers")
    print("   - 10 products")
    print("   - 50 orders with varying statuses")
    print("   - Multiple line items per order")

if __name__ == "__main__":
    create_complex_database()