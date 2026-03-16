from app import create_app
from app.database import db
from app.models import Therapist, Patient, Session, Charge, Receipt, Notification

app = create_app()


def clear_db():
    with app.app_context():
        Notification.query.delete()
        Receipt.query.delete()
        Charge.query.delete()
        Session.query.delete()
        Patient.query.delete()
        Therapist.query.delete()
        db.session.commit()
        print("Banco limpo.")


def seed():
    with app.app_context():
        from app.seed_data import run_seed
        run_seed()
        t = Therapist.query.first()
        p_count = Patient.query.count()
        print(f"\nSeed concluido!")
        print(f"  Terapeuta: {t.first_name} {t.last_name} ({t.email})")
        print(f"  Pacientes: {p_count}")
        print(f"  Acesse: http://localhost:5000\n")


if __name__ == "__main__":
    clear_db()
    seed()
