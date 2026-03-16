from flask import Blueprint, render_template, request, session, redirect, url_for, flash, make_response
from app.models import Receipt, Charge, Patient, Therapist
from app.database import db
from datetime import datetime, date

bp = Blueprint("receipts", __name__)


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("therapist_id"):
            return redirect(url_for("main.index"))
        return f(*args, **kwargs)
    return decorated


@bp.route("/")
@login_required
def index():
    therapist_id = session["therapist_id"]
    receipts = (
        Receipt.query.filter_by(therapist_id=therapist_id)
        .order_by(Receipt.issued_at.desc())
        .all()
    )
    patients = Patient.query.filter_by(therapist_id=therapist_id).order_by(Patient.first_name).all()
    return render_template("receipts/index.html", receipts=receipts, patients=patients)


@bp.route("/gerar", methods=["POST"])
@login_required
def generate():
    therapist_id = session["therapist_id"]
    patient_id = request.form.get("patient_id")
    charge_id = request.form.get("charge_id")
    amount_str = request.form.get("amount", "").replace(",", ".")
    description = request.form.get("description", "").strip()
    issued_at_str = request.form.get("issued_at", "")

    try:
        amount = float(amount_str)
    except ValueError:
        flash("Valor inválido.", "error")
        return redirect(url_for("receipts.index"))

    issued_at = date.today()
    if issued_at_str:
        try:
            issued_at = datetime.strptime(issued_at_str, "%Y-%m-%d").date()
        except ValueError:
            pass

    r = Receipt(
        patient_id=int(patient_id),
        therapist_id=therapist_id,
        charge_id=int(charge_id) if charge_id else None,
        amount=amount,
        description=description,
        issued_at=issued_at,
    )
    db.session.add(r)

    if charge_id:
        c = Charge.query.get(int(charge_id))
        if c:
            c.status = "pago"
            c.paid_date = date.today()

    db.session.commit()
    flash("Recibo gerado.", "success")
    return redirect(url_for("receipts.view", receipt_id=r.id))


@bp.route("/<int:receipt_id>")
@login_required
def view(receipt_id):
    receipt = Receipt.query.get_or_404(receipt_id)
    return render_template("receipts/view.html", receipt=receipt)


@bp.route("/<int:receipt_id>/imprimir")
@login_required
def print_receipt(receipt_id):
    receipt = Receipt.query.get_or_404(receipt_id)
    return render_template("receipts/print.html", receipt=receipt)
