
import os

from flask import (
    Flask, render_template, session,
    redirect, url_for, request
)

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import json

from recommendation import get_recommendations
from demand_prediction import predict_demand
from edge_device import EdgeDevice


app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "smartcart_local_development_key"
)

database_url = os.environ.get("DATABASE_URL")

if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://", "postgresql://", 1
        )

    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///smartcart.db"

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


# Health check for cloud deployment
@app.route("/health")
def health():
    return {"status": "healthy"}, 200


# Make cart quantity available on every page
@app.context_processor
def inject_cart_count():
    cart_items = session.get("cart", [])

    cart_count = sum(
        item.get("quantity", 1)
        for item in cart_items
    )

    return {"cart_count": cart_count}


# Customer model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)


# Admin model
class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)


# Order model
class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    product_details = db.Column(db.Text, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), default="Placed")
    order_date = db.Column(db.DateTime, default=datetime.utcnow)


# Inventory model
class Inventory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, unique=True, nullable=False)
    product_name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, default=0)
    reorder_level = db.Column(db.Integer, default=5)


# Product details
products_list = [
    {"id": 1, "name": "Smartphone", "price": 15000},
    {"id": 2, "name": "Laptop", "price": 45000},
    {"id": 3, "name": "Headphones", "price": 2000}
]


# Home page
@app.route("/")
def home():
    return render_template("index.html")


# Products page
@app.route("/products")
def products():
    search_query = request.args.get("search", "").strip()

    if search_query:
        filtered_products = [
            product for product in products_list
            if search_query.lower() in product["name"].lower()
        ]
    else:
        filtered_products = products_list

    return render_template(
        "products.html",
        products=filtered_products,
        search_query=search_query
    )


# AI product recommendations
@app.route("/recommendations/<int:product_id>")
def recommendations(product_id):

    selected_product = next(
        (p.copy() for p in products_list if p["id"] == product_id),
        None
    )

    if not selected_product:
        return "Product not found.", 404

    selected_inventory = Inventory.query.filter_by(
        product_id=product_id
    ).first()

    selected_product["stock"] = (
        selected_inventory.stock if selected_inventory else 0
    )

    ai_results = get_recommendations(product_id)
    recommended_products = []

    for result in ai_results:
        product_info = next(
            (p.copy() for p in products_list if p["id"] == result["id"]),
            None
        )

        if product_info:
            inventory_item = Inventory.query.filter_by(
                product_id=product_info["id"]
            ).first()

            product_info["stock"] = (
                inventory_item.stock if inventory_item else 0
            )

            recommended_products.append(product_info)

    return render_template(
        "recommendations.html",
        selected_product=selected_product,
        recommended_products=recommended_products
    )


# Shopping cart
@app.route("/cart")
def cart():

    cart_items = session.get("cart", [])

    for item in cart_items:
        if "quantity" not in item:
            item["quantity"] = 1

    session["cart"] = cart_items
    session.modified = True

    total_amount = sum(
        item["price"] * item["quantity"]
        for item in cart_items
    )

    return render_template(
        "cart.html",
        cart_items=cart_items,
        total_amount=total_amount
    )


# Add to cart
@app.route("/add_to_cart/<int:product_id>")
def add_to_cart(product_id):

    product = next(
        (p for p in products_list if p["id"] == product_id),
        None
    )

    if product:
        cart_items = session.get("cart", [])

        for item in cart_items:
            if "quantity" not in item:
                item["quantity"] = 1

        found = False

        for item in cart_items:
            if item["id"] == product_id:
                item["quantity"] += 1
                found = True
                break

        if not found:
            new_item = product.copy()
            new_item["quantity"] = 1
            cart_items.append(new_item)

        session["cart"] = cart_items
        session.modified = True

    return redirect(url_for("cart"))


# Remove one quantity from cart
@app.route("/remove_from_cart/<int:product_id>")
def remove_from_cart(product_id):

    cart_items = session.get("cart", [])
    updated_cart = []

    for item in cart_items:

        if item["id"] == product_id:

            quantity = item.get("quantity", 1)

            if quantity > 1:
                item["quantity"] = quantity - 1
                updated_cart.append(item)

        else:
            updated_cart.append(item)

    session["cart"] = updated_cart
    session.modified = True

    return redirect(url_for("cart"))


# Clear entire cart
@app.route("/clear_cart")
def clear_cart():
    session["cart"] = []
    session.modified = True

    return redirect(url_for("cart"))


# Customer registration
@app.route("/register", methods=["GET", "POST"])
def register():

    message = ""

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not username or not email or not password:
            message = "Please fill in all fields."

        elif password != confirm_password:
            message = "Passwords do not match!"

        elif User.query.filter_by(email=email).first():
            message = "Email already registered!"

        else:
            hashed_password = generate_password_hash(password)

            new_user = User(
                username=username,
                email=email,
                password=hashed_password
            )

            db.session.add(new_user)
            db.session.commit()

            message = "Registration successful! You can now log in."

    return render_template("register.html", message=message)


# Customer login
@app.route("/login", methods=["GET", "POST"])
def login():

    message = ""

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            session["user_id"] = user.id
            session["username"] = user.username

            return redirect(url_for("home"))

        message = "Invalid email or password!"

    return render_template("login.html", message=message)


# Customer logout
@app.route("/logout")
def logout():

    session.pop("user_id", None)
    session.pop("username", None)

    return redirect(url_for("home"))


# Place order with automatic stock reduction
@app.route("/place_order", methods=["POST"])
def place_order():

    if "user_id" not in session:
        return redirect(url_for("login"))

    cart_items = session.get("cart", [])

    if not cart_items:
        return redirect(url_for("cart"))

    inventory_updates = []
    total_amount = 0

    for item in cart_items:

        product_id = item.get("id")
        quantity = item.get("quantity", 1)

        if (
            not isinstance(product_id, int)
            or not isinstance(quantity, int)
            or quantity <= 0
        ):
            return "Invalid cart details. Please clear your cart and try again.", 400

        inventory_item = Inventory.query.filter_by(
            product_id=product_id
        ).with_for_update().first()

        if not inventory_item:
            return f"Product ID {product_id} is not available.", 400

        if inventory_item.stock < quantity:
            return (
                f"Insufficient stock for {inventory_item.product_name}. "
                f"Available stock: {inventory_item.stock}. "
                f"Requested quantity: {quantity}.",
                400
            )

        inventory_updates.append((inventory_item, quantity))
        total_amount += inventory_item.price * quantity

    for inventory_item, quantity in inventory_updates:
        inventory_item.stock -= quantity

    order = Order(
        user_id=session["user_id"],
        product_details=json.dumps(cart_items),
        total_amount=total_amount,
        status="Placed"
    )

    try:
        db.session.add(order)
        db.session.commit()

    except Exception:
        db.session.rollback()
        return "Order could not be placed. Please try again.", 500

    session["cart"] = []
    session.modified = True

    return redirect(url_for("my_orders"))


# Customer order history
@app.route("/my_orders")
def my_orders():

    if "user_id" not in session:
        return redirect(url_for("login"))

    orders = Order.query.filter_by(
        user_id=session["user_id"]
    ).order_by(Order.order_date.desc()).all()

    return render_template(
        "my_orders.html",
        orders=orders
    )


# Admin login
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    message = ""

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        admin = Admin.query.filter_by(username=username).first()

        if admin and check_password_hash(admin.password, password):
            session["admin_id"] = admin.id
            session["admin_username"] = admin.username

            return redirect(url_for("admin_dashboard"))

        message = "Invalid admin username or password!"

    return render_template(
        "admin_login.html",
        message=message
    )


# Admin dashboard
@app.route("/admin/dashboard")
def admin_dashboard():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    total_customers = User.query.count()
    total_orders = Order.query.count()
    total_products = len(products_list)

    total_sales = db.session.query(
        db.func.sum(Order.total_amount)
    ).scalar() or 0

    low_stock_products = Inventory.query.filter(
        Inventory.stock <= Inventory.reorder_level
    ).order_by(Inventory.stock.asc()).all()

    low_stock_count = len(low_stock_products)

    demand_predictions = []

    for product in products_list:

        prediction = predict_demand(product["name"].lower())

        inventory_item = Inventory.query.filter_by(
            product_id=product["id"]
        ).first()

        current_stock = (
            inventory_item.stock if inventory_item else 0
        )

        if prediction:
            predicted_demand = prediction["total_predicted_demand"]

            demand_predictions.append({
                "product": prediction["product"],
                "daily_predictions": prediction["predictions"],
                "total_demand": predicted_demand,
                "current_stock": current_stock,
                "additional_stock_needed": max(
                    0, predicted_demand - current_stock
                )
            })

    return render_template(
        "admin_dashboard.html",
        total_customers=total_customers,
        total_orders=total_orders,
        total_products=total_products,
        total_sales=total_sales,
        low_stock_products=low_stock_products,
        low_stock_count=low_stock_count,
        demand_predictions=demand_predictions
    )


# Admin Edge Computing monitor
@app.route("/admin/edge-monitor")
def admin_edge_monitor():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    inventory_items = Inventory.query.order_by(
        Inventory.product_id
    ).all()

    local_inventory = [
        {
            "product_name": item.product_name,
            "stock": item.stock,
            "reorder_level": item.reorder_level
        }
        for item in inventory_items
    ]

    edge_device = EdgeDevice()
    edge_alerts = edge_device.check_inventory(local_inventory)

    return render_template(
        "edge_monitor.html",
        inventory_items=inventory_items,
        alerts=edge_alerts,
        device_name=edge_device.device_name,
        monitoring_time=datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    )


# Admin: View customer orders
@app.route("/admin/orders")
def admin_orders():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    orders = Order.query.order_by(
        Order.order_date.desc()
    ).all()

    order_rows = []

    for order in orders:
        customer = db.session.get(User, order.user_id)

        try:
            items = json.loads(order.product_details)
        except (json.JSONDecodeError, TypeError):
            items = []

        order_rows.append({
            "order": order,
            "customer": customer,
            "items": items
        })

    return render_template(
        "admin_orders.html",
        order_rows=order_rows
    )


# Admin: Update order status
@app.route(
    "/admin/update_order_status/<int:order_id>",
    methods=["POST"]
)
def update_order_status(order_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    order = db.session.get(Order, order_id)

    if order:
        new_status = request.form.get("status", "")

        allowed_statuses = [
            "Placed",
            "Processing",
            "Shipped",
            "Delivered"
        ]

        if new_status in allowed_statuses:
            order.status = new_status
            db.session.commit()

    return redirect(url_for("admin_orders"))


# Admin: Inventory management
@app.route("/admin/inventory")
def admin_inventory():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    inventory_items = Inventory.query.order_by(
        Inventory.product_id
    ).all()

    low_stock_count = Inventory.query.filter(
        Inventory.stock <= Inventory.reorder_level
    ).count()

    return render_template(
        "admin_inventory.html",
        inventory_items=inventory_items,
        low_stock_count=low_stock_count
    )


# Admin: Update product stock
@app.route(
    "/admin/update_stock/<int:product_id>",
    methods=["POST"]
)
def update_stock(product_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    inventory_item = Inventory.query.filter_by(
        product_id=product_id
    ).first()

    if not inventory_item:
        return "Product not found.", 404

    new_stock = request.form.get("stock", "").strip()

    try:
        new_stock = int(new_stock)

        if new_stock < 0:
            return "Stock cannot be negative.", 400

    except ValueError:
        return "Please enter a valid whole number for stock.", 400

    inventory_item.stock = new_stock
    db.session.commit()

    return redirect(url_for("admin_inventory"))


# Admin logout
@app.route("/admin/logout")
def admin_logout():

    session.pop("admin_id", None)
    session.pop("admin_username", None)

    return redirect(url_for("admin_login"))


# Create database tables and initial records
with app.app_context():

    db.create_all()

    default_admin = Admin.query.filter_by(
        username="admin"
    ).first()

    if not default_admin:
        new_admin = Admin(
            username="admin",
            password=generate_password_hash("Admin@123")
        )
        db.session.add(new_admin)

    initial_inventory = [
        {
            "product_id": 1,
            "product_name": "Smartphone",
            "price": 15000,
            "stock": 20,
            "reorder_level": 5
        },
        {
            "product_id": 2,
            "product_name": "Laptop",
            "price": 45000,
            "stock": 10,
            "reorder_level": 3
        },
        {
            "product_id": 3,
            "product_name": "Headphones",
            "price": 2000,
            "stock": 30,
            "reorder_level": 5
        }
    ]

    for product in initial_inventory:

        existing_product = Inventory.query.filter_by(
            product_id=product["product_id"]
        ).first()

        if not existing_product:
            new_product = Inventory(**product)
            db.session.add(new_product)

    db.session.commit()


if __name__ == "__main__":
    app.run(debug=True)
