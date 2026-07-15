from flask import Flask, jsonify, request
from flask_cors import CORS
import pyodbc

app = Flask(__name__)
CORS(app)

print("🚀 [BACKEND] Servidor Flask inicializado com sucesso!")

# ==========================================
# CONEXÃO SQL SERVER
# ==========================================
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
    return "API está a funcionar 🚀"

# ==========================================
# ROTA DE LOGIN
# ==========================================
@app.route("/api/login", methods=["POST"])  
def login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return jsonify({"erro": "Por favor, preencha todos os campos"}), 400

    try:
        conn = get_connection() 
        cursor = conn.cursor()
        query = "SELECT TOP 1 Id, Nome, Email, Perfil FROM Utilizadores WHERE Email = ? AND Password = ?"
        cursor.execute(query, (email, password))
        utilizador = cursor.fetchone()
        cursor.close()
        conn.close()

        if utilizador:
            return jsonify({
                "mensagem": f"Bem-vindo {utilizador[1]}!", 
                "utilizador": {"id": utilizador[0], "nome": utilizador[1], "email": utilizador[2], "perfil": utilizador[3]}
            }), 200
        return jsonify({"erro": "Email ou Password incorretos"}), 401
    except Exception as e:
        return jsonify({"erro": str(e)}), 500

# ==========================================
# ROTAS DE UTILIZADORES E FUNCIONÁRIOS
# ==========================================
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
        return jsonify({"error": str(e)}), 500

@app.route("/api/utilizadores", methods=["POST"])
def criar_utilizador():
    data = request.get_json()
    nome = (data.get("nome") or "").strip()
    email = (data.get("email") or "").strip()
    password = (data.get("password") or "").strip()
    perfil = (data.get("perfil") or "funcionario").strip()

    if not nome or not email or not password:
        return jsonify({"erro": "Nome, email e password sao obrigatorios"}), 400

    if perfil.lower() not in ["admin", "administrador", "funcionario", "user"]:
        return jsonify({"erro": "Perfil invalido"}), 400

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT TOP 1 Id FROM Utilizadores WHERE Email = ?", (email,))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({"erro": "Ja existe um utilizador com este email"}), 409

        cursor.execute(
            "INSERT INTO Utilizadores (Nome, Email, Password, Perfil) VALUES (?, ?, ?, ?)",
            (nome, email, password, perfil),
        )

        if perfil.lower() not in ["admin", "administrador"]:
            try:
                cursor.execute("SELECT TOP 1 Nome FROM Funcionarios WHERE Nome = ?", (nome,))
                if not cursor.fetchone():
                    cursor.execute("INSERT INTO Funcionarios (Nome) VALUES (?)", (nome,))
            except Exception:
                pass

        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True}), 201
    except Exception as e:
        return jsonify({"success": False, "erro": str(e)}), 500

@app.route("/api/utilizadores/<int:id>", methods=["PUT"])
def atualizar_utilizador(id):
    data = request.get_json()
    nome = (data.get("nome") or "").strip()
    email = (data.get("email") or "").strip()
    password = (data.get("password") or "").strip()
    perfil = (data.get("perfil") or "funcionario").strip()

    if not nome or not email:
        return jsonify({"erro": "Nome e email sao obrigatorios"}), 400

    if perfil.lower() not in ["admin", "administrador", "funcionario", "user"]:
        return jsonify({"erro": "Perfil invalido"}), 400

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT TOP 1 Id FROM Utilizadores WHERE Email = ? AND Id <> ?", (email, id))
        if cursor.fetchone():
            cursor.close()
            conn.close()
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
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "erro": str(e)}), 500

@app.route("/api/utilizadores/<int:id>", methods=["DELETE"])
def eliminar_utilizador(id):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Utilizadores WHERE Id = ?", (id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "erro": str(e)}), 500

@app.route("/api/dados", methods=["GET"])
def dados():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT Nome, Segunda, Terca, Quarta, Quinta, Sexta FROM Funcionarios ORDER BY Nome")
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify([{"Nome": r[0], "Segunda": r[1], "Terca": r[2], "Quarta": r[3], "Quinta": r[4], "Sexta": r[5]} for r in rows])
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ==========================================
# ROTAS DE ATIVIDADES (LISTAR, CRIAR E EDITAR)
# ==========================================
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
        return jsonify({"error": str(e)}), 500

@app.route("/api/atividades", methods=["POST"])
def criar_atividade():
    try:
        data = request.get_json()
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO Actividades (ColaboradorNome, Descricao, DataAtividade) VALUES (?, ?, ?)", 
                       (data.get("colaborador"), data.get("descricao"), data.get("data")))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# 🔥 NOVA ROTA: Atualizar uma atividade existente
@app.route("/api/atividades/<int:id>", methods=["PUT"])
def atualizar_atividade(id):
    try:
        data = request.get_json()
        colaborador = data.get("colaborador") or data.get("ColaboradorNome")
        descricao = data.get("descricao") or data.get("Descricao")
        data_atividade = data.get("data") or data.get("DataAtividade")

        if not descricao:
            return jsonify({"success": False, "error": "Descricao obrigatoria"}), 400

        conn = get_connection()
        cursor = conn.cursor()

        if colaborador and data_atividade:
            cursor.execute(
                "UPDATE Actividades SET ColaboradorNome = ?, Descricao = ?, DataAtividade = ? WHERE Id = ?",
                (colaborador, descricao, data_atividade, id),
            )
        elif data_atividade:
            cursor.execute(
                "UPDATE Actividades SET Descricao = ?, DataAtividade = ? WHERE Id = ?",
                (descricao, data_atividade, id),
            )
        else:
            cursor.execute("UPDATE Actividades SET Descricao = ? WHERE Id = ?", (descricao, id))

        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route("/api/atividades/<int:id>", methods=["DELETE"])
def eliminar_atividade(id):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM Actividades WHERE Id = ?", (id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ==========================================
# INICIAR SERVIDOR
# ==========================================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)
