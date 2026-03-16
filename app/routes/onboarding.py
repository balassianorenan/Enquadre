from flask import Blueprint, render_template, request, session, redirect, url_for, flash
from app.models import Therapist
from app.database import db
from datetime import datetime

bp = Blueprint("onboarding", __name__)

TOTAL_STEPS = 7


@bp.route("/")
def start():
    t = Therapist.query.first()
    if t and t.onboarding_completed:
        session["therapist_id"] = t.id
        return redirect(url_for("main.dashboard"))
    if t:
        session["therapist_id"] = t.id
        return redirect(url_for("onboarding.step", step=t.onboarding_step))
    return render_template("onboarding/start.html")


@bp.route("/novo", methods=["POST"])
def create():
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    email = request.form.get("email", "").strip()
    if not first_name or not email:
        flash("Nome e e-mail são obrigatórios.", "error")
        return redirect(url_for("onboarding.start"))
    therapist = Therapist(first_name=first_name, last_name=last_name, email=email, onboarding_step=2)
    db.session.add(therapist)
    db.session.commit()
    session["therapist_id"] = therapist.id
    return redirect(url_for("onboarding.step", step=2))


@bp.route("/<int:step>", methods=["GET", "POST"])
def step(step):
    therapist_id = session.get("therapist_id")
    if not therapist_id:
        return redirect(url_for("onboarding.start"))
    therapist = Therapist.query.get_or_404(therapist_id)

    if request.method == "POST":
        _save_step(therapist, step, request.form)
        db.session.commit()
        if step >= TOTAL_STEPS:
            therapist.onboarding_completed = True
            db.session.commit()
            return redirect(url_for("main.dashboard"))
        next_step = _next_step(therapist, step)
        therapist.onboarding_step = max(therapist.onboarding_step, next_step)
        db.session.commit()
        return redirect(url_for("onboarding.step", step=next_step))

    return render_template(f"onboarding/step{step}.html", therapist=therapist, total=TOTAL_STEPS)


def _save_step(therapist, step, form):
    if step == 2:
        therapist.bio = form.get("bio", "").strip()
        birth_str = form.get("birth_date", "").strip()
        if birth_str:
            try:
                therapist.birth_date = datetime.strptime(birth_str, "%Y-%m-%d").date()
            except ValueError:
                pass
        therapist.pronoun = form.get("pronoun", "")
        therapist.pronoun_custom = form.get("pronoun_custom", "").strip()
    elif step == 3:
        therapist.graduation = form.get("graduation", "")
        therapist.graduation_custom = form.get("graduation_custom", "").strip()
    elif step == 4:
        therapist.offers_psychotherapy = form.get("offers_psychotherapy") == "sim"
        therapist.clinical_approach = form.get("clinical_approach", "")
        therapist.clinical_approach_custom = form.get("clinical_approach_custom", "").strip()
    elif step == 5:
        therapist.offers_in_person = form.get("offers_in_person") == "sim"
    elif step == 6:
        therapist.office_type = form.get("office_type", "")
    elif step == 7:
        cost_str = form.get("office_monthly_cost", "").replace(",", ".").strip()
        hourly_str = form.get("office_hourly_cost", "").replace(",", ".").strip()
        if cost_str:
            try:
                therapist.office_monthly_cost = float(cost_str)
            except ValueError:
                pass
        if hourly_str:
            try:
                therapist.office_hourly_cost = float(hourly_str)
            except ValueError:
                pass


def _next_step(therapist, current_step):
    if current_step == 4 and not therapist.offers_psychotherapy:
        return 5
    if current_step == 5 and not therapist.offers_in_person:
        therapist.onboarding_completed = True
        return TOTAL_STEPS + 1
    return current_step + 1
