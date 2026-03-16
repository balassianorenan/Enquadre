from flask import Blueprint, render_template, request, session, redirect, url_for, jsonify
from app.models import Notification, Session as AppSession, Charge, Patient
from app.database import db
from datetime import datetime, date
import json

bp = Blueprint("notifications", __name__)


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
    notifs = (
        Notification.query.filter_by(therapist_id=therapist_id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )
    return render_template("notifications/index.html", notifications=notifs)


@bp.route("/<int:notif_id>/ler", methods=["POST"])
@login_required
def mark_read(notif_id):
    n = Notification.query.get_or_404(notif_id)
    n.is_read = True
    db.session.commit()
    return redirect(request.referrer or url_for("notifications.index"))


@bp.route("/ler-todas", methods=["POST"])
@login_required
def mark_all_read():
    therapist_id = session["therapist_id"]
    Notification.query.filter_by(therapist_id=therapist_id, is_read=False).update({"is_read": True})
    db.session.commit()
    return redirect(url_for("notifications.index"))


@bp.route("/<int:notif_id>/acao", methods=["POST"])
@login_required
def action(notif_id):
    n = Notification.query.get_or_404(notif_id)
    action_type = request.form.get("action_type")
    n.is_read = True

    if n.session_id and action_type == "confirm_presence":
        s = AppSession.query.get(n.session_id)
        if s:
            s.status = "realizada"
            db.session.commit()

    elif n.session_id and action_type == "mark_absence":
        s = AppSession.query.get(n.session_id)
        charge_it = request.form.get("charge") == "sim"
        if s:
            s.status = "falta_cobrada" if charge_it else "falta_nao_cobrada"
            db.session.commit()
            if charge_it and s.patient and s.patient.session_value:
                c = Charge(
                    patient_id=s.patient_id,
                    therapist_id=session["therapist_id"],
                    amount=s.patient.session_value,
                    description=f"Falta cobrada — {s.scheduled_at.strftime('%d/%m/%Y')}",
                    due_date=date.today(),
                )
                db.session.add(c)

    db.session.commit()
    return redirect(url_for("notifications.index"))


def generate_daily_notifications(therapist_id, target_date=None):
    """Generate daily schedule notification for a therapist."""
    from app.models import Therapist
    from sqlalchemy import func
    if target_date is None:
        target_date = date.today()
    therapist = Therapist.query.get(therapist_id)
    if not therapist:
        return

    sessions = (
        AppSession.query.filter_by(therapist_id=therapist_id, status="agendada")
        .filter(func.date(AppSession.scheduled_at) == target_date)
        .order_by(AppSession.scheduled_at)
        .all()
    )

    if not sessions:
        return

    lines = []
    for s in sessions:
        mod = s.modality_label
        lines.append(f"{s.scheduled_at.strftime('%Hh%M')} / {mod} → {s.patient.first_name}")

    body = "\n".join(lines)
    n = Notification(
        therapist_id=therapist_id,
        type="resumo_dia",
        title=f"Seus atendimentos hoje — {target_date.strftime('%d/%m')}",
        body=body,
        scheduled_for=datetime.combine(target_date, datetime.min.time()).replace(hour=7),
        sent_at=datetime.utcnow(),
    )
    db.session.add(n)
    db.session.commit()
