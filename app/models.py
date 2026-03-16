from datetime import datetime
from app.database import db


class Therapist(db.Model):
    __tablename__ = "therapists"

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100))
    email = db.Column(db.String(200), unique=True, nullable=False)
    bio = db.Column(db.Text)
    birth_date = db.Column(db.Date)
    pronoun = db.Column(db.String(20))  # ele, ela, outro, nao_usar
    pronoun_custom = db.Column(db.String(50))
    graduation = db.Column(db.String(50))  # psicologia, medicina, outra
    graduation_custom = db.Column(db.String(100))
    offers_psychotherapy = db.Column(db.Boolean, default=True)
    clinical_approach = db.Column(db.String(50))
    clinical_approach_custom = db.Column(db.String(100))
    offers_in_person = db.Column(db.Boolean, default=True)
    office_type = db.Column(db.String(20))  # proprio, alugado, sublocado
    office_monthly_cost = db.Column(db.Float)
    office_hourly_cost = db.Column(db.Float)
    onboarding_completed = db.Column(db.Boolean, default=False)
    onboarding_step = db.Column(db.Integer, default=1)
    skip_contract_reminder = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    patients = db.relationship("Patient", backref="therapist", lazy=True)
    sessions = db.relationship("Session", backref="therapist", lazy=True)
    notifications = db.relationship("Notification", backref="therapist", lazy=True)


class Patient(db.Model):
    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)
    therapist_id = db.Column(db.Integer, db.ForeignKey("therapists.id"), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100))
    last_name_unknown = db.Column(db.Boolean, default=False)
    profile = db.Column(db.String(20))  # adulto, adolescente, crianca
    pronoun = db.Column(db.String(20))  # ele, ela, outro, nao_usar
    pronoun_custom = db.Column(db.String(50))
    first_session_date = db.Column(db.Date)
    first_session_unknown = db.Column(db.Boolean, default=False)
    is_existing_patient = db.Column(db.Boolean, default=False)  # já atendia antes
    has_contract = db.Column(db.Boolean, default=False)
    frequency = db.Column(db.String(30))  # quinzenal, semanal, 2x_semana, 3x_semana, outro
    frequency_custom = db.Column(db.String(100))
    session_duration_minutes = db.Column(db.Integer)
    session_value = db.Column(db.Float)
    billing_day = db.Column(db.Integer)  # 1-31
    modality = db.Column(db.String(20))  # presencial, online, hibrido
    status = db.Column(db.String(20), default="ativo")  # ativo, pausado, alta, desistencia
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    sessions = db.relationship("Session", backref="patient", lazy=True)
    charges = db.relationship("Charge", backref="patient", lazy=True)
    notifications = db.relationship("Notification", backref="patient", lazy=True)

    @property
    def display_name(self):
        if self.last_name:
            return f"{self.first_name} {self.last_name}"
        return self.first_name

    @property
    def pronoun_label(self):
        mapping = {"ele": "Ele/Dele", "ela": "Ela/Dela", "outro": self.pronoun_custom or "Outro", "nao_usar": "—"}
        return mapping.get(self.pronoun, self.pronoun or "—")

    @property
    def frequency_label(self):
        mapping = {
            "quinzenal": "Quinzenal",
            "semanal": "Semanal",
            "2x_semana": "2x por semana",
            "3x_semana": "3x por semana",
            "outro": self.frequency_custom or "Outro",
        }
        return mapping.get(self.frequency, self.frequency or "—")

    @property
    def modality_label(self):
        mapping = {"presencial": "Presencial", "online": "Online", "hibrido": "Híbrido"}
        return mapping.get(self.modality, self.modality or "—")

    @property
    def status_label(self):
        mapping = {"ativo": "Ativo", "pausado": "Pausado", "alta": "Alta", "desistencia": "Desistência"}
        return mapping.get(self.status, self.status or "—")

    @property
    def pending_balance(self):
        total = sum(
            c.amount for c in self.charges if c.status == "pendente"
        )
        return total

    def next_session(self):
        now = datetime.utcnow()
        return (
            Session.query.filter_by(patient_id=self.id, status="agendada")
            .filter(Session.scheduled_at >= now)
            .order_by(Session.scheduled_at)
            .first()
        )


class Session(db.Model):
    __tablename__ = "sessions"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    therapist_id = db.Column(db.Integer, db.ForeignKey("therapists.id"), nullable=False)
    scheduled_at = db.Column(db.DateTime, nullable=False)
    duration_minutes = db.Column(db.Integer)
    modality = db.Column(db.String(20))
    status = db.Column(db.String(30), default="agendada")
    # agendada, realizada, falta_cobrada, falta_nao_cobrada, cancelada, remarcada
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def status_label(self):
        mapping = {
            "agendada": "Agendada",
            "realizada": "Realizada",
            "falta_cobrada": "Falta cobrada",
            "falta_nao_cobrada": "Falta não cobrada",
            "cancelada": "Cancelada",
            "remarcada": "Remarcada",
        }
        return mapping.get(self.status, self.status)

    @property
    def status_color(self):
        mapping = {
            "agendada": "blue",
            "realizada": "green",
            "falta_cobrada": "red",
            "falta_nao_cobrada": "yellow",
            "cancelada": "gray",
            "remarcada": "purple",
        }
        return mapping.get(self.status, "gray")

    @property
    def modality_label(self):
        mapping = {"presencial": "Presencial", "online": "Online", "hibrido": "Híbrido"}
        return mapping.get(self.modality, self.modality or "—")


class Charge(db.Model):
    __tablename__ = "charges"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    therapist_id = db.Column(db.Integer, db.ForeignKey("therapists.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    due_date = db.Column(db.Date)
    paid_date = db.Column(db.Date)
    status = db.Column(db.String(20), default="pendente")  # pendente, pago, cancelado
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    sessions = db.relationship("Session", secondary="charge_sessions", lazy=True)
    receipts = db.relationship("Receipt", backref="charge", lazy=True)

    @property
    def status_label(self):
        mapping = {"pendente": "Pendente", "pago": "Pago", "cancelado": "Cancelado"}
        return mapping.get(self.status, self.status)


charge_sessions = db.Table(
    "charge_sessions",
    db.Column("charge_id", db.Integer, db.ForeignKey("charges.id"), primary_key=True),
    db.Column("session_id", db.Integer, db.ForeignKey("sessions.id"), primary_key=True),
)


class Receipt(db.Model):
    __tablename__ = "receipts"

    id = db.Column(db.Integer, primary_key=True)
    charge_id = db.Column(db.Integer, db.ForeignKey("charges.id"))
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    therapist_id = db.Column(db.Integer, db.ForeignKey("therapists.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text)
    issued_at = db.Column(db.Date, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    patient = db.relationship("Patient", foreign_keys=[patient_id])
    therapist = db.relationship("Therapist", foreign_keys=[therapist_id])


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    therapist_id = db.Column(db.Integer, db.ForeignKey("therapists.id"), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=True)
    session_id = db.Column(db.Integer, db.ForeignKey("sessions.id"), nullable=True)
    type = db.Column(db.String(30))
    # resumo_dia, lembrete_sessao, confirmacao_sessao, cobranca_dia
    title = db.Column(db.String(200))
    body = db.Column(db.Text)
    action_type = db.Column(db.String(50))  # confirm_presence, reschedule, mark_charged
    action_data = db.Column(db.Text)  # JSON string
    is_read = db.Column(db.Boolean, default=False)
    scheduled_for = db.Column(db.DateTime)
    sent_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    session = db.relationship("Session", foreign_keys=[session_id])
