import os
from flask import Blueprint, render_template, session, redirect, url_for, jsonify
from app.models import Therapist, Patient, Session, Notification, Charge
from app.database import db
from datetime import datetime, date, timedelta
from sqlalchemy import func

bp = Blueprint("main", __name__)

SEED_KEY = os.environ.get("SEED_KEY", "")


@bp.route("/seed-demo")
def seed_demo():
    """Popula o banco com dados de exemplo. Protegido por SEED_KEY."""
    key = __import__("flask").request.args.get("key", "")
    if not SEED_KEY or key != SEED_KEY:
        return jsonify({"error": "Unauthorized"}), 401

    if Therapist.query.first():
        return jsonify({"status": "already seeded"}), 200

    from app.seed_data import run_seed
    run_seed()
    return jsonify({"status": "ok", "message": "Seed concluído!"}), 200


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("therapist_id"):
            return redirect(url_for("main.index"))
        return f(*args, **kwargs)
    return decorated


@bp.route("/")
def index():
    therapist_id = session.get("therapist_id")
    if therapist_id:
        therapist = Therapist.query.get(therapist_id)
        if therapist and not therapist.onboarding_completed:
            return redirect(url_for("onboarding.step", step=therapist.onboarding_step))
        return redirect(url_for("main.dashboard"))
    therapist = Therapist.query.first()
    if therapist:
        session["therapist_id"] = therapist.id
        if not therapist.onboarding_completed:
            return redirect(url_for("onboarding.step", step=therapist.onboarding_step))
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("onboarding.start"))


@bp.route("/dashboard")
@login_required
def dashboard():
    therapist_id = session["therapist_id"]
    today = date.today()
    now = datetime.utcnow()

    today_sessions = (
        Session.query.filter_by(therapist_id=therapist_id)
        .filter(func.date(Session.scheduled_at) == today)
        .filter(Session.status.in_(["agendada", "realizada"]))
        .order_by(Session.scheduled_at)
        .all()
    )

    notifications = (
        Notification.query.filter_by(therapist_id=therapist_id, is_read=False)
        .order_by(Notification.created_at.desc())
        .limit(5)
        .all()
    )

    active_patients = Patient.query.filter_by(therapist_id=therapist_id, status="ativo").count()

    month_start = today.replace(day=1)
    sessions_this_month = (
        Session.query.filter_by(therapist_id=therapist_id, status="realizada")
        .filter(func.date(Session.scheduled_at) >= month_start)
        .count()
    )

    pending_total = (
        db.session.query(func.sum(Charge.amount))
        .filter_by(therapist_id=therapist_id, status="pendente")
        .scalar() or 0
    )

    # upcoming sessions next 7 days
    week_ahead = today + timedelta(days=7)
    upcoming = (
        Session.query.filter_by(therapist_id=therapist_id, status="agendada")
        .filter(Session.scheduled_at >= now)
        .filter(func.date(Session.scheduled_at) <= week_ahead)
        .order_by(Session.scheduled_at)
        .limit(8)
        .all()
    )

    return render_template(
        "dashboard.html",
        today=today,
        today_sessions=today_sessions,
        notifications=notifications,
        active_patients=active_patients,
        sessions_this_month=sessions_this_month,
        pending_total=pending_total,
        upcoming=upcoming,
    )
