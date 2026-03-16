from flask import Blueprint, render_template, request, session, redirect, url_for, flash, jsonify
from app.models import Session as AppSession, Patient, Therapist
from app.database import db
from datetime import datetime, date, timedelta
from sqlalchemy import func

bp = Blueprint("agenda", __name__)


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
    view = request.args.get("view", "semana")
    today = date.today()

    ref_str = request.args.get("ref")
    if ref_str:
        try:
            ref_date = datetime.strptime(ref_str, "%Y-%m-%d").date()
        except ValueError:
            ref_date = today
    else:
        ref_date = today

    if view == "semana":
        # week containing ref_date (Monday-Sunday)
        week_start = ref_date - timedelta(days=ref_date.weekday())
        week_end = week_start + timedelta(days=6)
        sessions = (
            AppSession.query.filter_by(therapist_id=therapist_id)
            .filter(func.date(AppSession.scheduled_at) >= week_start)
            .filter(func.date(AppSession.scheduled_at) <= week_end)
            .order_by(AppSession.scheduled_at)
            .all()
        )
        # Build a dict: {weekday_index: [sessions]}
        days = []
        for i in range(7):
            d = week_start + timedelta(days=i)
            day_sessions = [s for s in sessions if s.scheduled_at.date() == d]
            days.append({"date": d, "sessions": day_sessions})

        prev_ref = (week_start - timedelta(days=7)).strftime("%Y-%m-%d")
        next_ref = (week_start + timedelta(days=7)).strftime("%Y-%m-%d")

        return render_template(
            "agenda/week.html",
            view=view,
            days=days,
            week_start=week_start,
            week_end=week_end,
            today=today,
            ref_date=ref_date,
            prev_ref=prev_ref,
            next_ref=next_ref,
        )
    else:
        # month view
        month_start = ref_date.replace(day=1)
        if month_start.month == 12:
            month_end = month_start.replace(year=month_start.year + 1, month=1, day=1) - timedelta(days=1)
        else:
            month_end = month_start.replace(month=month_start.month + 1, day=1) - timedelta(days=1)

        sessions = (
            AppSession.query.filter_by(therapist_id=therapist_id)
            .filter(func.date(AppSession.scheduled_at) >= month_start)
            .filter(func.date(AppSession.scheduled_at) <= month_end)
            .order_by(AppSession.scheduled_at)
            .all()
        )

        # Build session map by date
        session_map = {}
        for s in sessions:
            d = s.scheduled_at.date()
            session_map.setdefault(d, []).append(s)

        # Build calendar grid (weeks)
        weeks = []
        # Start from Monday of the week containing month_start
        grid_start = month_start - timedelta(days=month_start.weekday())
        current = grid_start
        while current <= month_end or current.weekday() != 0:
            week = []
            for _ in range(7):
                week.append({
                    "date": current,
                    "in_month": current.month == month_start.month,
                    "sessions": session_map.get(current, []),
                })
                current += timedelta(days=1)
                if current > month_end + timedelta(days=6):
                    break
            weeks.append(week)
            if current > month_end + timedelta(days=6):
                break

        if month_start.month == 1:
            prev_ref = month_start.replace(year=month_start.year - 1, month=12).strftime("%Y-%m-%d")
        else:
            prev_ref = month_start.replace(month=month_start.month - 1).strftime("%Y-%m-%d")
        if month_start.month == 12:
            next_ref = month_start.replace(year=month_start.year + 1, month=1).strftime("%Y-%m-%d")
        else:
            next_ref = month_start.replace(month=month_start.month + 1).strftime("%Y-%m-%d")

        return render_template(
            "agenda/month.html",
            view=view,
            weeks=weeks,
            month_start=month_start,
            today=today,
            prev_ref=prev_ref,
            next_ref=next_ref,
        )


@bp.route("/nova-sessao", methods=["GET", "POST"])
@login_required
def new_session():
    therapist_id = session["therapist_id"]
    patients = Patient.query.filter_by(therapist_id=therapist_id, status="ativo").order_by(Patient.first_name).all()

    if request.method == "POST":
        patient_id = request.form.get("patient_id")
        dt_str = request.form.get("scheduled_at", "")
        modality = request.form.get("modality", "presencial")
        notes = request.form.get("notes", "").strip()

        try:
            scheduled_at = datetime.strptime(dt_str, "%Y-%m-%dT%H:%M")
        except ValueError:
            flash("Data/hora inválida.", "error")
            return render_template("agenda/new_session.html", patients=patients)

        patient = Patient.query.get(int(patient_id)) if patient_id else None
        s = AppSession(
            patient_id=int(patient_id),
            therapist_id=therapist_id,
            scheduled_at=scheduled_at,
            duration_minutes=patient.session_duration_minutes if patient else 50,
            modality=modality,
            notes=notes,
            status="agendada",
        )
        db.session.add(s)
        db.session.commit()
        flash("Sessão agendada com sucesso!", "success")
        return redirect(url_for("agenda.index"))

    default_dt = request.args.get("dt", "")
    return render_template("agenda/new_session.html", patients=patients, default_dt=default_dt)


@bp.route("/sessao/<int:session_id>/status", methods=["POST"])
@login_required
def update_status(session_id):
    s = AppSession.query.get_or_404(session_id)
    new_status = request.form.get("status")
    if new_status in ["agendada", "realizada", "falta_cobrada", "falta_nao_cobrada", "cancelada", "remarcada"]:
        s.status = new_status
        db.session.commit()
    return redirect(request.referrer or url_for("agenda.index"))


@bp.route("/sessao/<int:session_id>/remarcar", methods=["POST"])
@login_required
def reschedule(session_id):
    s = AppSession.query.get_or_404(session_id)
    dt_str = request.form.get("new_datetime", "")
    try:
        s.scheduled_at = datetime.strptime(dt_str, "%Y-%m-%dT%H:%M")
        s.status = "agendada"
        db.session.commit()
        flash("Sessão remarcada.", "success")
    except ValueError:
        flash("Data/hora inválida.", "error")
    return redirect(request.referrer or url_for("agenda.index"))
