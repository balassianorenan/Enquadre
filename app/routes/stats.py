from flask import Blueprint, render_template, session, redirect, url_for
from app.models import Patient, Session as AppSession, Charge
from app.database import db
from datetime import datetime, date, timedelta
from sqlalchemy import func

bp = Blueprint("stats", __name__)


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
    month_start = today.replace(day=1)

    total_patients = Patient.query.filter_by(therapist_id=therapist_id).count()
    active_patients = Patient.query.filter_by(therapist_id=therapist_id, status="ativo").count()

    total_sessions = AppSession.query.filter_by(therapist_id=therapist_id, status="realizada").count()
    total_absences = AppSession.query.filter_by(therapist_id=therapist_id).filter(
        AppSession.status.in_(["falta_cobrada", "falta_nao_cobrada"])
    ).count()
    total_absences_charged = AppSession.query.filter_by(therapist_id=therapist_id, status="falta_cobrada").count()

    # This month
    month_sessions = (
        AppSession.query.filter_by(therapist_id=therapist_id, status="realizada")
        .filter(func.date(AppSession.scheduled_at) >= month_start)
        .count()
    )

    # Revenue
    charges_paid = Charge.query.filter_by(therapist_id=therapist_id, status="pago").all()
    total_received = sum(c.amount for c in charges_paid)

    charges_pending = Charge.query.filter_by(therapist_id=therapist_id, status="pendente").all()
    total_pending = sum(c.amount for c in charges_pending)

    # This month's realized (by sessions done)
    month_active_sessions = (
        AppSession.query.filter_by(therapist_id=therapist_id, status="realizada")
        .filter(func.date(AppSession.scheduled_at) >= month_start)
        .all()
    )
    month_income = sum((s.patient.session_value or 0) for s in month_active_sessions if s.patient)

    # Modality breakdown
    modalities = db.session.query(
        AppSession.modality, func.count(AppSession.id)
    ).filter_by(therapist_id=therapist_id, status="realizada").group_by(AppSession.modality).all()

    modality_data = {m: c for m, c in modalities}

    # Monthly sessions (last 6 months)
    monthly_data = []
    for i in range(5, -1, -1):
        if today.month - i <= 0:
            m = today.month - i + 12
            y = today.year - 1
        else:
            m = today.month - i
            y = today.year
        start = date(y, m, 1)
        if m == 12:
            end = date(y + 1, 1, 1)
        else:
            end = date(y, m + 1, 1)
        count = (
            AppSession.query.filter_by(therapist_id=therapist_id, status="realizada")
            .filter(func.date(AppSession.scheduled_at) >= start)
            .filter(func.date(AppSession.scheduled_at) < end)
            .count()
        )
        monthly_data.append({"month": start.strftime("%b/%y"), "count": count})

    return render_template(
        "stats/index.html",
        total_patients=total_patients,
        active_patients=active_patients,
        total_sessions=total_sessions,
        total_absences=total_absences,
        total_absences_charged=total_absences_charged,
        month_sessions=month_sessions,
        total_received=total_received,
        total_pending=total_pending,
        month_income=month_income,
        modality_data=modality_data,
        monthly_data=monthly_data,
        today=today,
    )
