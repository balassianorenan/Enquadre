# Enquadre — MVP

App para terapeutas autônomos gerenciarem sua clínica sem burocracia.

## Stack

- **Backend:** Flask (Python)
- **Banco:** SQLite + SQLAlchemy
- **Frontend:** Jinja2 + TailwindCSS (CDN) + HTMX
- **PDF/Recibos:** página HTML imprimível (sem dependência externa)

## Instalação

```bash
# 1. Crie e ative um ambiente virtual (recomendado)
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Mac/Linux

# 2. Instale as dependências
pip install Flask Flask-SQLAlchemy python-dotenv

# 3. Popule o banco com dados de exemplo
python seed.py

# 4. Suba o servidor
python run.py
```

Acesse: **http://localhost:5000**

O app faz login automático com a terapeuta de exemplo (Mariana Fonseca).

## Dados de teste

O seed cria:

- **Terapeuta:** Mariana Fonseca — `mariana@enquadre.app`
- **6 pacientes:** Cláudio, Fernanda, Rafael, Beatriz, Lucas, Amanda
- Sessões passadas e futuras para cada paciente ativo
- Cobranças pagas e pendentes
- 2 recibos emitidos
- 3 notificações não lidas (incluindo confirmação de presença interativa)

## Estrutura de pastas

```
enquadre/
├── app/
│   ├── __init__.py          # App factory + context processors
│   ├── database.py          # SQLAlchemy instance
│   ├── models.py            # Modelos: Therapist, Patient, Session, Charge, Receipt, Notification
│   └── routes/
│       ├── main.py          # Dashboard + index
│       ├── onboarding.py    # Cadastro do terapeuta (7 passos)
│       ├── patients.py      # CRUD de pacientes
│       ├── agenda.py        # Agenda semanal/mensal
│       ├── notifications.py # Central de notificações
│       ├── finance.py       # Controle financeiro
│       ├── receipts.py      # Geração de recibos
│       └── stats.py         # Estatísticas
├── app/templates/           # Jinja2 HTML
├── seed.py                  # Dados de exemplo
├── run.py                   # Entrypoint
└── enquadre.db              # SQLite (gerado automaticamente)
```

## Módulos implementados

| Módulo | Status |
|--------|--------|
| Onboarding do terapeuta (7 passos) | ✓ |
| Cadastro de paciente (2 fluxos, 5–6 passos) | ✓ |
| Meus Pacientes (lista + busca + filtro) | ✓ |
| Detalhe do paciente (histórico, cobranças, ações rápidas) | ✓ |
| Agenda semanal e mensal | ✓ |
| Notificações com ações (confirmar presença, registrar falta) | ✓ |
| Controle financeiro (cobranças, pendências por paciente) | ✓ |
| Recibos (geração + impressão/PDF nativo do browser) | ✓ |
| Estatísticas (dashboard com gráficos simples) | ✓ |

## Próximos passos sugeridos

- Autenticação real (Flask-Login)
- Múltiplos terapeutas
- Envio de lembretes por WhatsApp (Twilio/Evolution API)
- APScheduler para notificações automáticas em background
- Export de relatórios em PDF (WeasyPrint)
- App mobile com PWA
