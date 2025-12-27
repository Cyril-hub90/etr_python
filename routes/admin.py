from flask import Blueprint, render_template, redirect, url_for, request, session, flash, send_file
from models import db, Product, Category, User, Order
from sqlalchemy import func
from datetime import datetime, timedelta
import io

# For PDF Generation
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

admin_bp = Blueprint('admin_bp', __name__)

# Admin session check decorator
def admin_required(func):
    def wrapper(*args, **kwargs):
        if session.get('user_role') != 'admin':
            flash("Admin access required.", "danger")
            return redirect(url_for('auth_bp.login'))
        return func(*args, **kwargs)
    wrapper.__name__ = func.__name__
    return wrapper

# ---------------------
# Dashboard
# ---------------------
@admin_bp.route('/dashboard')
@admin_required
def dashboard():
    return render_template('dashboard.html')

# ---------------------
# Products CRUD
# ---------------------
@admin_bp.route('/products')
@admin_required
def products():
    products = Product.query.all()
    categories = Category.query.all()
    return render_template('products.html', products=products, categories=categories)

@admin_bp.route('/products/add', methods=['POST'])
@admin_required
def add_product():
    name = request.form['name']
    category_id = request.form['category_id']
    price = float(request.form['price'])
    stock = int(request.form['stock'])
    product = Product(name=name, category_id=category_id, price=price, stock=stock)
    db.session.add(product)
    db.session.commit()
    flash("Product added successfully!", "success")
    return redirect(url_for('admin_bp.products'))

@admin_bp.route('/products/edit/<int:id>', methods=['POST'])
@admin_required
def edit_product(id):
    product = Product.query.get_or_404(id)
    product.name = request.form['name']
    product.category_id = request.form['category_id']
    product.price = float(request.form['price'])
    product.stock = int(request.form['stock'])
    db.session.commit()
    flash("Product updated successfully!", "success")
    return redirect(url_for('admin_bp.products'))

@admin_bp.route('/products/delete/<int:id>')
@admin_required
def delete_product(id):
    product = Product.query.get_or_404(id)
    db.session.delete(product)
    db.session.commit()
    flash("Product deleted successfully!", "success")
    return redirect(url_for('admin_bp.products'))

# ---------------------
# Categories CRUD
# ---------------------
@admin_bp.route('/categories')
@admin_required
def categories():
    categories = Category.query.all()
    return render_template('categories.html', categories=categories)

@admin_bp.route('/categories/add', methods=['POST'])
@admin_required
def add_category():
    name = request.form['name']
    description = request.form['description']
    category = Category(name=name, description=description)
    db.session.add(category)
    db.session.commit()
    flash("Category added successfully!", "success")
    return redirect(url_for('admin_bp.categories'))

@admin_bp.route('/categories/edit/<int:id>', methods=['POST'])
@admin_required
def edit_category(id):
    category = Category.query.get_or_404(id)
    category.name = request.form['name']
    category.description = request.form['description']
    db.session.commit()
    flash("Category updated successfully!", "success")
    return redirect(url_for('admin_bp.categories'))

@admin_bp.route('/categories/delete/<int:id>')
@admin_required
def delete_category(id):
    category = Category.query.get_or_404(id)
    db.session.delete(category)
    db.session.commit()
    flash("Category deleted successfully!", "success")
    return redirect(url_for('admin_bp.categories'))

# ---------------------
# Orders Management
# ---------------------
@admin_bp.route('/orders')
@admin_required
def orders():
    orders = Order.query.order_by(Order.order_date.desc()).all()
    return render_template('orders.html', orders=orders)

@admin_bp.route('/orders/approve/<int:id>')
@admin_required
def approve_order(id):
    order = Order.query.get_or_404(id)
    order.status = 'approved'
    order.decline_reason = None
    db.session.commit()
    flash(f"Order #{id} approved!", "success")
    return redirect(url_for('admin_bp.orders'))

@admin_bp.route('/orders/decline/<int:id>', methods=['POST'])
@admin_required
def decline_order(id):
    order = Order.query.get_or_404(id)
    reason = request.form.get('reason')
    if not reason:
        flash("Please provide a reason for declining.", "danger")
        return redirect(url_for('admin_bp.orders'))
    order.status = 'declined'
    order.decline_reason = reason
    db.session.commit()
    flash(f"Order #{id} declined.", "warning")
    return redirect(url_for('admin_bp.orders'))

@admin_bp.route('/orders/ship/<int:id>')
@admin_required
def ship_order(id):
    order = Order.query.get_or_404(id)
    current_status = order.status.lower().strip() if order.status else ""
    if current_status == 'approved':
        order.status = 'shipped'
        db.session.commit()
        flash(f"Order #{id} marked as Shipped!", "info")
    else:
        flash(f"Failed to ship: Current status is '{order.status}'.", "danger")
    return redirect(url_for('admin_bp.orders'))

@admin_bp.route('/orders/deliver/<int:id>')
@admin_required
def deliver_order(id):
    order = Order.query.get_or_404(id)
    current_status = order.status.lower().strip() if order.status else ""
    if current_status == 'shipped':
        order.status = 'delivered'
        db.session.commit()
        flash(f"Order #{id} marked as Delivered!", "success")
    else:
        flash(f"Failed to deliver: Current status is '{order.status}'.", "danger")
    return redirect(url_for('admin_bp.orders'))

# ---------------------
# Users Management
# ---------------------
@admin_bp.route('/users')
@admin_required
def users():
    users = User.query.all()
    return render_template('users.html', users=users)

@admin_bp.route('/users/toggle_status/<int:id>')
@admin_required
def toggle_user_status(id):
    user = User.query.get_or_404(id)
    user.status = 'active' if user.status == 'inactive' else 'inactive'
    db.session.commit()
    flash("User status updated!", "success")
    return redirect(url_for('admin_bp.users'))

@admin_bp.route('/users/reset_password/<int:id>')
@admin_required
def reset_user_password(id):
    user = User.query.get_or_404(id)
    user.password = "123456"
    db.session.commit()
    flash(f"{user.name}'s password reset to 123456", "info")
    return redirect(url_for('admin_bp.users'))

# ---------------------
# Sales Reports
# ---------------------
@admin_bp.route('/sales_reports')
@admin_required
def sales_reports():
    today = datetime.now()
    
    # Daily Sales
    daily_sales = db.session.query(func.sum(Order.total_amount)).filter(
        func.date(Order.order_date) == today.date(),
        Order.status == 'delivered'
    ).scalar() or 0

    # Weekly Sales
    last_week = today - timedelta(days=7)
    weekly_sales = db.session.query(func.sum(Order.total_amount)).filter(
        Order.order_date >= last_week,
        Order.status == 'delivered'
    ).scalar() or 0

    # Monthly Sales
    monthly_sales = db.session.query(func.sum(Order.total_amount)).filter(
        func.extract('month', Order.order_date) == today.month,
        func.extract('year', Order.order_date) == today.year,
        Order.status == 'delivered'
    ).scalar() or 0

    delivered_orders = Order.query.filter_by(status='delivered').order_by(Order.order_date.desc()).all()

    return render_template('sales_reports.html', 
                           daily=daily_sales, 
                           weekly=weekly_sales, 
                           monthly=monthly_sales, 
                           orders=delivered_orders)

@admin_bp.route('/sales_reports/pdf')
@admin_required
def export_pdf():
    orders = Order.query.filter_by(status='delivered').all()
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    p.setFont("Helvetica-Bold", 16)
    p.drawString(200, height - 50, "OFFICIAL SALES REPORT")
    p.setFont("Helvetica", 10)
    p.drawString(50, height - 70, f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    p.line(50, height - 75, 550, height - 75)

    y = height - 100
    p.setFont("Helvetica-Bold", 11)
    p.drawString(50, y, "Order ID")
    p.drawString(150, y, "Date")
    p.drawString(300, y, "User ID")
    p.drawString(450, y, "Amount")
    
    p.setFont("Helvetica", 10)
    total_revenue = 0
    y -= 20
    
    for order in orders:
        if y < 50:
            p.showPage()
            y = height - 50
        p.drawString(50, y, f"#{order.id}")
        p.drawString(150, y, str(order.order_date.strftime('%Y-%m-%d')))
        p.drawString(300, y, f"User {order.user_id}")
        p.drawString(450, y, f"P{order.total_amount:,.2f}")
        total_revenue += float(order.total_amount)
        y -= 20

    p.line(50, y, 550, y)
    p.setFont("Helvetica-Bold", 12)
    p.drawString(350, y - 30, f"Total Revenue: P{total_revenue:,.2f}")
    p.showPage()
    p.save()
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name="sales_report.pdf", mimetype='application/pdf')

# ---------------------
# Admin Profile
# ---------------------
@admin_bp.route('/profile')
@admin_required
def view_profile():
    # Assuming user_id is stored in session during login
    user_id = session.get('user_id')
    admin_user = User.query.get_or_404(user_id)
    return render_template('admin_profile.html', user=admin_user)

@admin_bp.route('/profile/change-password', methods=['GET', 'POST'])
@admin_required
def change_password():
    if request.method == 'POST':
        user_id = session.get('user_id')
        user = User.query.get(user_id)
        
        new_pass = request.form.get('new_password')
        confirm_pass = request.form.get('confirm_password')
        
        if new_pass != confirm_pass:
            flash("Passwords do not match!", "danger")
        else:
            user.password = new_pass  # In a real app, hash this!
            db.session.commit()
            flash("Password updated successfully!", "success")
            return redirect(url_for('admin_bp.dashboard'))
            
    return render_template('change_password.html')