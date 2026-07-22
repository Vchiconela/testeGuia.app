from flask import Flask, jsonify, request
from flask_cors import CORS
import pyodbc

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
                "SELECT TOP 1 Id, Nome, Email, Perfil FROM Utilizadores WHERE Email = ? AND Password = ?",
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
        cursor.execute("SELECT Id, Nome, Email, Perfil FROM Utilizadores ORDER BY Nome")
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify([{"id": r[0], "nome": r[1], "email": r[2], "perfil": r[3]} for r in rows])
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/utilizadores", methods=["POST"])
def criar_utilizador():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "Nenhum dado enviado"}), 400
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO Utilizadores (Nome, Email, Password, Perfil) VALUES (?, ?, ?, ?)", 
                       (data.get("nome"), data.get("email"), data.get("password"), data.get("perfil")))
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
                    "UPDATE Utilizadores SET Nome = ?, Email = ?, Password = ?, Perfil = ? WHERE Id = ?",
                    (nome, email, password, perfil, id),
                )
            else:
                cursor.execute(
                    "UPDATE Utilizadores SET Nome = ?, Email = ?, Perfil = ? WHERE Id = ?",
                    (nome, email, perfil, id),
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
            cursor.execute("SELECT Nome, Segunda, Terca, Quarta, Quinta, Sexta FROM Funcionarios ORDER BY Nome")
            rows = cursor.fetchall()
        return jsonify([
            {"Nome": r[0], "Segunda": r[1], "Terca": r[2], "Quarta": r[3], "Quinta": r[4], "Sexta": r[5]}
            for r in rows
        ])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# --- ROTAS DE ATIVIDADES ---
@app.route("/api/atividades", methods=["GET"])
def listar_atividades():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT Id, ColaboradorNome, Descricao, DataAtividade FROM Actividades ORDER BY DataAtividade DESC")
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify([{"Id": r[0], "ColaboradorNome": r[1], "Descricao": r[2], "DataAtividade": str(r[3])} for r in rows])
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/atividades", methods=["POST"])
def criar_atividade():
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "error": "Nenhum dado enviado"}), 400
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO Actividades (ColaboradorNome, Descricao, DataAtividade) VALUES (?, ?, ?)", 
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
