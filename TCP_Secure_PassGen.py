import socket
import ssl
import threading
import secrets
import string
import sys
import os
import json
import base64
import datetime
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, scrolledtext

# 加密與憑證相關套件 (執行前請先安裝: pip install cryptography)
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.fernet import Fernet, InvalidToken

DEFAULT_HOST = '0.0.0.0'
DEFAULT_SERVER_IP = '127.0.0.1'
PORT = 8888
CERT_FILE = 'server.crt'
KEY_FILE = 'server.key'
VAULT_FILE = 'vault.dat'


# ================= 🔒 TLS 憑證自動生成 =================
def ensure_self_signed_cert() -> str:
    """若無憑證檔案，自動生成 TLS 自簽憑證與私鑰"""
    if os.path.exists(CERT_FILE) and os.path.exists(KEY_FILE):
        return "已載入現有 TLS 憑證 (server.crt / server.key)"

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "TW"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "TCP_PassGen_Project"),
        x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
    ])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.datetime.now(datetime.timezone.utc))
        .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=365))
        .sign(key, hashes.SHA256())
    )

    with open(KEY_FILE, "wb") as f:
        f.write(key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        ))
    with open(CERT_FILE, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    return "已自動生成全新 RSA-2048 自簽憑證 (server.crt / server.key)"


def get_local_lan_ip() -> str:
    """取得本機區網 IP，方便顯示在伺服器監控面板上供組員連線"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# ================= 💾 本地加密密碼本模組 =================
class LocalVault:
    def __init__(self, master_password: str, filepath: str = VAULT_FILE):
        self.filepath = filepath
        self.salt = b'TCP_PassGen_Static_Salt_2026'
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=self.salt,
            iterations=100_000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(master_password.encode('utf-8')))
        self.fernet = Fernet(key)

    def load_entries(self) -> list:
        if not os.path.exists(self.filepath):
            return []
        with open(self.filepath, 'rb') as f:
            encrypted_data = f.read()
        if not encrypted_data:
            return []
        decrypted_data = self.fernet.decrypt(encrypted_data)
        return json.loads(decrypted_data.decode('utf-8'))

    def save_entry(self, note: str, password: str):
        entries = self.load_entries()
        entries.append({
            "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "note": note,
            "password": password
        })
        raw_bytes = json.dumps(entries, ensure_ascii=False).encode('utf-8')
        encrypted_data = self.fernet.encrypt(raw_bytes)
        with open(self.filepath, 'wb') as f:
            f.write(encrypted_data)


# ================= 🖥️ TLS 伺服器監控視窗 (GUI) =================
class ServerMonitorGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("🛡️ TLS 安全聊天室暨密碼生成器 - 伺服器監控台")
        self.root.geometry("680x500")
        self.root.resizable(False, False)

        self.clients = {}
        self.clients_lock = threading.Lock()
        self.running = False
        self.raw_server = None

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_ui(self):
        info_frame = ttk.LabelFrame(self.root, text="1. 伺服器狀態與連線資訊", padding=10)
        info_frame.pack(fill="x", padx=10, pady=5)

        lan_ip = get_local_lan_ip()
        self.status_var = tk.StringVar(value="狀態：已停止")
        self.count_var = tk.StringVar(value="線上人數：0 人")

        ttk.Label(info_frame, textvariable=self.status_var, font=("Microsoft JhengHei", 10, "bold")).grid(row=0, column=0, sticky="w", padx=5)
        ttk.Label(info_frame, text=f"區網 IP (供組員輸入): {lan_ip}  |  Port: {PORT}", foreground="#0052cc").grid(row=0, column=1, padx=15)
        ttk.Label(info_frame, textvariable=self.count_var, font=("Microsoft JhengHei", 10, "bold"), foreground="#008000").grid(row=0, column=2, padx=10)

        btn_frame = ttk.Frame(info_frame)
        btn_frame.grid(row=1, column=0, columnspan=3, sticky="w", pady=(8, 0))

        self.start_btn = ttk.Button(btn_frame, text="▶ 啟動 TLS 伺服器", command=self.start_server)
        self.start_btn.pack(side="left", padx=5)

        self.stop_btn = ttk.Button(btn_frame, text="⏹ 停止伺服器", command=self.stop_server, state="disabled")
        self.stop_btn.pack(side="left", padx=5)

        user_frame = ttk.LabelFrame(self.root, text="2. 目前線上 TLS 加密連線清單", padding=10)
        user_frame.pack(fill="x", padx=10, pady=5)

        cols = ("nickname", "ip", "cipher")
        self.user_tree = ttk.Treeview(user_frame, columns=cols, show="headings", height=5)
        self.user_tree.heading("nickname", text="使用者暱稱")
        self.user_tree.heading("ip", text="來源 IP 與埠號")
        self.user_tree.heading("cipher", text="TLS 加密協定")
        self.user_tree.column("nickname", width=180)
        self.user_tree.column("ip", width=220)
        self.user_tree.column("cipher", width=230)
        self.user_tree.pack(fill="x")

        log_frame = ttk.LabelFrame(self.root, text="3. 伺服器即時事件日誌 (隱藏密碼內容以保安全)", padding=10)
        log_frame.pack(fill="both", expand=True, padx=10, pady=5)

        self.log_area = scrolledtext.ScrolledText(log_frame, height=10, state="disabled", font=("Consolas", 9))
        self.log_area.pack(fill="both", expand=True)

    def log(self, text: str):
        now = datetime.datetime.now().strftime("%H:%M:%S")

        def _append():
            self.log_area.config(state="normal")
            self.log_area.insert(tk.END, f"[{now}] {text}\n")
            self.log_area.see(tk.END)
            self.log_area.config(state="disabled")

        self.root.after(0, _append)

    def refresh_user_list(self):
        def _update():
            for row in self.user_tree.get_children():
                self.user_tree.delete(row)
            with self.clients_lock:
                self.count_var.set(f"線上人數：{len(self.clients)} 人")
                for info in self.clients.values():
                    self.user_tree.insert("", tk.END, values=(info["nickname"], info["addr"], info["cipher"]))

        self.root.after(0, _update)

    def generate_password(self, length: int, mode: str) -> str:
        if mode == 'NUM':
            alphabet = string.digits
        elif mode == 'ALPHA':
            alphabet = string.ascii_letters + string.digits
        elif mode == 'ALL':
            alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
        else:
            raise ValueError("模式錯誤，請使用 NUM、ALPHA 或 ALL")
        return ''.join(secrets.choice(alphabet) for _ in range(length))

    def broadcast(self, message: str, exclude_conn=None):
        with self.clients_lock:
            for conn in list(self.clients.keys()):
                if conn != exclude_conn:
                    try:
                        conn.sendall((message + '\n').encode('utf-8'))
                    except Exception:
                        conn.close()
                        del self.clients[conn]
        self.refresh_user_list()

    def start_server(self):
        if self.running:
            return
        try:
            cert_msg = ensure_self_signed_cert()
            self.log(cert_msg)

            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(certfile=CERT_FILE, keyfile=KEY_FILE)

            self.raw_server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.raw_server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.raw_server.bind((DEFAULT_HOST, PORT))
            self.raw_server.listen(10)

            self.running = True
            self.status_var.set("狀態：🟢 TLS 加密運行中")
            self.start_btn.config(state="disabled")
            self.stop_btn.config(state="normal")
            self.log(f"伺服器已啟動，監聽 {DEFAULT_HOST}:{PORT} ...")

            threading.Thread(target=self._accept_loop, args=(context,), daemon=True).start()
        except Exception as e:
            messagebox.showerror("啟動失敗", f"無法啟動伺服器：{e}")

    def _accept_loop(self, context: ssl.SSLContext):
        while self.running:
            try:
                client_sock, addr = self.raw_server.accept()
                try:
                    ssl_conn = context.wrap_socket(client_sock, server_side=True)
                    threading.Thread(target=self._handle_client, args=(ssl_conn, addr), daemon=True).start()
                except ssl.SSLError as e:
                    self.log(f"[SSL 握手失敗] {addr}: {e}")
                    client_sock.close()
            except Exception:
                break

    def _handle_client(self, ssl_conn: ssl.SSLSocket, addr: tuple):
        nickname = ""
        addr_str = f"{addr[0]}:{addr[1]}"
        try:
            nickname = ssl_conn.recv(1024).decode('utf-8').strip()
            if not nickname:
                nickname = f"訪客_{addr[1]}"

            cipher_info = ssl_conn.cipher()
            cipher_str = f"{cipher_info[1]} ({cipher_info[0]})" if cipher_info else "TLS Encrypted"

            with self.clients_lock:
                self.clients[ssl_conn] = {
                    "nickname": nickname,
                    "addr": addr_str,
                    "cipher": cipher_str
                }

            self.refresh_user_list()
            self.log(f"[加入] {nickname} ({addr_str}) 建立安全連線 [{cipher_str}]")
            ssl_conn.sendall(f"[系統] 🔒 已建立 TLS 加密連線！歡迎 {nickname}。\n".encode('utf-8'))
            self.broadcast(f"[系統公告] {nickname} 加入了聊天室！", exclude_conn=ssl_conn)

            while self.running:
                data = ssl_conn.recv(1024).decode('utf-8').strip()
                if not data or data.upper() == '/QUIT':
                    break

                if data.upper().startswith('/GEN'):
                    parts = data.split()
                    if len(parts) != 3:
                        ssl_conn.sendall("[系統] 指令格式錯誤\n".encode('utf-8'))
                        continue
                    try:
                        length = int(parts[1])
                        mode = parts[2].upper()
                        if not (8 <= length <= 64):
                            ssl_conn.sendall("[系統] 長度需介於 8~64\n".encode('utf-8'))
                            continue
                        pwd = self.generate_password(length, mode)
                        ssl_conn.sendall(f"PWD_RESULT:{pwd}\n".encode('utf-8'))
                        self.log(f"[密碼生成] 已為 {nickname} 生成 {length} 碼 ({mode}) 密碼並加密回傳")
                    except ValueError as e:
                        ssl_conn.sendall(f"[系統] 錯誤: {e}\n".encode('utf-8'))

                elif data.upper() == '/USERS':
                    with self.clients_lock:
                        user_list = ", ".join(info["nickname"] for info in self.clients.values())
                    ssl_conn.sendall(f"[系統] 目前線上成員 ({len(self.clients)}人): {user_list}\n".encode('utf-8'))

                else:
                    self.log(f"[廣播訊息] {nickname}: {data}")
                    self.broadcast(f"[{nickname}] {data}", exclude_conn=ssl_conn)

        except Exception:
            pass
        finally:
            with self.clients_lock:
                if ssl_conn in self.clients:
                    del self.clients[ssl_conn]
            ssl_conn.close()
            self.refresh_user_list()
            if nickname:
                self.log(f"[離開] {nickname} ({addr_str}) 斷開連線")
                self.broadcast(f"[系統公告] {nickname} 離開了聊天室。")

    def stop_server(self):
        self.running = False
        with self.clients_lock:
            for conn in list(self.clients.keys()):
                try:
                    conn.close()
                except Exception:
                    pass
            self.clients.clear()
        if self.raw_server:
            try:
                self.raw_server.close()
            except Exception:
                pass
        self.refresh_user_list()
        self.status_var.set("狀態：🔴 已停止")
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.log("伺服器已停止服務。")

    def on_close(self):
        self.stop_server()
        self.root.destroy()


# ================= 🖥️ Tkinter 客戶端 GUI =================
class ChatPassGenGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("🔒 TLS 加密聊天室暨安全密碼生成器 - 客戶端")
        self.root.geometry("680x560")
        self.root.resizable(False, False)

        self.ssl_sock = None
        self.connected = False
        self.vault = None

        self._build_ui()

    def _build_ui(self):
        conn_frame = ttk.LabelFrame(self.root, text="1. TLS 安全連線設定", padding=10)
        conn_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(conn_frame, text="伺服器 IP:").grid(row=0, column=0, padx=5)
        self.ip_entry = ttk.Entry(conn_frame, width=16)
        self.ip_entry.insert(0, DEFAULT_SERVER_IP)
        self.ip_entry.grid(row=0, column=1, padx=5)

        ttk.Label(conn_frame, text="暱稱:").grid(row=0, column=2, padx=5)
        self.nick_entry = ttk.Entry(conn_frame, width=14)
        self.nick_entry.insert(0, f"User_{secrets.randbelow(900)+100}")
        self.nick_entry.grid(row=0, column=3, padx=5)

        self.conn_btn = ttk.Button(conn_frame, text="連線至伺服器", command=self.toggle_connection)
        self.conn_btn.grid(row=0, column=4, padx=10)

        self.users_btn = ttk.Button(conn_frame, text="線上名單", command=self.request_users, state="disabled")
        self.users_btn.grid(row=0, column=5, padx=5)

        chat_frame = ttk.LabelFrame(self.root, text="2. 即時聊天室 (TLS 加密傳輸中)", padding=10)
        chat_frame.pack(fill="both", expand=True, padx=10, pady=5)

        self.chat_area = scrolledtext.ScrolledText(chat_frame, height=12, state="disabled", font=("Microsoft JhengHei", 10))
        self.chat_area.pack(fill="both", expand=True)

        input_frame = ttk.Frame(chat_frame)
        input_frame.pack(fill="x", pady=(5, 0))

        self.msg_entry = ttk.Entry(input_frame)
        self.msg_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.msg_entry.bind("<Return>", lambda e: self.send_chat())

        self.send_btn = ttk.Button(input_frame, text="發送訊息", command=self.send_chat, state="disabled")
        self.send_btn.pack(side="right")

        pwd_frame = ttk.LabelFrame(self.root, text="3. 遠端安全密碼生成 & 本地 AES 加密密碼本", padding=10)
        pwd_frame.pack(fill="x", padx=10, pady=5)

        opt_row = ttk.Frame(pwd_frame)
        opt_row.pack(fill="x", pady=2)

        ttk.Label(opt_row, text="密碼長度 (8~64):").pack(side="left")
        self.len_spin = ttk.Spinbox(opt_row, from_=8, to=64, width=5)
        self.len_spin.set(16)
        self.len_spin.pack(side="left", padx=5)

        ttk.Label(opt_row, text="字元模式:").pack(side="left", padx=(10, 0))
        self.mode_combo = ttk.Combobox(opt_row, values=["ALL (英數+符號)", "ALPHA (英數字)", "NUM (純數字)"], state="readonly", width=16)
        self.mode_combo.current(0)
        self.mode_combo.pack(side="left", padx=5)

        self.gen_btn = ttk.Button(opt_row, text="⚡ 請求生成密碼", command=self.request_password, state="disabled")
        self.gen_btn.pack(side="left", padx=10)

        res_row = ttk.Frame(pwd_frame)
        res_row.pack(fill="x", pady=(8, 2))

        ttk.Label(res_row, text="生成結果:").pack(side="left")
        self.pwd_var = tk.StringVar()
        self.pwd_entry = ttk.Entry(res_row, textvariable=self.pwd_var, width=28, font=("Consolas", 11, "bold"))
        self.pwd_entry.pack(side="left", padx=5)

        ttk.Button(res_row, text="📋 一鍵複製密碼", command=self.copy_password).pack(side="left", padx=3)
        ttk.Button(res_row, text="💾 加密存入密碼本", command=self.save_to_vault).pack(side="left", padx=3)
        ttk.Button(res_row, text="🔐 開啟密碼本", command=self.open_vault_window).pack(side="left", padx=3)

    def append_chat(self, text: str):
        self.chat_area.config(state="normal")
        self.chat_area.insert(tk.END, text + "\n")
        self.chat_area.see(tk.END)
        self.chat_area.config(state="disabled")

    def toggle_connection(self):
        if not self.connected:
            ip = self.ip_entry.get().strip() or DEFAULT_SERVER_IP
            nick = self.nick_entry.get().strip() or "訪客"
            try:
                context = ssl.create_default_context()
                context.check_hostname = False
                context.verify_mode = ssl.CERT_NONE

                raw_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                raw_sock.settimeout(5.0)
                self.ssl_sock = context.wrap_socket(raw_sock, server_hostname=ip)
                self.ssl_sock.connect((ip, PORT))
                self.ssl_sock.settimeout(None)

                self.ssl_sock.sendall((nick + "\n").encode('utf-8'))
                self.connected = True

                self.conn_btn.config(text="斷開連線")
                self.send_btn.config(state="normal")
                self.gen_btn.config(state="normal")
                self.users_btn.config(state="normal")
                self.ip_entry.config(state="disabled")
                self.nick_entry.config(state="disabled")

                threading.Thread(target=self.receive_loop, daemon=True).start()
            except Exception as e:
                messagebox.showerror("連線失敗", f"無法建立 TLS 連線至 {ip}:{PORT}\n錯誤: {e}")
        else:
            self.disconnect()

    def disconnect(self):
        self.connected = False
        if self.ssl_sock:
            try:
                self.ssl_sock.sendall(b"/QUIT\n")
                self.ssl_sock.close()
            except Exception:
                pass
        self.conn_btn.config(text="連線至伺服器")
        self.send_btn.config(state="disabled")
        self.gen_btn.config(state="disabled")
        self.users_btn.config(state="disabled")
        self.ip_entry.config(state="normal")
        self.nick_entry.config(state="normal")
        self.append_chat("[系統] 已中斷連線。")

    def receive_loop(self):
        while self.connected:
            try:
                data = self.ssl_sock.recv(1024).decode('utf-8')
                if not data:
                    break
                for line in data.strip().split('\n'):
                    if line.startswith("PWD_RESULT:"):
                        pwd = line.split(":", 1)[1]
                        self.root.after(0, lambda p=pwd: self.pwd_var.set(p))
                        self.root.after(0, lambda: self.append_chat("[密碼助手] 🔒 已透過 TLS 加密通道接收新密碼！"))
                    else:
                        self.root.after(0, lambda l=line: self.append_chat(l))
            except Exception:
                break
        if self.connected:
            self.root.after(0, self.disconnect)

    def send_chat(self):
        msg = self.msg_entry.get().strip()
        if msg and self.connected:
            self.ssl_sock.sendall((msg + "\n").encode('utf-8'))
            self.append_chat(f"[我] {msg}")
            self.msg_entry.delete(0, tk.END)

    def request_users(self):
        if self.connected:
            self.ssl_sock.sendall(b"/USERS\n")

    def request_password(self):
        if self.connected:
            length = self.len_spin.get()
            mode = self.mode_combo.get().split()[0]
            self.ssl_sock.sendall(f"/GEN {length} {mode}\n".encode('utf-8'))

    def copy_password(self):
        pwd = self.pwd_var.get()
        if not pwd:
            messagebox.showwarning("提示", "目前沒有可複製的密碼！")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(pwd)
        messagebox.showinfo("複製成功", "密碼已複製到剪貼簿！")

    def _unlock_vault(self) -> bool:
        if self.vault:
            return True
        master_pwd = simpledialog.askstring("解鎖加密密碼本", "請輸入本地密碼本「主密碼 (Master Password)」：", show="*")
        if not master_pwd:
            return False
        temp_vault = LocalVault(master_pwd)
        try:
            temp_vault.load_entries()
            self.vault = temp_vault
            return True
        except InvalidToken:
            messagebox.showerror("密碼錯誤", "主密碼錯誤，無法解密 vault.dat！")
            return False

    def save_to_vault(self):
        pwd = self.pwd_var.get()
        if not pwd:
            messagebox.showwarning("提示", "請先生成密碼再儲存！")
            return
        if not self._unlock_vault():
            return
        note = simpledialog.askstring("密碼用途備註", "請輸入此密碼的用途（例如：Gmail、學校系統）：")
        if note is None:
            return
        self.vault.save_entry(note or "未命名用途", pwd)
        messagebox.showinfo("儲存成功", f"密碼已使用 AES 加密並寫入本地 {VAULT_FILE}！")

    def open_vault_window(self):
        if not self._unlock_vault():
            return
        entries = self.vault.load_entries()

        win = tk.Toplevel(self.root)
        win.title("🔐 本地加密密碼本 (vault.dat)")
        win.geometry("520x320")

        cols = ("time", "note", "password")
        tree = ttk.Treeview(win, columns=cols, show="headings", height=10)
        tree.heading("time", text="建立時間")
        tree.heading("note", text="用途備註")
        tree.heading("password", text="解密後密碼")
        tree.column("time", width=140)
        tree.column("note", width=150)
        tree.column("password", width=190)
        tree.pack(fill="both", expand=True, padx=10, pady=10)

        for item in entries:
            tree.insert("", tk.END, values=(item["time"], item["note"], item["password"]))

        def copy_selected():
            selected = tree.selection()
            if not selected:
                return
            pwd_val = tree.item(selected[0])["values"][2]
            self.root.clipboard_clear()
            self.root.clipboard_append(str(pwd_val))
            messagebox.showinfo("複製成功", "已複製選取的歷史密碼！", parent=win)

        ttk.Button(win, text="📋 複製選取的密碼", command=copy_selected).pack(pady=(0, 10))


# ================= 主程式啟動器 =================
def launch_launcher():
    launcher = tk.Tk()
    launcher.title("啟動模式選擇")
    launcher.geometry("340x160")
    launcher.resizable(False, False)

    ttk.Label(launcher, text="TCP 聊天室暨密碼生成器 (全圖形介面版)", font=("Microsoft JhengHei", 10, "bold")).pack(pady=15)

    def start_srv():
        launcher.destroy()
        root = tk.Tk()
        app = ServerMonitorGUI(root)
        app.start_server()
        root.mainloop()

    def start_cli():
        launcher.destroy()
        root = tk.Tk()
        ChatPassGenGUI(root)
        root.mainloop()

    ttk.Button(launcher, text="1. 啟動伺服器監控台 (Server GUI)", width=34, command=start_srv).pack(pady=5)
    ttk.Button(launcher, text="2. 啟動客戶端視窗 (Client GUI)", width=34, command=start_cli).pack(pady=5)
    launcher.mainloop()


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1].lower() == 'server':
        root = tk.Tk()
        app = ServerMonitorGUI(root)
        app.start_server()
        root.mainloop()
    elif len(sys.argv) >= 2 and sys.argv[1].lower() == 'client':
        root = tk.Tk()
        ChatPassGenGUI(root)
        root.mainloop()
    else:
        launch_launcher()
