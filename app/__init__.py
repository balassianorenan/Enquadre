import os
from flask import Flask, session, redirect, url_for
from app.database import db


def create_app():
    app = Flask(__name__)

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    # Usa PostgreSQL no Railway (DATABASE_URL), SQLite localmente
    database_url = os.environ.get("DATABASE_URL")
    if database_url and database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url or f"sqlite:///{os.path.join(base_dir, 'enquadre.db')}"
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "enquadre-dev-secret-2024")

    db.init_app(app)

    from app.routes.main import bp as main_bp
    from app.routes.onboarding import bp as onboarding_bp
    from app.routes.patients import bp as patients_bp
    from app.routes.agenda import bp as agenda_bp
    from app.routes.notifications import bp as notifications_bp
    from app.routes.finance import bp as finance_bp
    from app.routes.receipts import bp as receipts_bp
    from app.routes.stats import bp as stats_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(onboarding_bp, url_prefix="/onboarding")
    app.register_blueprint(patients_bp, url_prefix="/pacientes")
    app.register_blueprint(agenda_bp, url_prefix="/agenda")
    app.register_blueprint(notifications_bp, url_prefix="/notificacoes")
    app.register_blueprint(finance_bp, url_prefix="/financeiro")
    app.register_blueprint(receipts_bp, url_prefix="/recibos")
    app.register_blueprint(stats_bp, url_prefix="/estatisticas")

    with app.app_context():
        db.create_all()

    @app.context_processor
    def inject_globals():
        from app.models import Therapist, Notification
        from datetime import datetime
        therapist_id = session.get("therapist_id")
        therapist = None
        unread_count = 0
        if therapist_id:
            therapist = Therapist.query.get(therapist_id)
            unread_count = Notification.query.filter_by(
                therapist_id=therapist_id, is_read=False
            ).count()
        return dict(
            current_therapist=therapist,
            unread_notifications=unread_count,
            now=datetime.utcnow,
            enumerate=enumerate,
        )

    @app.route("/login-dev")
    def dev_login():
        from app.models import Therapist
        t = Therapist.query.first()
        if t:
            session["therapist_id"] = t.id
        return redirect(url_for("main.dashboard"))

    @app.route("/logout")
    def logout():
        session.clear()
        return redirect(url_for("main.index"))

    return app
