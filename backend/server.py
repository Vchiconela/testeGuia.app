from flask import Flask, jsonify, request
from flask_cors import CORS
import pyodbc
import threading
from datetime import date, timedelta

app = Flask(__name__)
CORS(app)


@app.errorhandler(404)
def route_not_found(_error):
    return jsonify({"success": False, "erro": "Rota da API nao encontrada"}), 404


@app.errorhandler(405)
def method_not_allowed(_error):
    return jsonify({"success": False, "erro": "Metodo nao permitido nesta rota da API"}), 405

# Configuração da base de dados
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


def obter_coluna_telefone(cursor, tabela):
    """Aceita os nomes mais comuns sem obrigar a alterar uma BD existente."""
    cursor.execute("""
        SELECT COLUMN_NAME
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_NAME = ?
    """, (tabela,))
    colunas = {str(row[0]).casefold(): str(row[0]) for row in cursor.fetchall()}
    for candidata in (
        "numero", "telefone", "contacto", "telemovel", "whatsapp",
        "celular", "movel", "fone", "phone",
    ):
        if candidata in colunas:
            return colunas[candidata]
    for nome_normalizado, nome_real in colunas.items():
        if any(parte in nome_normalizado for parte in (
            "numero", "telefone", "contact", "telemovel", "whatsapp",
            "celular", "movel", "fone", "phone",
        )):
            return nome_real
    return None

ESTADOS_ATIVIDADE = {
    "pendente": "Pendente",
    "em andamento": "Em andamento",
    "resolvida": "Resolvida",
}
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
                IF COL_LENGTH('Actividades', 'Estado') IS NULL
                    ALTER TABLE Actividades ADD Estado NVARCHAR(20) NOT NULL
                        CONSTRAINT DF_Actividades_Estado DEFAULT 'Pendente';
            """)
            cursor.execute("""
                IF COL_LENGTH('Actividades', 'OrigemId') IS NULL
                    ALTER TABLE Actividades ADD OrigemId INT NULL;
            """)
            cursor.execute("""
                IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'UX_Actividades_OrigemId')
                    CREATE UNIQUE INDEX UX_Actividades_OrigemId ON Actividades(OrigemId)
                    WHERE OrigemId IS NOT NULL;
            """)
            cursor.execute("""
                UPDATE Actividades SET Estado = 'Pendente'
                WHERE Estado IS NULL OR LTRIM(RTRIM(Estado)) = '';
                UPDATE Actividades SET Estado = 'Resolvida'
                WHERE LOWER(LTRIM(RTRIM(Estado))) IN ('finalizada', 'finalizado', 'resolvido');
            """)
            conn.commit()
        _activity_schema_ready = True


def normalizar_estado(value):
    return ESTADOS_ATIVIDADE.get(str(value or "").strip().casefold())


def transportar_pendentes_para_semana_atual(conn):
    """Traz para a semana atual as tarefas abertas que ainda não foram transportadas."""
    hoje = date.today()
    segunda_atual = hoje - timedelta(days=hoje.weekday())
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO Actividades (ColaboradorNome, Descricao, DataAtividade, Estado, OrigemId)
        SELECT
            a.ColaboradorNome,
            a.Descricao,
            DATEADD(
                day,
                ((DATEDIFF(day, CAST(a.DataAtividade AS date), ?) + 6) / 7) * 7,
                a.DataAtividade
            ),
            a.Estado,
            a.Id
        FROM Actividades a
        WHERE a.DataAtividade < ?
          AND LOWER(LTRIM(RTRIM(a.Estado))) IN ('pendente', 'em andamento')
          AND NOT EXISTS (SELECT 1 FROM Actividades copia WHERE copia.OrigemId = a.Id)
    """, (segunda_atual, segunda_atual))
    conn.commit()


@app.route("/")
def home():
    return jsonify({"status": "ok"})

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify({"erro": "Por favor, preencha todos os campos"}), 400

    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT TOP 1 Id, Nome, Email, Perfil, Telefone FROM Utilizadores WHERE Email = ? AND Password = ?",
                (email, password),
            )
            utilizador = cursor.fetchone()

        if not utilizador:
            return jsonify({"erro": "Email ou password incorretos"}), 401

        return jsonify({
            "utilizador": {
                "id": utilizador[0],
                "nome": utilizador[1],
                "email": utilizador[2],
                "perfil": utilizador[3],
                "numero": utilizador[4] or "",
            }
        })
    except Exception as e:
        return jsonify({"erro": str(e)}), 500

# --- ROTAS DE UTILIZADORES ---
@app.route("/api/utilizadores", methods=["GET"])
def listar_utilizadores():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT Id, Nome, Email, Perfil, Telefone "
            "FROM Utilizadores ORDER BY Nome"
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify([{
            "id": r[0], "nome": r[1], "email": r[2], "perfil": r[3], "numero": r[4] or ""
        } for r in rows])
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/utilizadores", methods=["POST"])
def criar_utilizador():
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"success": False, "error": "Nenhum dado enviado"}), 400
    numero_enviado = "numero" in data or "telefone" in data
    numero = str(data.get("numero") or data.get("telefone") or "").strip() if numero_enviado else None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO Utilizadores (Nome, Email, Password, Perfil, Telefone) "
            "VALUES (?, ?, ?, ?, ?)",
            (data.get("nome"), data.get("email"), data.get("password"), data.get("perfil"), numero),
        )
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True}), 201
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/utilizadores/<int:id>", methods=["PUT"])
def atualizar_utilizador(id):
    data = request.get_json(silent=True) or {}
    nome = (data.get("nome") or "").strip()
    email = (data.get("email") or "").strip()
    password = (data.get("password") or "").strip()
    perfil = (data.get("perfil") or "funcionario").strip()
    numero_enviado = "numero" in data or "telefone" in data
    numero = str(data.get("numero") or data.get("telefone") or "").strip() if numero_enviado else None

    if not nome or not email:
        return jsonify({"erro": "Nome e email sao obrigatorios"}), 400

    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT TOP 1 Id FROM Utilizadores WHERE Email = ? AND Id <> ?", (email, id))
            if cursor.fetchone():
                return jsonify({"erro": "Ja existe outro utilizador com este email"}), 409

            if password:
                cursor.execute(
                    "UPDATE Utilizadores SET Nome = ?, Email = ?, Password = ?, Perfil = ?, "
                    "Telefone = CASE WHEN ? IS NULL THEN Telefone ELSE ? END WHERE Id = ?",
                    (nome, email, password, perfil, numero, numero, id),
                )
            else:
                cursor.execute(
                    "UPDATE Utilizadores SET Nome = ?, Email = ?, Perfil = ?, "
                    "Telefone = CASE WHEN ? IS NULL THEN Telefone ELSE ? END WHERE Id = ?",
                    (nome, email, perfil, numero, numero, id),
                )
            conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "erro": str(e)}), 500

@app.route("/api/utilizadores/<int:id>", methods=["DELETE", "POST"])
def eliminar_utilizador(id):
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM Utilizadores WHERE Id = ?", (id,))
            eliminado = cursor.rowcount
            conn.commit()

        if eliminado == 0:
            return jsonify({"success": False, "error": "Utilizador nao encontrado"}), 404
        return jsonify({"success": True}), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/dados", methods=["GET"])
def dados():
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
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
                    ON LOWER(LTRIM(RTRIM(f.Nome))) =
                       LOWER(LTRIM(RTRIM(u.Nome)))
                ORDER BY f.Nome
            """)
            rows = cursor.fetchall()
        return jsonify([
            {
                "Nome": r[0], "Segunda": r[1], "Terca": r[2], "Quarta": r[3],
                "Quinta": r[4], "Sexta": r[5], "numero": r[6] or "",
            }
            for r in rows
        ])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- ROTAS DE ATIVIDADES ---
@app.route("/api/atividades", methods=["GET"])
def listar_atividades():
    try:
        ensure_activity_status_schema()
        conn = get_connection()
        transportar_pendentes_para_semana_atual(conn)
        cursor = conn.cursor()
        cursor.execute("SELECT Id, ColaboradorNome, Descricao, DataAtividade, Estado FROM Actividades ORDER BY DataAtividade DESC")
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify([{
            "Id": r[0],
            "ColaboradorNome": r[1],
            "Descricao": r[2],
            "DataAtividade": str(r[3]),
            "Estado": r[4] or "Pendente",
        } for r in rows])
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/atividades", methods=["POST"])
def criar_atividade():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "Nenhum dado enviado"}), 400
    try:
        ensure_activity_status_schema()
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO Actividades (ColaboradorNome, Descricao, DataAtividade, Estado) VALUES (?, ?, ?, 'Pendente')",
                       (data.get("colaborador"), data.get("descricao"), data.get("data")))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True}), 201
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/atividades/<int:id>", methods=["PUT"])
def atualizar_atividade(id):
    data = request.get_json(silent=True) or {}
    colaborador = data.get("colaborador") or data.get("ColaboradorNome")
    descricao = data.get("descricao") or data.get("Descricao")
    data_atividade = data.get("data") or data.get("DataAtividade")

    if not colaborador or not descricao or not data_atividade:
        return jsonify({"success": False, "error": "Colaborador, descricao e data sao obrigatorios"}), 400

    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE Actividades SET ColaboradorNome = ?, Descricao = ?, DataAtividade = ? WHERE Id = ?",
                (colaborador, descricao, data_atividade, id),
            )
            conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/atividades/<int:id>/estado", methods=["PUT", "PATCH"])
def atualizar_estado_atividade(id):
    data = request.get_json(silent=True) or {}
    estado = normalizar_estado(data.get("estado"))
    actor_id = data.get("actorId")

    if not estado:
        return jsonify({
            "success": False,
            "error": "Estado invalido. Escolha Pendente, Em andamento ou Resolvida",
        }), 400
    if actor_id is None:
        return jsonify({"success": False, "error": "Utilizador nao identificado"}), 401

    try:
        ensure_activity_status_schema()
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT TOP 1 ColaboradorNome FROM Actividades WHERE Id = ?", (id,))
            atividade = cursor.fetchone()
            if not atividade:
                return jsonify({"success": False, "error": "Atividade nao encontrada"}), 404

            cursor.execute(
                "SELECT TOP 1 Nome, Email, Perfil FROM Utilizadores WHERE Id = ?",
                (actor_id,),
            )
            utilizador = cursor.fetchone()
            if not utilizador:
                return jsonify({"success": False, "error": "Utilizador nao encontrado"}), 401

            nome, email, perfil = utilizador
            perfil_normalizado = str(perfil or "").strip().casefold()
            email_normalizado = str(email or "").strip().casefold()
            is_admin = (
                perfil_normalizado in {"admin", "administrador", "administrator"}
                or email_normalizado == "imidio@gmail.com"
            )
            is_responsavel = (
                str(nome or "").strip().casefold()
                == str(atividade[0] or "").strip().casefold()
            )
            if not is_admin and not is_responsavel:
                return jsonify({
                    "success": False,
                    "error": "Apenas o responsavel ou um administrador pode alterar o estado",
                }), 403

            cursor.execute("UPDATE Actividades SET Estado = ? WHERE Id = ?", (estado, id))
            conn.commit()
        return jsonify({"success": True, "estado": estado})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/atividades/<int:id>", methods=["DELETE", "POST"])
def eliminar_atividade(id):
    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM Actividades WHERE Id = ?", (id,))
            eliminado = cursor.rowcount
            conn.commit()

        if eliminado == 0:
            return jsonify({"success": False, "error": "Atividade nao encontrada"}), 404
        return jsonify({"success": True}), 200
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
