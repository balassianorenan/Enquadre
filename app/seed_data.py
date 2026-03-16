"""Lógica de seed reutilizável (usada por seed.py e pela rota /seed-demo)."""
from app.database import db
from app.models import Therapist, Patient, Session, Charge, Receipt, Notification
from datetime import datetime, date, timedelta
import random


def run_seed():
    today = date.today()
    now = datetime.utcnow()

    t = Therapist(
        first_name="Mariana",
        last_name="Fonseca",
        email="mariana@enquadre.app",
        bio="Atendo adultos e adolescentes, com foco em ansiedade, depressão e questões relacionais.",
        birth_date=date(1988, 7, 22),
        pronoun="ela",
        graduation="psicologia",
        offers_psychotherapy=True,
        clinical_approach="cognitivo_comportamental",
        offers_in_person=True,
        office_type="sublocado",
        office_hourly_cost=40.0,
        onboarding_completed=True,
        onboarding_step=7,
    )
    db.session.add(t)
    db.session.flush()

    patients_data = [
        dict(first_name="Cláudio", last_name="Mendes", profile="adulto", pronoun="ele",
             first_session_date=date(2023, 3, 10), has_contract=True, frequency="semanal",
             session_duration_minutes=50, session_value=180.0, billing_day=10,
             modality="presencial", status="ativo", is_existing_patient=True),
        dict(first_name="Fernanda", last_name="Carvalho", profile="adulto", pronoun="ela",
             first_session_date=date(2023, 9, 5), has_contract=True, frequency="semanal",
             session_duration_minutes=50, session_value=200.0, billing_day=5,
             modality="online", status="ativo", is_existing_patient=True),
        dict(first_name="Rafael", last_name="Souza", profile="adulto", pronoun="ele",
             first_session_date=date(2024, 1, 15), has_contract=True, frequency="quinzenal",
             session_duration_minutes=50, session_value=150.0, billing_day=15,
             modality="presencial", status="ativo", is_existing_patient=False),
        dict(first_name="Beatriz", last_name="Lima", profile="adolescente", pronoun="ela",
             first_session_date=date(2024, 2, 8), has_contract=True, frequency="semanal",
             session_duration_minutes=50, session_value=160.0, billing_day=8,
             modality="presencial", status="ativo", is_existing_patient=False),
        dict(first_name="Lucas", last_name=None, last_name_unknown=True, profile="adulto", pronoun="ele",
             first_session_date=date(2024, 3, 1), has_contract=False, frequency="semanal",
             session_duration_minutes=50, session_value=180.0, billing_day=1,
             modality="hibrido", status="ativo", is_existing_patient=False),
        dict(first_name="Amanda", last_name="Rodrigues", profile="adulto", pronoun="ela",
             first_session_date=date(2023, 6, 12), has_contract=True, frequency="2x_semana",
             session_duration_minutes=50, session_value=190.0, billing_day=12,
             modality="online", status="pausado", is_existing_patient=True),
    ]

    patients = []
    for pd in patients_data:
        p = Patient(therapist_id=t.id, **pd)
        db.session.add(p)
        patients.append(p)
    db.session.flush()

    def make_sessions(patient, hour, count_past=8, count_future=4):
        freq = patient.frequency or "semanal"
        interval = {"semanal": 7, "quinzenal": 14, "2x_semana": 3, "3x_semana": 2}.get(freq, 7)
        for i in range(count_past, 0, -1):
            d = today - timedelta(days=i * interval + random.randint(-1, 1))
            dt = datetime.combine(d, datetime.min.time()).replace(hour=hour, minute=0)
            status = random.choice(["realizada"] * 7 + ["falta_cobrada", "falta_nao_cobrada"])
            db.session.add(Session(patient_id=patient.id, therapist_id=t.id, scheduled_at=dt,
                                   duration_minutes=patient.session_duration_minutes or 50,
                                   modality=patient.modality or "presencial", status=status))
        for i in range(1, count_future + 1):
            d = today + timedelta(days=i * interval)
            dt = datetime.combine(d, datetime.min.time()).replace(hour=hour, minute=0)
            db.session.add(Session(patient_id=patient.id, therapist_id=t.id, scheduled_at=dt,
                                   duration_minutes=patient.session_duration_minutes or 50,
                                   modality=patient.modality or "presencial", status="agendada"))

    hours = [9, 10, 11, 14, 15, 16]
    for i, p in enumerate(patients):
        if p.status != "pausado":
            make_sessions(p, hour=hours[i % len(hours)])

    # Sessões de hoje para o demo
    for i, p in enumerate(patients[:3]):
        dt = datetime.combine(today, datetime.min.time()).replace(hour=9 + i, minute=0)
        db.session.add(Session(patient_id=p.id, therapist_id=t.id, scheduled_at=dt,
                               duration_minutes=50, modality=p.modality or "presencial", status="agendada"))
    db.session.flush()

    for p in patients[:4]:
        db.session.add(Charge(patient_id=p.id, therapist_id=t.id,
                              amount=(p.session_value or 150) * 4,
                              due_date=today.replace(day=p.billing_day or 10) - timedelta(days=30),
                              paid_date=today - timedelta(days=25), status="pago",
                              description=f"Sessões de {(today - timedelta(days=30)).strftime('%B/%Y')}"))
    for p in patients[:3]:
        db.session.add(Charge(patient_id=p.id, therapist_id=t.id,
                              amount=(p.session_value or 150) * 4,
                              due_date=today.replace(day=p.billing_day or 10),
                              status="pendente",
                              description=f"Sessões de {today.strftime('%B/%Y')}"))
    db.session.flush()

    for p in patients[:2]:
        paid = [c for c in p.charges if c.status == "pago"]
        if paid:
            db.session.add(Receipt(patient_id=p.id, therapist_id=t.id, charge_id=paid[0].id,
                                   amount=paid[0].amount,
                                   description=f"Sessões de psicoterapia — {(today - timedelta(days=30)).strftime('%B/%Y').capitalize()}",
                                   issued_at=today - timedelta(days=20)))

    notifs = [
        Notification(therapist_id=t.id, patient_id=patients[0].id, type="resumo_dia",
                     title=f"Seus atendimentos hoje — {today.strftime('%d/%m')}",
                     body=f"9h / Presencial → {patients[0].first_name}\n10h / Online → {patients[1].first_name}\n11h / Presencial → {patients[2].first_name}",
                     scheduled_for=datetime.combine(today, datetime.min.time()).replace(hour=7),
                     sent_at=now, is_read=False),
        Notification(therapist_id=t.id, patient_id=patients[0].id, type="confirmacao_sessao",
                     title=f"Mariana, o {patients[0].first_name} compareceu à sessão?",
                     body=f"Sessão de hoje às 9h — {patients[0].modality_label}",
                     action_type="confirm_presence",
                     scheduled_for=now - timedelta(hours=1), sent_at=now - timedelta(hours=1), is_read=False),
        Notification(therapist_id=t.id, patient_id=patients[2].id, type="cobranca_dia",
                     title=f"Hoje é dia do {patients[2].first_name} te pagar!",
                     body=f"{patients[2].first_name} te deve R$ {(patients[2].session_value or 150) * 4:.0f} por 4 sessões cobradas.",
                     scheduled_for=datetime.combine(today, datetime.min.time()).replace(hour=8),
                     sent_at=now, is_read=False),
    ]
    for n in notifs:
        db.session.add(n)

    db.session.commit()
