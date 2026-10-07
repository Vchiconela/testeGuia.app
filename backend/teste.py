from flask import Flask
from flask_mail import Mail, Message

app = Flask(__name__)

# Configuração do Gmail
app.config["MAIL_SERVER"] = "smtp.gmail.com"
app.config["MAIL_PORT"] = 587
app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USE_SSL"] = False

# Sua conta Gmail
app.config["MAIL_USERNAME"] = "vchiconela06@gmail.com"
app.config["MAIL_PASSWORD"] = "lagh brnr kkmi ddci"
app.config["MAIL_DEFAULT_SENDER"] = "vchiconela06@gmail.com"

mail = Mail(app)

with app.app_context():
    msg = Message(
        subject="Teste de Email - Agenda.App",
        recipients=["ilanga@infordata.co.mz"],
        body="""Olá ilanga!

Este é um teste de envio de email do Agenda.App.

Se recebeu esta mensagem, o envio pelo Gmail SMTP está funcionando corretamente.

Agenda.App
"""
    )

    try:
        mail.send(msg)
        print("EMAIL ENVIADO COM SUCESSO!")
    except Exception as e:
        print("ERRO AO ENVIAR EMAIL:")
        print(type(e).__name__)
        print(e)