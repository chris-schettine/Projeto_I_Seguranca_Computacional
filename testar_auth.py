import sqlite3
import os
import hashlib
import time
import sys

# ─────────────────────────────────────────
#  Utilitários de terminal
# ─────────────────────────────────────────

def limpar_terminal():
    os.system("cls" if os.name == "nt" else "clear")

def linha(char="─", largura=52):
    print(char * largura)

def secao(titulo):
    print()
    print(f"  ── {titulo}")
    linha("·")

def ok(msg):    print(f"  [+] {msg}")
def erro(msg):  print(f"  [x] {msg}")
def aviso(msg): print(f"  [!] {msg}")
def info(msg):  print(f"      {msg}")

def resultado(desc, sucesso):
    ok(desc) if sucesso else erro(desc)

def pausar():
    print()
    input("  Pressione ENTER para voltar ao menu...")

# ─────────────────────────────────────────
#  Banco de dados
# ─────────────────────────────────────────

def criar_banco():
    if os.path.exists("users.db"):
        os.remove("users.db")
    conn = sqlite3.connect("users.db")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id       INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            salt     TEXT
        )
    """)
    conn.commit()
    conn.close()

# ─────────────────────────────────────────
#  Dicionário de ataque (attack_tests.py)
# ─────────────────────────────────────────

DICIONARIO = [
    "123456", "password", "admin", "qwerty",
    "letmein", "12345678", "123456789", "senha123",
    "1234", "abc123", "iloveyou", "monkey",
]

def ataque_dicionario_md5(hash_alvo):
    for senha in DICIONARIO:
        if hashlib.md5(senha.encode()).hexdigest() == hash_alvo:
            return senha
    return None

def ataque_dicionario_sha256_sem_salt(hash_alvo):
    for senha in DICIONARIO:
        if hashlib.sha256(senha.encode()).hexdigest() == hash_alvo:
            return senha
    return None

def ataque_dicionario_sha256_com_salt(hash_alvo, salt):
    for senha in DICIONARIO:
        if hashlib.sha256((senha + salt).encode()).hexdigest() == hash_alvo:
            return senha
    return None

# ─────────────────────────────────────────
#  MÉTODO 1 — Texto puro
# ─────────────────────────────────────────

def testar_plain():
    limpar_terminal()
    linha("═")
    print("  MÉTODO 1: Texto puro  —  auth_plain.py")
    linha("═")

    secao("Banco de dados")
    criar_banco()
    ok("users.db criado")

    conn = sqlite3.connect("users.db")
    conn.execute(
        "INSERT INTO usuarios (username, password) VALUES (?, ?)",
        ("admin", "123456")
    )
    conn.commit()
    conn.close()
    ok("INSERT admin / 123456")

    secao("Conteúdo do banco")
    conn = sqlite3.connect("users.db")
    rows = conn.execute("SELECT id, username, password, salt FROM usuarios").fetchall()
    conn.close()
    info(f"{'ID':<4} {'USERNAME':<12} {'PASSWORD':<20} {'SALT'}")
    linha("·")
    for r in rows:
        aviso(f"{str(r[0]):<4} {str(r[1]):<12} {str(r[2]):<20} {str(r[3])}")

    secao("Login")
    def login(u, p):
        conn = sqlite3.connect("users.db")
        row = conn.execute(
            "SELECT * FROM usuarios WHERE username=? AND password=?", (u, p)
        ).fetchone()
        conn.close()
        return row is not None

    resultado("admin / 123456  (correto)",    login("admin", "123456"))
    resultado("admin / errada  (deve falhar)", not login("admin", "errada"))
    resultado("admin / ADMIN   (deve falhar)", not login("admin", "ADMIN"))
    resultado("naoexiste / 123456 (deve falhar)", not login("naoexiste", "123456"))

    secao("Ataque — leitura direta do banco")
    conn = sqlite3.connect("users.db")
    todos = conn.execute("SELECT username, password FROM usuarios").fetchall()
    conn.close()
    for u, p in todos:
        erro(f"username={u}  password={p}")

    pausar()

# ─────────────────────────────────────────
#  MÉTODO 2 — MD5
# ─────────────────────────────────────────

def testar_md5():
    limpar_terminal()
    linha("═")
    print("  MÉTODO 2: Hash MD5  —  auth_md5.py")
    linha("═")

    secao("Banco de dados")
    criar_banco()
    ok("users.db criado")

    def h(p): return hashlib.md5(p.encode()).hexdigest()

    conn = sqlite3.connect("users.db")
    for user, pwd in [("admin", "123456"), ("joao", "senha123"), ("maria", "123456")]:
        conn.execute(
            "INSERT INTO usuarios (username, password) VALUES (?, ?)",
            (user, h(pwd))
        )
        ok(f"INSERT {user} / {pwd}  →  md5='{h(pwd)}'")
    conn.commit()
    conn.close()

    secao("Conteúdo do banco")
    conn = sqlite3.connect("users.db")
    rows = conn.execute("SELECT username, password FROM usuarios").fetchall()
    conn.close()
    info(f"{'USERNAME':<10} {'HASH MD5'}")
    linha("·")
    hashes = {}
    for r in rows:
        colisao = "  [!] mesmo hash que admin" if r[1] in hashes.values() else ""
        info(f"{r[0]:<10} {r[1]}{colisao}")
        hashes[r[0]] = r[1]

    secao("Login")
    def login(u, p):
        conn = sqlite3.connect("users.db")
        row = conn.execute(
            "SELECT * FROM usuarios WHERE username=? AND password=?", (u, h(p))
        ).fetchone()
        conn.close()
        return row is not None

    resultado("admin / 123456  (correto)",    login("admin", "123456"))
    resultado("admin / errada  (deve falhar)", not login("admin", "errada"))
    resultado("joao  / senha123 (correto)",   login("joao", "senha123"))

    secao("Ataque — dicionário MD5 (attack_tests.py)")
    conn = sqlite3.connect("users.db")
    rows = conn.execute("SELECT username, password FROM usuarios").fetchall()
    conn.close()
    for username, hash_alvo in rows:
        inicio = time.time()
        encontrada = ataque_dicionario_md5(hash_alvo)
        duracao = (time.time() - inicio) * 1000
        if encontrada:
            erro(f"'{username}'  hash={hash_alvo}  →  senha='{encontrada}'  ({duracao:.2f}ms)")
        else:
            ok(f"'{username}'  hash={hash_alvo}  →  não encontrada")

    secao("Ataque — rainbow table")
    hash_conhecido = hashlib.md5("123456".encode()).hexdigest()
    info(f"hash alvo : {hash_conhecido}")
    aviso(f"resultado : '123456'  (lookup instantâneo em tabela pública)")

    pausar()

# ─────────────────────────────────────────
#  MÉTODO 3 — SHA-256 + Salt
# ─────────────────────────────────────────

def testar_salt():
    limpar_terminal()
    linha("═")
    print("  MÉTODO 3: SHA-256 + Salt  —  auth_salt.py")
    linha("═")

    secao("Banco de dados")
    criar_banco()
    ok("users.db criado")

    def gerar_salt(): return os.urandom(16).hex()
    def h(p, s): return hashlib.sha256((p + s).encode()).hexdigest()

    conn = sqlite3.connect("users.db")
    for user, pwd in [("admin", "123456"), ("joao", "senha123"), ("maria", "123456")]:
        salt = gerar_salt()
        conn.execute(
            "INSERT INTO usuarios (username, password, salt) VALUES (?, ?, ?)",
            (user, h(pwd, salt), salt)
        )
        ok(f"INSERT {user} / {pwd}  →  salt='{salt[:16]}...'")
    conn.commit()
    conn.close()

    secao("Conteúdo do banco")
    conn = sqlite3.connect("users.db")
    rows = conn.execute("SELECT username, password, salt FROM usuarios").fetchall()
    conn.close()
    info(f"{'USER':<8} {'HASH (32 chars)':<34} {'SALT (16 chars)'}")
    linha("·")
    for r in rows:
        info(f"{r[0]:<8} {r[1][:32]}  {r[2][:16]}...")

    secao("Login")
    def login(u, p):
        conn = sqlite3.connect("users.db")
        row = conn.execute(
            "SELECT password, salt FROM usuarios WHERE username=?", (u,)
        ).fetchone()
        conn.close()
        if row:
            return h(p, row[1]) == row[0]
        return False

    resultado("admin / 123456  (correto)",     login("admin", "123456"))
    resultado("admin / errada  (deve falhar)",  not login("admin", "errada"))
    resultado("joao  / senha123 (correto)",     login("joao", "senha123"))
    resultado("maria / 123456  (correto)",      login("maria", "123456"))

    secao("Ataque 1 — dicionário sem salt")
    conn = sqlite3.connect("users.db")
    rows = conn.execute("SELECT username, password FROM usuarios").fetchall()
    conn.close()
    for username, hash_alvo in rows:
        encontrada = ataque_dicionario_sha256_sem_salt(hash_alvo)
        if encontrada:
            erro(f"'{username}'  →  senha='{encontrada}'")
        else:
            ok(f"'{username}'  →  não encontrada (salt invalida o hash)")

    secao("Ataque 2 — dicionário com salt (dump do banco)")
    conn = sqlite3.connect("users.db")
    rows = conn.execute("SELECT username, password, salt FROM usuarios").fetchall()
    conn.close()
    for username, hash_alvo, salt in rows:
        inicio = time.time()
        encontrada = ataque_dicionario_sha256_com_salt(hash_alvo, salt)
        duracao = (time.time() - inicio) * 1000
        if encontrada:
            aviso(f"'{username}'  salt={salt[:16]}...  →  senha='{encontrada}'  ({duracao:.2f}ms)")
        else:
            ok(f"'{username}'  salt={salt[:16]}...  →  não encontrada")

    pausar()

# ─────────────────────────────────────────
#  MÉTODO 4 — bcrypt
# ─────────────────────────────────────────

def testar_bcrypt():
    limpar_terminal()
    linha("═")
    print("  MÉTODO 4: bcrypt  —  auth_bcrypt.py")
    linha("═")

    try:
        import bcrypt
    except ImportError:
        erro("bcrypt não instalado — execute: pip install bcrypt")
        pausar()
        return

    secao("Banco de dados")
    criar_banco()
    ok("users.db criado")

    conn = sqlite3.connect("users.db")
    for user, pwd in [("admin", "123456"), ("joao", "senha123"), ("maria", "123456")]:
        senha_hash = bcrypt.hashpw(pwd.encode(), bcrypt.gensalt(rounds=10))
        conn.execute(
            "INSERT INTO usuarios (username, password) VALUES (?, ?)",
            (user, senha_hash)
        )
        ok(f"INSERT {user} / {pwd}  →  {senha_hash.decode()}")
    conn.commit()
    conn.close()

    secao("Conteúdo do banco")
    conn = sqlite3.connect("users.db")
    rows = conn.execute("SELECT username, password FROM usuarios").fetchall()
    conn.close()
    info(f"{'USER':<8} HASH bcrypt completo")
    linha("·")
    for r in rows:
        info(f"{r[0]:<8} {r[1].decode()}")

    secao("Fator de custo — tempo por hash")
    for rounds in [4, 8, 10]:
        inicio = time.time()
        bcrypt.hashpw(b"teste", bcrypt.gensalt(rounds=rounds))
        duracao = time.time() - inicio
        info(f"rounds={rounds:2d}  →  {duracao:.3f}s  (~{int(1/duracao):,} hashes/s)")

    secao("Login")
    def login(u, p):
        conn = sqlite3.connect("users.db")
        row = conn.execute(
            "SELECT password FROM usuarios WHERE username=?", (u,)
        ).fetchone()
        conn.close()
        if row:
            return bcrypt.checkpw(p.encode(), row[0])
        return False

    resultado("admin / 123456  (correto)",     login("admin", "123456"))
    resultado("admin / errada  (deve falhar)",  not login("admin", "errada"))
    resultado("joao  / senha123 (correto)",     login("joao", "senha123"))
    resultado("maria / 123456  (correto)",      login("maria", "123456"))

    secao("Ataque — dicionário contra bcrypt")
    conn = sqlite3.connect("users.db")
    row = conn.execute(
        "SELECT password FROM usuarios WHERE username='admin'"
    ).fetchone()
    conn.close()
    hash_alvo = row[0]

    for candidata in ["password", "admin", "123456"]:
        inicio = time.time()
        acertou = bcrypt.checkpw(candidata.encode(), hash_alvo)
        duracao = time.time() - inicio
        if acertou:
            aviso(f"'{candidata}'  →  ACERTOU  ({duracao:.3f}s)")
        else:
            ok(f"'{candidata}'  →  errou    ({duracao:.3f}s)")

    total = len(DICIONARIO) * (time.time() - time.time() + 0.1)
    info(f"dicionário completo ({len(DICIONARIO)} entradas) a ~0.1s/hash  →  ~{len(DICIONARIO)*0.1:.1f}s")

    pausar()

# ─────────────────────────────────────────
#  Menu principal
# ─────────────────────────────────────────

OPCOES = {
    "1": ("Texto puro    (auth_plain.py)",  testar_plain),
    "2": ("Hash MD5      (auth_md5.py)",    testar_md5),
    "3": ("SHA-256+Salt  (auth_salt.py)",   testar_salt),
    "4": ("bcrypt        (auth_bcrypt.py)", testar_bcrypt),
    "0": ("Sair", None),
}

def menu():
    while True:
        limpar_terminal()
        linha("═")
        print("  Testador de métodos de autenticação")
        linha("═")
        print()
        print("  Escolha o método a testar:")
        print()
        for chave, (descricao, _) in OPCOES.items():
            print(f"  [{chave}]  {descricao}")
        print()

        escolha = input("  >> ").strip()

        if escolha not in OPCOES:
            continue

        if escolha == "0":
            limpar_terminal()
            print("  Até logo.")
            print()
            return

        _, funcao = OPCOES[escolha]
        try:
            funcao()
        except Exception as e:
            erro(f"Erro durante o teste: {e}")
            pausar()

if __name__ == "__main__":
    menu()
