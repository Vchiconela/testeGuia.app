from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_mail import Mail, Message
import pyodbc
import os
import smtplib
import ssl
import threading
import json
from datetime import date, timedelta, datetime
from email.message import EmailMessage
from html import escape as html_escape
from dotenv import load_dotenv
import requests


# ============================================================
# CARREGAR CONFIGURAÇÕES
# ============================================================

load_dotenv()

APP_URL = os.getenv(
    "APP_URL",
    "https://tarefas.infordata.co.mz"
).strip().rstrip("/")

app = Flask(__name__)

CORS(
    app,
    resources={r"/api/*": {"origins": "*"}},
    supports_credentials=True
)
def saudacao_servidor():
    """Identifica a hora atual para retornar Bom dia, Boa tarde ou Boa noite."""
    hora = datetime.now().hour
    if 5 <= hora < 12:
        return "Bom dia"
    elif 12 <= hora < 19:
        return "Boa tarde"
    else:
        return "Boa noite"

# ============================================================
# EMAIL - GMAIL
# ============================================================

app.config["MAIL_SERVER"] = os.getenv(
    "MAIL_SERVER",
    "smtp.gmail.com"
).strip()

app.config["MAIL_PORT"] = int(
    os.getenv("MAIL_PORT", "587")
)

app.config["MAIL_USE_TLS"] = True
app.config["MAIL_USE_SSL"] = False

app.config["MAIL_USERNAME"] = os.getenv(
    "MAIL_USERNAME",
    "vchiconela06@gmail.com"
).strip()

app.config["MAIL_PASSWORD"] = os.getenv(
    "MAIL_PASSWORD",
    ""
).replace(" ", "").strip()

app.config["MAIL_DEFAULT_SENDER"] = os.getenv(
    "MAIL_DEFAULT_SENDER",
    "vchiconela06@gmail.com"
).strip()

mail = Mail(app)


# ============================================================
# WHATSAPP
# ============================================================

WHATSAPP_TOKEN = os.getenv(
    "WHATSAPP_TOKEN",
    ""
).strip()

WHATSAPP_PHONE_NUMBER_ID = os.getenv(
    "WHATSAPP_PHONE_NUMBER_ID",
    ""
).strip()


# ============================================================
# BASE DE DADOS
# ============================================================

conn_str = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=45.13.59.165\\SERVER2019C;"
    "DATABASE=Infordata_agenda;"
    "UID=idataweb;"
    "PWD=123;"
    "Encrypt=no;"
)


def get_connection():
    return pyodbc.connect(conn_str)


# A base local Infordata e a origem dos clientes (tabela cl); a AgendaApp guarda a copia remota.
conn_str_local = os.getenv(
    "LOCAL_SQL_CONNECTION_STRING",
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=VANILSON\\SQLEXPRESS;"
    "DATABASE=infordata;"
    "Trusted_Connection=yes;"
    "Encrypt=no;"
)


def get_connection_local():
    return pyodbc.connect(conn_str_local)


def ensure_clients_schema(cursor):
    cursor.execute("""
        IF OBJECT_ID(N'dbo.Clientes', N'U') IS NULL
        BEGIN
            CREATE TABLE dbo.Clientes (
                Id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
                Nome NVARCHAR(255) NOT NULL,
                Clistamp NVARCHAR(100) NULL,
                Morada NVARCHAR(255) NULL,
                Telefone NVARCHAR(100) NULL
            );
        END
        IF COL_LENGTH(N'dbo.Clientes', N'Clistamp') IS NULL
            ALTER TABLE dbo.Clientes ADD Clistamp NVARCHAR(100) NULL;
        IF COL_LENGTH(N'dbo.Clientes', N'Morada') IS NULL
            ALTER TABLE dbo.Clientes ADD Morada NVARCHAR(255) NULL;
        IF COL_LENGTH(N'dbo.Clientes', N'Telefone') IS NULL
            ALTER TABLE dbo.Clientes ADD Telefone NVARCHAR(100) NULL;
        IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'dbo.Clientes') AND name = N'UX_Clientes_Clistamp')
            CREATE UNIQUE INDEX UX_Clientes_Clistamp ON dbo.Clientes(Clistamp) WHERE Clistamp IS NOT NULL;
    """)


# ============================================================
# ERROS
# ============================================================

@app.errorhandler(404)
def route_not_found(_error):
    return jsonify({
        "success": False,
        "erro": "Rota da API nao encontrada"
    }), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    return jsonify({
        "success": False,
        "erro": "Metodo nao permitido nesta rota da API"
    }), 405


# ============================================================
# WHATSAPP
# ============================================================

def enviar_whatsapp(numero, mensagem):

    if not WHATSAPP_TOKEN or not WHATSAPP_PHONE_NUMBER_ID:
        app.logger.error(
            "WhatsApp nao configurado."
        )
        return False, "Configuracao do WhatsApp ausente."

    if not numero:
        return False, "Numero de WhatsApp nao informado."

    numero = str(numero).strip()

    numero = (
        numero
        .replace(" ", "")
        .replace("+", "")
        .replace("-", "")
        .replace("(", "")
        .replace(")", "")
    )

    url = (
        f"https://graph.facebook.com/v25.0/"
        f"{WHATSAPP_PHONE_NUMBER_ID}/messages"
    )

    headers = {
        "Authorization": f"Bearer {WHATSAPP_TOKEN}",
        "Content-Type": "application/json"
    }

    dados = {
        "messaging_product": "whatsapp",
        "to": numero,
        "type": "text",
        "text": {
            "body": mensagem
        }
    }

    try:

        resposta = requests.post(
            url,
            headers=headers,
            json=dados,
            timeout=30
        )

        if resposta.ok:

            app.logger.info(
                "WhatsApp enviado para %s",
                numero
            )

            return True, resposta.json()

        app.logger.error(
            "Erro WhatsApp %s: %s",
            resposta.status_code,
            resposta.text
        )

        return False, resposta.text

    except Exception as e:

        app.logger.exception(
            "Erro ao enviar WhatsApp."
        )

        return False, str(e)


# ============================================================
# ENVIO DE EMAIL
# ============================================================
def criar_corpo_html_email(assunto, corpo_texto):
    texto = (corpo_texto or "Mensagem automatica do Agenda.App.").strip()
    if APP_URL:
        texto = texto.replace(APP_URL, "").strip()

    texto_html = html_escape(texto).replace("\n", "<br>\n")
    assunto_html = html_escape(assunto or "Notificacao da Agenda")
    link_html = html_escape(APP_URL, quote=True)

    return f"""<!doctype html>
<html lang="pt">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{assunto_html}</title>
  </head>
  <body style="margin:0;padding:18px 10px;background-color:#ffffff;font-family:Arial,Helvetica,sans-serif;color:#1e293b;">
    <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="max-width:560px;margin:0 auto;background-color:#ffffff;border:1px solid #e2e8f0;border-radius:12px;overflow:hidden;">
      <tr><td style="height:6px;background-color:#2459a5;font-size:0;line-height:0;">&nbsp;</td></tr>
      <tr><td style="height:3px;background-color:#d91f2b;font-size:0;line-height:0;">&nbsp;</td></tr>
      <tr><td style="padding:22px 24px 6px;">
        <div style="font-size:12px;font-weight:bold;letter-spacing:2px;text-transform:uppercase;color:#72a7d6;">Infordata</div>
        <h1 style="margin:7px 0 0;font-size:20px;line-height:1.35;color:#0f172a;">Agenda Semanal</h1>
      </td></tr>
      <tr><td style="padding:14px 24px 8px;font-size:14px;line-height:1.65;color:#334155;">{texto_html}</td></tr>
      <tr><td align="left" style="padding:18px 24px 22px;">
        <a href="{link_html}" style="display:inline-block;padding:13px 22px;border-radius:8px;background-color:#72a7d6;color:#09090e;text-decoration:none;font-size:14px;font-weight:bold;">Abrir a Agenda</a>
      </td></tr>
      <tr><td style="padding:13px 24px;border-top:1px solid #e2e8f0;color:#64748b;font-size:11px;line-height:1.5;">Mensagem automática da Agenda Semanal · Infordata</td></tr>
    </table>
  </body>
</html>"""


def enviar_email(destinatario, assunto, corpo_texto):
    if not destinatario:
        app.logger.warning(
            "Email nao enviado: destinatario vazio."
        )
        return False

    usuario = app.config["MAIL_USERNAME"]
    senha = app.config["MAIL_PASSWORD"]

    if not usuario or not senha:
        app.logger.error(
            "MAIL_USERNAME ou MAIL_PASSWORD nao configurado."
        )
        return False

    # Evitar espaços ou problemas no destinatário
    destinatario = str(destinatario).strip()

    # Garantir que o corpo não fique vazio
    if not corpo_texto:
        corpo_texto = "Mensagem automática do Agenda.App."

    try:
        msg = Message(
            subject=assunto,
            recipients=[destinatario],
            sender=app.config["MAIL_DEFAULT_SENDER"]
        )

        msg.body = corpo_texto
        msg.html = criar_corpo_html_email(assunto, corpo_texto)

        mail.send(msg)

        app.logger.info(
            "Email enviado para %s",
            destinatario
        )

        return True

    except Exception:
        app.logger.exception(
            "Erro ao enviar email para %s.",
            destinatario
        )

        return False
    


# ============================================================
# EMAIL ADMINISTRATIVO
# ============================================================

def obter_emails_admin(cursor):

    cursor.execute("""
        SELECT Email
        FROM Utilizadores
        WHERE Email IS NOT NULL
          AND LTRIM(RTRIM(Email)) <> ''
          AND LOWER(
              LTRIM(RTRIM(Perfil))
          ) IN (
              'admin',
              'administrador',
              'administrator'
          )
    """)

    emails = {
        str(row[0]).strip().lower()
        for row in cursor.fetchall()
        if row[0]
    }

    email_configurado = os.getenv(
        "ADMIN_EMAIL",
        "vchiconela06@gmail.com"
    ).strip().lower()

    if email_configurado:
        emails.add(email_configurado)

    return sorted(emails)


def enviar_email_admin(
    destinatarios,
    assunto,
    corpo
):

    host = os.getenv(
        "MAIL_SERVER",
        "smtp.gmail.com"
    ).strip()

    usuario = os.getenv(
        "MAIL_USERNAME",
        "vchiconela06@gmail.com"
    ).strip()

    senha = os.getenv(
        "MAIL_PASSWORD",
        "lagh brnr kkmi ddci"
    ).replace(" ", "").strip()

    remetente = os.getenv(
        "MAIL_DEFAULT_SENDER",
        "vchiconela06@gmail.com"
    ).strip()

    if not destinatarios:

        app.logger.warning(
            "Email administrativo nao enviado: "
            "nenhum destinatario."
        )

        return False

    if not usuario or not senha:

        app.logger.error(
            "Email administrativo nao enviado: "
            "MAIL_USERNAME ou MAIL_PASSWORD ausente."
        )

        return False

    porta = int(
        os.getenv(
            "MAIL_PORT",
            "587"
        )
    )

    mensagem = EmailMessage()

    mensagem["Subject"] = assunto
    mensagem["From"] = remetente
    mensagem["To"] = ", ".join(destinatarios)

    mensagem.set_content(corpo)
    mensagem.add_alternative(
        criar_corpo_html_email(assunto, corpo),
        subtype="html"
    )

    contexto = ssl.create_default_context()

    try:

        if porta == 465:

            with smtplib.SMTP_SSL(
                host,
                porta,
                context=contexto,
                timeout=20
            ) as smtp:

                smtp.login(
                    usuario,
                    senha
                )

                smtp.send_message(
                    mensagem
                )

        else:

            with smtplib.SMTP(
                host,
                porta,
                timeout=20
            ) as smtp:

                smtp.ehlo()

                smtp.starttls(
                    context=contexto
                )

                smtp.ehlo()

                smtp.login(
                    usuario,
                    senha
                )

                smtp.send_message(
                    mensagem
                )

        app.logger.info(
            "Email administrativo enviado para: %s",
            ", ".join(destinatarios)
        )

        return True

    except smtplib.SMTPAuthenticationError:

        app.logger.error(
            "Gmail recusou a autenticacao SMTP. "
            "Verifique MAIL_USERNAME e principalmente "
            "MAIL_PASSWORD. Use uma Google App Password."
        )

        return False

    except Exception:

        app.logger.exception(
            "Falha ao enviar email administrativo."
        )

        return False


# ============================================================
# ESTADOS
# ============================================================

ESTADOS_ATIVIDADE = {
    "pendente": "Pendente",
    "em andamento": "Em andamento",
    "resolvida": "Resolvida"
}


def serializar_subtarefas(valor):
    """Normaliza subtarefas para uma lista JSON segura no banco de dados."""
    if isinstance(valor, str):
        try:
            valor = json.loads(valor)
        except (TypeError, json.JSONDecodeError):
            valor = []

    if not isinstance(valor, list):
        valor = []

    return json.dumps(valor, ensure_ascii=False)


_activity_schema_ready = False
_activity_schema_lock = threading.Lock()


def ensure_activity_status_schema():

    global _activity_schema_ready

    if _activity_schema_ready:
        return

    with _activity_schema_lock:

        if _activity_schema_ready:
            return

        with get_connection() as conn:

            cursor = conn.cursor()

            cursor.execute("""
                IF COL_LENGTH(
                    'Actividades',
                    'Estado'
                ) IS NULL

                    ALTER TABLE Actividades
                    ADD Estado NVARCHAR(20)
                    NOT NULL
                    CONSTRAINT DF_Actividades_Estado
                    DEFAULT 'Pendente';
            """)

            cursor.execute("""
                IF COL_LENGTH(
                    'Actividades',
                    'OrigemId'
                ) IS NULL

                    ALTER TABLE Actividades
                    ADD OrigemId INT NULL;
            """)

            cursor.execute("""
                IF COL_LENGTH(
                    'Actividades',
                    'Subtarefas'
                ) IS NULL

                    ALTER TABLE Actividades
                    ADD Subtarefas NVARCHAR(MAX) NULL;
            """)

            cursor.execute("""
                IF COL_LENGTH('Actividades', 'Colaboradores') IS NULL
                    ALTER TABLE Actividades ADD Colaboradores NVARCHAR(MAX) NULL;
            """)

            cursor.execute("""
                IF COL_LENGTH('Actividades', 'Cliente') IS NULL
                    ALTER TABLE Actividades ADD Cliente NVARCHAR(255) NULL;
            """)

            cursor.execute("""
                IF NOT EXISTS (
                    SELECT 1
                    FROM sys.indexes
                    WHERE name =
                        'UX_Actividades_OrigemId'
                )

                CREATE UNIQUE INDEX
                    UX_Actividades_OrigemId
                ON Actividades(OrigemId)
                WHERE OrigemId IS NOT NULL;
            """)

            cursor.execute("""
                UPDATE Actividades

                SET Estado = 'Pendente'

                WHERE Estado IS NULL
                   OR LTRIM(RTRIM(Estado)) = '';

                UPDATE Actividades

                SET Estado = 'Resolvida'

                WHERE LOWER(
                    LTRIM(RTRIM(Estado))
                ) IN (
                    'finalizada',
                    'finalizado',
                    'resolvido'
                );
            """)

            conn.commit()

        _activity_schema_ready = True


def normalizar_estado(value):

    return ESTADOS_ATIVIDADE.get(
        str(value or "").strip().casefold()
    )


# ============================================================
# AUTORIZACAO
# ============================================================

def nomes_da_atividade(responsavel, colaboradores):
    if isinstance(colaboradores, str):
        try:
            colaboradores = json.loads(colaboradores)
        except ValueError:
            colaboradores = []
    lista = colaboradores if isinstance(colaboradores, list) else []
    nomes = {}
    for nome in [responsavel, *lista]:
        if isinstance(nome, str) and nome.strip():
            nomes.setdefault(nome.strip().casefold(), nome.strip())
    return list(nomes.values())


def utilizador_pode_alterar_atividade(cursor, actor_id, responsavel, colaboradores=None):

    if actor_id is None:

        return None, (
            jsonify({
                "success": False,
                "error": "Utilizador nao identificado"
            }),
            401
        )

    cursor.execute(
        """
        SELECT TOP 1
            Id,
            Nome,
            Email,
            Perfil
        FROM Utilizadores
        WHERE Id = ?
        """,
        (actor_id,)
    )

    utilizador = cursor.fetchone()

    if not utilizador:

        return None, (
            jsonify({
                "success": False,
                "error": "Utilizador nao encontrado"
            }),
            401
        )

    _id, nome, email, perfil = utilizador

    email_admin = os.getenv(
        "ADMIN_EMAIL",
        "vchiconela06@gmail.com"
    ).strip().casefold()

    is_admin = (
        str(perfil or "").strip().casefold()
        in {
            "admin",
            "administrador",
            "administrator"
        }
        or
        str(email or "").strip().casefold()
        == email_admin
    )

    participantes = nomes_da_atividade(responsavel, colaboradores)
    autorizado = str(nome or "").strip().casefold() in {p.casefold() for p in participantes}

    if not is_admin and not autorizado:

        return None, (
            jsonify({
                "success": False,
                "error":
                    "Apenas o responsavel ou "
                    "um administrador pode alterar "
                    "esta atividade"
            }),
            403
        )

    return utilizador, None


# ============================================================
# TRANSPORTAR PENDENTES
# ============================================================

def transportar_pendentes_para_semana_atual(conn):

    hoje = date.today()

    segunda_atual = (
        hoje - timedelta(
            days=hoje.weekday()
        )
    )

    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO Actividades
        (
            ColaboradorNome,
            Descricao,
            Cliente,
            DataAtividade,
            Estado,
            OrigemId,
            Colaboradores
        )

        SELECT
            a.ColaboradorNome,
            a.Descricao,
            a.Cliente,

            DATEADD(
                day,
                (
                    (
                        DATEDIFF(
                            day,
                            CAST(
                                a.DataAtividade
                                AS date
                            ),
                            ?
                        ) + 6
                    ) / 7
                ) * 7,
                a.DataAtividade
            ),

            a.Estado,
            a.Id,
            a.Colaboradores

        FROM Actividades a

        WHERE a.DataAtividade < ?

        AND LOWER(
            LTRIM(
                RTRIM(a.Estado)
            )
        ) IN (
            'pendente',
            'em andamento'
        )

        AND NOT EXISTS (
            SELECT 1
            FROM Actividades copia
            WHERE copia.OrigemId = a.Id
        )
    """, (
        segunda_atual,
        segunda_atual
    ))

    conn.commit()


# ============================================================
# HOME
# ============================================================

@app.route("/")
def home():

    return jsonify({
        "status": "ok",
        "sistema": "Agenda.App",
        "email": app.config[
            "MAIL_USERNAME"
        ]
    })


# ============================================================
# TESTAR WHATSAPP
# ============================================================

@app.route("/api/clientes", methods=["GET", "POST"])
def clientes():
    """Lista e regista clientes na base de dados da AgendaApp."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        ensure_clients_schema(cursor)

        if request.method == "GET":
            cursor.execute("SELECT Id, Nome, Morada, Telefone FROM dbo.Clientes ORDER BY Nome")
            rows = cursor.fetchall()
            resultado = [{"Id": row[0], "Nome": row[1], "Morada": row[2] or "", "Telefone": row[3] or ""} for row in rows]
            cursor.close()
            conn.close()
            return jsonify(resultado)

        data = request.get_json(silent=True) or {}
        nome = (data.get("nome") or data.get("Nome") or "").strip()
        if not nome:
            cursor.close()
            conn.close()
            return jsonify({"success": False, "error": "Nome do cliente obrigatorio."}), 400

        cursor.execute("SELECT Id, Nome FROM dbo.Clientes WHERE Nome = ?", nome)
        row = cursor.fetchone()
        if row is None:
            cursor.execute("INSERT INTO dbo.Clientes (Nome) VALUES (?)", nome)
            conn.commit()
        cursor.execute("SELECT Id, Nome FROM dbo.Clientes WHERE Nome = ?", nome)
        row = cursor.fetchone()
        if row is None:
            cursor.close()
            conn.close()
            app.logger.error("Cliente inserido mas nao foi encontrado na leitura seguinte")
            return jsonify({"success": False, "error": "Nao foi possivel confirmar o cliente guardado."}), 500
        cursor.close()
        conn.close()
        return jsonify({"Id": row[0], "Nome": row[1]}), 201
    except Exception as e:
        app.logger.exception("Erro ao aceder aos clientes da AgendaApp")
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/clientes/sincronizar", methods=["POST"])
def sincronizar_clientes():
    """Importa clientes de infordata.dbo.cl para a tabela de clientes da AgendaApp."""
    conexao_fonte = conexao_agenda = cursor_fonte = cursor_agenda = None
    try:
        conexao_fonte = get_connection_local()
        cursor_fonte = conexao_fonte.cursor()
        cursor_fonte.execute("""
            SELECT clstamp, nome, morada, telefone
            FROM dbo.cl
            WHERE nome IS NOT NULL AND LTRIM(RTRIM(nome)) <> ''
        """)
        clientes_fonte = cursor_fonte.fetchall()

        conexao_agenda = get_connection()
        cursor_agenda = conexao_agenda.cursor()
        ensure_clients_schema(cursor_agenda)
        inseridos = 0
        atualizados = 0
        for cliente in clientes_fonte:
            stamp = str(cliente[0]).strip() if cliente[0] is not None else None
            nome = str(cliente[1]).strip()
            morada = str(cliente[2]).strip() if cliente[2] is not None else None
            telefone = str(cliente[3]).strip() if cliente[3] is not None else None
            if stamp:
                cursor_agenda.execute("SELECT Id FROM dbo.Clientes WHERE Clistamp = ?", stamp)
            else:
                cursor_agenda.execute("SELECT Id FROM dbo.Clientes WHERE Nome = ? AND Clistamp IS NULL", nome)
            existente = cursor_agenda.fetchone()
            if existente:
                cursor_agenda.execute("""
                    UPDATE dbo.Clientes SET Nome = ?, Morada = ?, Telefone = ? WHERE Id = ?
                """, nome, morada, telefone, existente[0])
                atualizados += 1
            else:
                cursor_agenda.execute("""
                    INSERT INTO dbo.Clientes (Nome, Clistamp, Morada, Telefone)
                    VALUES (?, ?, ?, ?)
                """, nome, stamp, morada, telefone)
                inseridos += 1
        conexao_agenda.commit()
        return jsonify({"success": True, "total": len(clientes_fonte), "inseridos": inseridos,
                        "atualizados": atualizados,
                        "mensagem": f"Sincronizacao concluida: {inseridos} novo(s), {atualizados} atualizado(s)."})
    except Exception as e:
        app.logger.exception("Erro ao sincronizar infordata.dbo.cl com a AgendaApp")
        if conexao_agenda:
            conexao_agenda.rollback()
        # Detail helps identify connection, table, or schema errors during setup.
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        for cursor in (cursor_fonte, cursor_agenda):
            if cursor:
                cursor.close()
        for conn in (conexao_fonte, conexao_agenda):
            if conn:
                conn.close()


# ============================================================
# TESTAR WHATSAPP
# ============================================================

@app.route(
    "/api/whatsapp/testar",
    methods=["POST"]
)
def testar_whatsapp():

    data = request.get_json(
        silent=True
    ) or {}

    numero = data.get("numero")

    mensagem = (
        data.get("mensagem")
        or
        "Teste do Agenda.App via WhatsApp."
    )

    if not numero:

        return jsonify({
            "success": False,
            "error":
                "Informe o numero de WhatsApp."
        }), 400

    sucesso, resultado = enviar_whatsapp(
        numero,
        mensagem
    )

    if sucesso:

        return jsonify({
            "success": True,
            "mensagem":
                "WhatsApp enviado com sucesso.",
            "resultado": resultado
        })

    return jsonify({
        "success": False,
        "error": resultado
    }), 500


# ============================================================
# LOGIN
# ============================================================

@app.route(
    "/api/login",
    methods=["POST"]
)
def login():

    data = request.get_json(
        silent=True
    ) or {}

    email = (
        data.get("email")
        or ""
    ).strip()

    password = (
        data.get("password")
        or ""
    )

    if not email or not password:

        return jsonify({
            "erro":
                "Por favor, preencha todos os campos"
        }), 400

    try:

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT TOP 1
                Id,
                Nome,
                Email,
                Perfil,
                Telefone
            FROM Utilizadores
            WHERE Email = ?
              AND Password = ?
            """,
            (
                email,
                password
            )
        )

        utilizador = cursor.fetchone()

        cursor.close()
        conn.close()

        if not utilizador:

            return jsonify({
                "erro":
                    "Email ou password incorretos"
            }), 401

        return jsonify({
            "utilizador": {
                "id": utilizador[0],
                "nome": utilizador[1],
                "email": utilizador[2],
                "perfil": utilizador[3],
                "numero": utilizador[4] or ""
            }
        })

    except Exception as e:

        app.logger.exception(
            "Erro no login"
        )

        return jsonify({
            "erro": str(e)
        }), 500


# ============================================================
# UTILIZADORES - GET
# ============================================================

@app.route(
    "/api/utilizadores",
    methods=["GET"]
)
def listar_utilizadores():

    try:

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                Id,
                Nome,
                Email,
                Perfil,
                Telefone
            FROM Utilizadores
            ORDER BY Nome
            """
        )

        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify([
            {
                "id": r[0],
                "nome": r[1],
                "email": r[2],
                "perfil": r[3],
                "numero": r[4] or ""
            }
            for r in rows
        ])

    except Exception as e:

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============================================================
# UTILIZADORES - POST
# ============================================================

@app.route(
    "/api/utilizadores",
    methods=["POST"]
)
def criar_utilizador():

    data = request.get_json(
        silent=True
    )

    if not data:

        return jsonify({
            "success": False,
            "error":
                "Nenhum dado enviado"
        }), 400

    numero_enviado = (
        "numero" in data
        or
        "telefone" in data
    )

    numero = (
        str(
            data.get("numero")
            or
            data.get("telefone")
            or
            ""
        ).strip()
        if numero_enviado
        else None
    )

    try:

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO Utilizadores
            (
                Nome,
                Email,
                Password,
                Perfil,
                Telefone
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                data.get("nome"),
                data.get("email"),
                data.get("password"),
                data.get("perfil"),
                numero
            )
        )

        conn.commit()

        cursor.close()
        conn.close()

        return jsonify({
            "success": True
        }), 201

    except Exception as e:

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============================================================
# UTILIZADORES - PUT
# ============================================================

@app.route(
    "/api/utilizadores/<int:id>",
    methods=["PUT"]
)
def atualizar_utilizador(id):

    data = request.get_json(
        silent=True
    ) or {}

    nome = (
        data.get("nome")
        or ""
    ).strip()

    email = (
        data.get("email")
        or ""
    ).strip()

    password = (
        data.get("password")
        or ""
    ).strip()

    perfil = (
        data.get("perfil")
        or "funcionario"
    ).strip()

    numero_enviado = (
        "numero" in data
        or
        "telefone" in data
    )

    numero = (
        str(
            data.get("numero")
            or
            data.get("telefone")
            or
            ""
        ).strip()
        if numero_enviado
        else None
    )

    if not nome or not email:

        return jsonify({
            "erro":
                "Nome e email sao obrigatorios"
        }), 400

    try:

        with get_connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT TOP 1 Id
                FROM Utilizadores
                WHERE Email = ?
                  AND Id <> ?
                """,
                (
                    email,
                    id
                )
            )

            if cursor.fetchone():

                return jsonify({
                    "erro":
                        "Ja existe outro utilizador "
                        "com este email"
                }), 409

            if password:

                cursor.execute(
                    """
                    UPDATE Utilizadores

                    SET
                        Nome = ?,
                        Email = ?,
                        Password = ?,
                        Perfil = ?,
                        Telefone =
                            CASE
                                WHEN ? IS NULL
                                THEN Telefone
                                ELSE ?
                            END

                    WHERE Id = ?
                    """,
                    (
                        nome,
                        email,
                        password,
                        perfil,
                        numero,
                        numero,
                        id
                    )
                )

            else:

                cursor.execute(
                    """
                    UPDATE Utilizadores

                    SET
                        Nome = ?,
                        Email = ?,
                        Perfil = ?,
                        Telefone =
                            CASE
                                WHEN ? IS NULL
                                THEN Telefone
                                ELSE ?
                            END

                    WHERE Id = ?
                    """,
                    (
                        nome,
                        email,
                        perfil,
                        numero,
                        numero,
                        id
                    )
                )

            conn.commit()

        return jsonify({
            "success": True
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "erro": str(e)
        }), 500


# ============================================================
# UTILIZADORES - DELETE
# ============================================================

@app.route(
    "/api/utilizadores/<int:id>",
    methods=["DELETE", "POST"]
)
def eliminar_utilizador(id):

    try:

        with get_connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                DELETE FROM Utilizadores
                WHERE Id = ?
                """,
                (id,)
            )

            eliminado = cursor.rowcount

            conn.commit()

        if eliminado == 0:

            return jsonify({
                "success": False,
                "error":
                    "Utilizador nao encontrado"
            }), 404

        return jsonify({
            "success": True
        }), 200

    except Exception as e:

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============================================================
# DADOS DA AGENDA
# ============================================================

@app.route(
    "/api/dados",
    methods=["GET"]
)
def dados():

    try:

        with get_connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT
                    f.Nome,
                    f.Segunda,
                    f.Terca,
                    f.Quarta,
                    f.Quinta,
                    f.Sexta,
                    u.Telefone

                FROM Funcionarios f

                LEFT JOIN Utilizadores u
                    ON LOWER(
                        LTRIM(
                            RTRIM(f.Nome)
                        )
                    )
                    =
                    LOWER(
                        LTRIM(
                            RTRIM(u.Nome)
                        )
                    )

                ORDER BY f.Nome
                """
            )

            rows = cursor.fetchall()

        return jsonify([
            {
                "Nome": r[0],
                "Segunda": r[1],
                "Terca": r[2],
                "Quarta": r[3],
                "Quinta": r[4],
                "Sexta": r[5],
                "numero": r[6] or ""
            }
            for r in rows
        ])

    except Exception as e:

        return jsonify({
            "error": str(e)
        }), 500


# ============================================================
# ATIVIDADES - GET
# ============================================================

@app.route(
    "/api/atividades",
    methods=["GET"]
)
def listar_atividades():

    try:

        ensure_activity_status_schema()

        conn = get_connection()

        transportar_pendentes_para_semana_atual(
            conn
        )

        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                Id,
                ColaboradorNome,
                Descricao,
                DataAtividade,
                Estado,
                Subtarefas,
                Cliente,
                Colaboradores

            FROM Actividades

            ORDER BY DataAtividade DESC
            """
        )

        rows = cursor.fetchall()

        cursor.close()
        conn.close()

        return jsonify([
            {
                "Id": r[0],
                "ColaboradorNome": r[1],
                "Descricao": r[2],
                "DataAtividade": str(r[3]),
                "Estado": r[4] or "Pendente",
                "Subtarefas": r[5] or "[]",
                "Cliente": r[6] or "",
                "Colaboradores": r[7] or "[]"
            }
            for r in rows
        ])

    except Exception as e:

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============================================================
# ATIVIDADES - CRIAR
# ============================================================

@app.route(
    "/api/atividades",
    methods=["POST"]
)
def criar_atividade():

    data = request.get_json(
        silent=True
    )

    if not data:

        return jsonify({
            "success": False,
            "error":
                "Nenhum dado enviado"
        }), 400

    try:

        ensure_activity_status_schema()

        conn = get_connection()
        cursor = conn.cursor()

        colaborador = (
            data.get("colaborador")
            or ""
        ).strip()

        descricao = (
            data.get("descricao")
            or ""
        ).strip()

        data_atividade = (
            data.get("data")
            or ""
        )

        subtarefas = serializar_subtarefas(
            data.get("subtarefas", [])
        )

        if not colaborador:

            cursor.close()
            conn.close()

            return jsonify({
                "success": False,
                "error":
                    "Colaborador obrigatorio"
            }), 400

        if not descricao:

            cursor.close()
            conn.close()

            return jsonify({
                "success": False,
                "error":
                    "Descricao obrigatoria"
            }), 400

        if not data_atividade:

            cursor.close()
            conn.close()

            return jsonify({
                "success": False,
                "error":
                    "Data obrigatoria"
            }), 400

        # ----------------------------------------------------
        # INSERIR ATIVIDADE
        # ----------------------------------------------------

        cursor.execute(
            """
            INSERT INTO Actividades
            (
                ColaboradorNome,
                Descricao,
                DataAtividade,
                Estado,
                Subtarefas,
                Cliente,
                Colaboradores
            )

            VALUES (
                ?,
                ?,
                ?,
                'Pendente',
                ?,
                ?,
                ?
            )
            """,
            (
                colaborador,
                descricao,
                data_atividade,
                subtarefas,
                (data.get("cliente") or data.get("Cliente") or "").strip(),
                json.dumps(nomes_da_atividade(colaborador, data.get("colaboradores")), ensure_ascii=False)
            )
        )

        conn.commit()

        # ----------------------------------------------------
        # BUSCAR EMAIL DO FUNCIONARIO
        # ----------------------------------------------------

        cursor.execute(
            """
            SELECT TOP 1
                Email

            FROM Utilizadores

            WHERE LOWER(
                LTRIM(
                    RTRIM(Nome)
                )
            )
            =
            LOWER(
                LTRIM(
                    RTRIM(?)
                )
            )

            AND Email IS NOT NULL

            AND LTRIM(
                RTRIM(Email)
            ) <> ''
            """,
            (
                colaborador,
            )
        )

        funcionario = cursor.fetchone()

        # ----------------------------------------------------
        # BUSCAR EMAILS DOS ADMINISTRADORES
        # ----------------------------------------------------

        destinatarios_admin = obter_emails_admin(
            cursor
        )

        cursor.close()
        conn.close()

        # ----------------------------------------------------
        # EMAIL FUNCIONARIO
        # ----------------------------------------------------

      # Obter a saudação dinâmica (Bom dia / Boa tarde / Boa noite)
        saudacao = saudacao_servidor()

        # Envio de E-mail para o Funcionário
        email_funcionario = enviar_email(
    funcionario[0] if funcionario else None,
    "Agenda Semanal | Nova atividade atribuída",
            f"""{saudacao}, {colaborador}.

Foi-lhe atribuída uma nova atividade. Aceda à plataforma para consultar os detalhes:
{APP_URL}

Com os melhores cumprimentos,
Equipa da Infordata
"""

)

        # ----------------------------------------------------
        # EMAIL ADMIN
        # ----------------------------------------------------
        corpo_admin = f"""{saudacao},

Foi registada uma nova atividade na plataforma Agenda Semanal. Aceda à plataforma para consultar os detalhes:
{APP_URL}

Com os melhores cumprimentos,
Agenda Semanal | Infordata
"""

        email_admin = enviar_email_admin(
            destinatarios_admin,
            "Agenda Semanal | Nova atividade registada",
            corpo_admin
        )
        

        return jsonify({
            "success": True,
            "emailFuncionario":
                email_funcionario,
            "emailAdministrador":
                email_admin
        }), 201

    except Exception as e:

        app.logger.exception(
            "Erro ao criar atividade."
        )

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============================================================
# ATIVIDADE - EDITAR
# ============================================================

@app.route(
    "/api/atividades/<int:id>",
    methods=["PUT"]
)
def atualizar_atividade(id):

    data = request.get_json(
        silent=True
    ) or {}

    colaborador = (
        data.get("colaborador")
        or
        data.get("ColaboradorNome")
    )

    descricao = (
        data.get("descricao")
        or
        data.get("Descricao")
    )

    data_atividade = (
        data.get("data")
        or
        data.get("DataAtividade")
    )

    actor_id = data.get(
        "actorId"
    )

    if (
        not colaborador
        or
        not descricao
        or
        not data_atividade
    ):

        return jsonify({
            "success": False,
            "error":
                "Colaborador, descricao e data "
                "sao obrigatorios"
        }), 400

    try:

        ensure_activity_status_schema()

        with get_connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT TOP 1
                    ColaboradorNome,
                    Descricao,
                    DataAtividade,
                    Subtarefas,
                    Colaboradores,
                    Cliente

                FROM Actividades

                WHERE Id = ?
                """,
                (id,)
            )

            anterior = cursor.fetchone()

            if not anterior:

                return jsonify({
                    "success": False,
                    "error":
                        "Atividade nao encontrada"
                }), 404

            _utilizador, erro_autorizacao = (
                utilizador_pode_alterar_atividade(
                    cursor,
                    actor_id,
                    anterior[0]
                )
            )

            if erro_autorizacao:

                return erro_autorizacao

            if _utilizador is None:
                return jsonify({
                    "success": False,
                    "error": "Utilizador nao identificado"
                }), 401

            colaboradores = nomes_da_atividade(
                anterior[0], data.get("colaboradores", anterior[4])
            )
            subtarefas = serializar_subtarefas(
                data.get("subtarefas", data.get("Subtarefas", anterior[3]))
            )
            cliente = data.get("cliente", data.get("Cliente", anterior[5]))
            if colaborador.strip().casefold() == anterior[0].strip().casefold():
                colaborador = anterior[0]
            else:
                colaboradores = [
                    nome for nome in colaboradores
                    if nome.casefold() != anterior[0].strip().casefold()
                ]

            autor = (
                "Utilizador nao identificado"
            )

            if actor_id is not None:

                cursor.execute(
                    """
                    SELECT TOP 1
                        Nome

                    FROM Utilizadores

                    WHERE Id = ?
                    """,
                    (actor_id,)
                )

                utilizador = cursor.fetchone()

                if utilizador:

                    autor = str(
                        utilizador[0]
                        or
                        autor
                    )

            destinatarios = (
                obter_emails_admin(
                    cursor
                )
            )

            cursor.execute(
                """
                UPDATE Actividades

                SET
                    ColaboradorNome = ?,
                    Descricao = ?,
                    DataAtividade = ?,
                    Subtarefas = ?,
                    Cliente = ?,
                    Colaboradores = ?

                WHERE Id = ?
                """,
                (
                    colaborador,
                    descricao,
                    data_atividade,
                    subtarefas,
                    (cliente or "").strip(),
                    json.dumps(nomes_da_atividade(colaborador, colaboradores), ensure_ascii=False),
                    id
                )
            )

            conn.commit()

        corpo = f"""Ola,

O funcionario {autor} editou uma atividade na plataforma Agenda Semanal.

Consulte a atividade na plataforma:
{APP_URL}

Com os melhores cumprimentos,
Agenda Semanal | Infordata
"""

        email_enviado = enviar_email_admin(
            destinatarios,
            "Agenda Semanal | Atividade atualizada",
            corpo
        )

        return jsonify({
            "success": True,
            "emailEnviado": email_enviado
        })

    except Exception as e:

        app.logger.exception(
            "Erro ao atualizar atividade."
        )

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============================================================
# ATIVIDADE - ALTERAR ESTADO
# ============================================================

@app.route(
    "/api/atividades/<int:id>/estado",
    methods=["PUT", "PATCH"]
)
def atualizar_estado_atividade(id):

    data = request.get_json(
        silent=True
    ) or {}

    estado = normalizar_estado(
        data.get("estado")
    )

    actor_id = data.get(
        "actorId"
    )

    if not estado:

        return jsonify({
            "success": False,
            "error":
                "Estado invalido. Escolha "
                "Pendente, Em andamento ou Resolvida"
        }), 400

    if actor_id is None:

        return jsonify({
            "success": False,
            "error":
                "Utilizador nao identificado"
        }), 401

    try:

        ensure_activity_status_schema()

        with get_connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT TOP 1
                    ColaboradorNome,
                    Descricao,
                    DataAtividade,
                    Estado,
                    Colaboradores

                FROM Actividades

                WHERE Id = ?
                """,
                (id,)
            )

            atividade = cursor.fetchone()

            if not atividade:

                return jsonify({
                    "success": False,
                    "error":
                        "Atividade nao encontrada"
                }), 404

            (
                utilizador_autorizado,
                erro_autorizacao
            ) = utilizador_pode_alterar_atividade(
                cursor,
                actor_id,
                atividade[0],
                atividade[4]
            )

            if erro_autorizacao:

                return erro_autorizacao

            cursor.execute(
                """
                UPDATE Actividades

                SET Estado = ?

                WHERE Id = ?
                """,
                (
                    estado,
                    id
                )
            )

            conn.commit()

        return jsonify({
            "success": True,
            "estado": estado,
            "emailEnviado": False
        })

    except Exception as e:

        app.logger.exception(
            "Erro ao alterar estado."
        )

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============================================================
# ATIVIDADE - ELIMINAR
# ============================================================

@app.route(
    "/api/atividades/<int:id>",
    methods=["DELETE", "POST"]
)
def eliminar_atividade(id):

    data = request.get_json(
        silent=True
    ) or {}

    actor_id = data.get(
        "actorId"
    )

    try:

        with get_connection() as conn:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT TOP 1
                    ColaboradorNome,
                    Descricao,
                    DataAtividade,
                    Colaboradores

                FROM Actividades

                WHERE Id = ?
                """,
                (id,)
            )

            atividade = cursor.fetchone()

            if not atividade:

                return jsonify({
                    "success": False,
                    "error":
                        "Atividade nao encontrada"
                }), 404

            _utilizador, erro_autorizacao = (
                utilizador_pode_alterar_atividade(
                    cursor,
                    actor_id,
                    atividade[0]
                )
            )

            if erro_autorizacao:

                return erro_autorizacao

            autor = "Utilizador não identificado"
            if actor_id is not None:
                cursor.execute(
                    "SELECT TOP 1 Nome FROM Utilizadores WHERE Id = ?",
                    (actor_id,)
                )
                utilizador = cursor.fetchone()
                if utilizador and utilizador[0]:
                    autor = str(utilizador[0])

            destinatarios_admin = obter_emails_admin(cursor)

            cursor.execute(
                """
                DELETE FROM Actividades

                WHERE Id = ?
                """,
                (id,)
            )

            eliminado = cursor.rowcount

            conn.commit()

        if eliminado == 0:

            return jsonify({
                "success": False,
                "error":
                    "Atividade nao encontrada"
            }), 404

        corpo = f"""Ola,

O funcionario {autor} eliminou uma atividade na plataforma Agenda Semanal.

Aceda a plataforma Agenda Semanal:
{APP_URL}

Com os melhores cumprimentos,
Agenda Semanal | Infordata
"""
        email_enviado = enviar_email_admin(
            destinatarios_admin,
            "Agenda Semanal | Atividade eliminada",
            corpo
        )

        return jsonify({
            "success": True,
            "emailEnviado": email_enviado
        }), 200

    except Exception as e:

        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============================================================
# INICIAR SERVIDOR
# ============================================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(
            os.getenv(
                "PORT",
                "5000"
            )
        )
    )
