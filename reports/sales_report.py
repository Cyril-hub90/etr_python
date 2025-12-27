from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from models import Order
from datetime import date

def generate_daily_report():
    orders = Order.query.filter(Order.order_date >= date.today()).all()

    c = canvas.Canvas("daily_sales.pdf", pagesize=letter)
    y = 750
    for o in orders:
        c.drawString(50, y, f"Order #{o.id} - ₱{o.total_amount}")
        y -= 20

    c.save()
