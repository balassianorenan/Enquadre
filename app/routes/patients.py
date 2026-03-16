from flask import Blueprint, render_template, request, session, redirect, url_for, flash, jsonify
from app.models import Patient, Session, Charge, Receipt, Notification, Therapist
from app.database import db
from datetime import datetime, date
from sqlalchemy import func

bp = Blueprint("patients", __name__)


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
    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "ativo")

    query = Patient.query.filter_by(therapist_id=therapist_id)
    if status_filter and status_filter != "todos":
        query = query.filter_by(status=status_filter)
    if q:
        query = query.filter(
            (Patient.first_name.ilike(f"%{q}%")) | (Patient.last_name.ilike(f"%{q}%"))
        )

    patients = query.order_by(Patient.first_name).all()
    return render_template("patients/index.html", patients=patients, q=q, status_filter=status_filter)


@bp.route("/novo", methods=["GET", "POST"])
@login_required
def new():
    therapist_id = session["therapist_id"]
    flow = request.args.get("flow", "novo")  # novo | existente
    step = int(request.args.get("step", 1))

    if request.method == "POST":
        action = request.form.get("action")
        patient_id = request.form.get("patient_id")

        if action == "create":
            patient = Patient(therapist_id=therapist_id)
            patient.first_name = request.form.get("first_name", "").strip()
            patient.is_existing_patient = flow == "existente"
            db.session.add(patient)
            db.session.flush()
            _update_patient(patient, request.form, step=1)
            db.session.commit()
            return redirect(url_for("patients.new_step", patient_id=patient.id, step=2, flow=flow))

        if action == "save_step" and patient_id:
            patient = Patient.query.get_or_404(int(patient_id))
            _update_patient(patient, request.form, step=step)
            db.session.commit()
            next_step = step + 1
            max_steps = 6 if flow == "novo" else 5
            if next_step > max_steps or request.form.get("finish"):
                return redirect(url_for("patients.detail", patient_id=patient.id))
            return redirect(url_for("patients.new_step", patient_id=patient.id, step=next_step, flow=flow))

    therapist = Therapist.query.get(therapist_id)
    return render_template("patients/new.html", step=1, flow=flow, therapist=therapist)


@bp.route("/<int:patient_id>/cadastro/<int:step>", methods=["GET", "POST"])
@login_required
def new_step(patient_id, step):
    patient = Patient.query.get_or_404(patient_id)
    flow = request.args.get("flow", "novo")
    therapist = Therapist.query.get(session["therapist_id"])
    max_steps = 6 if flow == "novo" else 5

    if request.method == "POST":
        _update_patient(patient, request.form, step=step)
        db.session.commit()

        if request.form.get("finish") or step >= max_steps:
            return redirect(url_for("patients.detail", patient_id=patient.id))

        return redirect(url_for("patients.new_step", patient_id=patient.id, step=step + 1, flow=flow))

    return render_template(
        "patients/new.html",
        patient=patient,
        step=step,
        flow=flow,
        therapist=therapist,
        max_steps=max_steps,
    )


@bp.route("/<int:patient_id>")
@login_required
def detail(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    therapist_id = session["therapist_id"]

    past_sessions = (
        Session.query.filter_by(patient_id=patient_id)
        .filter(Session.scheduled_at < datetime.utcnow())
        .order_by(Session.scheduled_at.desc())
        .limit(20)
        .all()
    )
    future_sessions = (
        Session.query.filter_by(patient_id=patient_id, status="agendada")
        .filter(Session.scheduled_at >= datetime.utcnow())
        .order_by(Session.scheduled_at)
        .all()
    )
    charges = Charge.query.filter_by(patient_id=patient_id).order_by(Charge.created_at.desc()).all()
    receipts = Receipt.query.filter_by(patient_id=patient_id).order_by(Receipt.created_at.desc()).all()

    total_sessions = Session.query.filter_by(patient_id=patient_id, status="realizada").count()
    total_absences = Session.query.filter_by(patient_id=patient_id).filter(
        Session.status.in_(["falta_cobrada", "falta_nao_cobrada"])
    ).count()

    return render_template(
        "patients/detail.html",
        patient=patient,
        past_sessions=past_sessions,
        future_sessions=future_sessions,
        charges=charges,
        receipts=receipts,
        total_sessions=total_sessions,
        total_absences=total_absences,
    )


@bp.route("/<int:patient_id>/editar", methods=["GET", "POST"])
@login_required
def edit(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    if request.method == "POST":
        patient.first_name = request.form.get("first_name", patient.first_name).strip()
        patient.last_name = request.form.get("last_name", "").strip() or None
        patient.last_name_unknown = bool(request.form.get("last_name_unknown"))
        patient.profile = request.form.get("profile", patient.profile)
        patient.pronoun = request.form.get("pronoun", patient.pronoun)
        patient.pronoun_custom = request.form.get("pronoun_custom", "").strip()
        patient.modality = request.form.get("modality", patient.modality)
        patient.frequency = request.form.get("frequency", patient.frequency)
        patient.frequency_custom = request.form.get("frequency_custom", "").strip()
        dur = request.form.get("session_duration_minutes", "")
        if dur:
            try:
                patient.session_duration_minutes = int(dur)
            except ValueError:
                pass
        val = request.form.get("session_value", "").replace(",", ".")
        if val:
            try:
                patient.session_value = float(val)
            except ValueError:
                pass
        bd = request.form.get("billing_day", "")
        if bd:
            try:
                patient.billing_day = int(bd)
            except ValueError:
                pass
        patient.status = request.form.get("status", patient.status)
        db.session.commit()
        flash("Dados atualizados.", "success")
        return redirect(url_for("patients.detail", patient_id=patient.id))
    return render_template("patients/edit.html", patient=patient)


@bp.route("/<int:patient_id>/registrar-presenca", methods=["POST"])
@login_required
def register_presence(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    session_id = request.form.get("session_id")
    if session_id:
        s = Session.query.get(int(session_id))
        if s:
            s.status = "realizada"
            db.session.commit()
    return redirect(url_for("patients.detail", patient_id=patient_id))


@bp.route("/<int:patient_id>/registrar-falta", methods=["POST"])
@login_required
def register_absence(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    session_id = request.form.get("session_id")
    charge = request.form.get("charge") == "sim"
    if session_id:
        s = Session.query.get(int(session_id))
        if s:
            s.status = "falta_cobrada" if charge else "falta_nao_cobrada"
            db.session.commit()
            if charge and patient.session_value:
                c = Charge(
                    patient_id=patient_id,
                    therapist_id=session["therapist_id"],
                    amount=patient.session_value,
                    description=f"Falta cobrada — {s.scheduled_at.strftime('%d/%m/%Y')}",
                    due_date=date.today().replace(day=patient.billing_day or date.today().day),
                )
                db.session.add(c)
                db.session.commit()
    return redirect(url_for("patients.detail", patient_id=patient_id))


@bp.route("/<int:patient_id>/nova-sessao", methods=["POST"])
@login_required
def new_session(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    dt_str = request.form.get("scheduled_at", "")
    try:
        scheduled_at = datetime.strptime(dt_str, "%Y-%m-%dT%H:%M")
    except ValueError:
        flash("Data/hora inválida.", "error")
        return redirect(url_for("patients.detail", patient_id=patient_id))

    s = Session(
        patient_id=patient_id,
        therapist_id=session["therapist_id"],
        scheduled_at=scheduled_at,
        duration_minutes=patient.session_duration_minutes or 50,
        modality=patient.modality or "presencial",
        status="agendada",
    )
    db.session.add(s)
    db.session.commit()
    flash("Sessão agendada.", "success")
    return redirect(url_for("patients.detail", patient_id=patient_id))


def _update_patient(patient, form, step):
    if step == 1:
        patient.first_name = form.get("first_name", "").strip()
        patient.last_name_unknown = bool(form.get("last_name_unknown"))
        if not patient.last_name_unknown:
            patient.last_name = form.get("last_name", "").strip() or None
    elif step == 2:
        patient.profile = form.get("profile", "")
        patient.pronoun = form.get("pronoun", "")
        patient.pronoun_custom = form.get("pronoun_custom", "").strip()
    elif step == 3:
        d_str = form.get("first_session_date", "").strip()
        patient.first_session_unknown = bool(form.get("first_session_unknown"))
        if d_str and not patient.first_session_unknown:
            try:
                patient.first_session_date = datetime.strptime(d_str, "%Y-%m-%d").date()
            except ValueError:
                pass
        patient.has_contract = form.get("has_contract") == "sim"
    elif step == 4:
        patient.frequency = form.get("frequency", "")
        patient.frequency_custom = form.get("frequency_custom", "").strip()
        dur = form.get("session_duration_minutes", "")
        if dur:
            try:
                patient.session_duration_minutes = int(dur)
            except ValueError:
                pass
    elif step == 5:
        val = form.get("session_value", "").replace(",", ".")
        if val:
            try:
                patient.session_value = float(val)
            except ValueError:
                pass
        bd = form.get("billing_day", "")
        if bd:
            try:
                patient.billing_day = int(bd)
            except ValueError:
                pass
    elif step == 6:
        patient.modality = form.get("modality", "")
