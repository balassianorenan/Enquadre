from flask import Blueprint, render_template, request, session, redirect, url_for, flash
from app.models import Charge, Patient, Session as AppSession, Therapist
from app.database import db
from datetime import datetime, date
from sqlalchemy import func

bp = Blueprint("finance", __name__)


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
    today = date.today()

    month_str = request.args.get("mes", today.strftime("%Y-%m"))
    try:
        month_date = datetime.strptime(month_str + "-01", "%Y-%m-%d").date()
    except ValueError:
        month_date = today.replace(day=1)

    if month_date.month == 12:
        next_month = month_date.replace(year=month_date.year + 1, month=1)
    else:
        next_month = month_date.replace(month=month_date.month + 1)

    # Sessions done this month
    sessions_done = (
        AppSession.query.filter_by(therapist_id=therapist_id, status="realizada")
        .filter(func.date(AppSession.scheduled_at) >= month_date)
        .filter(func.date(AppSession.scheduled_at) < next_month)
        .all()
    )
    realized_income = sum(
        (s.patient.session_value or 0) for s in sessions_done if s.patient
    )

    # Charges this month
    charges = (
        Charge.query.filter_by(therapist_id=therapist_id)
        .filter(Charge.due_date >= month_date)
        .filter(Charge.due_date < next_month)
        .order_by(Charge.due_date)
        .all()
    )

    pending = sum(c.amount for c in charges if c.status == "pendente")
    received = sum(c.amount for c in charges if c.status == "pago")

    # Per-patient balance
    patients = Patient.query.filter_by(therapist_id=therapist_id, status="ativo").all()
    patient_balances = []
    for p in patients:
        pending_charges = [c for c in p.charges if c.status == "pendente"]
        if pending_charges:
            total = sum(c.amount for c in pending_charges)
            patient_balances.append({"patient": p, "total": total, "charges": pending_charges})

    all_patients = Patient.query.filter_by(therapist_id=therapist_id).order_by(Patient.first_name).all()

    return render_template(
        "finance/index.html",
        month_date=month_date,
        month_str=month_str,
        charges=charges,
        pending=pending,
        received=received,
        realized_income=realized_income,
        patient_balances=patient_balances,
        sessions_count=len(sessions_done),
        all_patients=all_patients,
    )


@bp.route("/cobranca/nova", methods=["POST"])
@login_required
def new_charge():
    therapist_id = session["therapist_id"]
    patient_id = request.form.get("patient_id")
    amount_str = request.form.get("amount", "").replace(",", ".")
    due_date_str = request.form.get("due_date", "")
    description = request.form.get("description", "").strip()

    try:
        amount = float(amount_str)
    except ValueError:
        flash("Valor inválido.", "error")
        return redirect(url_for("finance.index"))

    due_date = None
    if due_date_str:
        try:
            due_date = datetime.strptime(due_date_str, "%Y-%m-%d").date()
        except ValueError:
            pass

    c = Charge(
        patient_id=int(patient_id),
        therapist_id=therapist_id,
        amount=amount,
        due_date=due_date,
        description=description,
    )
    db.session.add(c)
    db.session.commit()
    flash("Cobrança registrada.", "success")
    return redirect(url_for("finance.index"))


@bp.route("/cobranca/<int:charge_id>/pagar", methods=["POST"])
@login_required
def mark_paid(charge_id):
    c = Charge.query.get_or_404(charge_id)
    c.status = "pago"
    c.paid_date = date.today()
    db.session.commit()
    flash("Pagamento registrado!", "success")
    return redirect(request.referrer or url_for("finance.index"))


@bp.route("/cobranca/<int:charge_id>/cancelar", methods=["POST"])
@login_required
def cancel_charge(charge_id):
    c = Charge.query.get_or_404(charge_id)
    c.status = "cancelado"
    db.session.commit()
    return redirect(request.referrer or url_for("finance.index"))
