import socket
import threading
import secrets
import string
import sys

DEFAULT_HOST = '0.0.0.0'
DEFAULT_SERVER_IP = '127.0.0.1'
PORT = 8888

# ================= 伺服器端邏輯 =================
clients = {}
clients_lock = threading.Lock()

def generate_password(length: int, mode: str) -> str:
    """使用 secrets 模組生成高強度密碼"""
    if mode == 'NUM':
        alphabet = string.digits
    elif mode == 'ALPHA':
        alphabet = string.ascii_letters + string.digits
    elif mode == 'ALL':
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
    else:
        raise ValueError("模式錯誤，請使用 NUM、ALPHA 或 ALL")
    return ''.join(secrets.choice(alphabet) for _ in range(length))

def broadcast(message: str, exclude_conn: socket.socket = None):
    """將訊息廣播給所有線上使用者（可排除特定連線）"""
    with clients_lock:
        for conn in list(clients.keys()):
            if conn != exclude_conn:
                try:
                    conn.sendall((message + '\n').encode('utf-8'))
                except Exception:
                    conn.close()
                    del clients[conn]

def handle_client(conn: socket.socket, addr: tuple):
    """處理單一客戶端的連線、聊天廣播與密碼指令"""
    nickname = ""
    try:
        conn.sendall("請輸入您的聊天室暱稱: ".encode('utf-8'))
        nickname = conn.recv(1024).decode('utf-8').strip()
        if not nickname:
            nickname = f"訪客_{addr[1]}"

        with clients_lock:
            clients[conn] = nickname

        print(f"[加入] {nickname} ({addr}) 進入聊天室，目前人數: {len(clients)}")
        conn.sendall(f"[系統] 歡迎 {nickname}！直接輸入文字即可聊天，輸入 /gen <長度> <模式> 生成密碼。\n".encode('utf-8'))
        broadcast(f"[系統公告] {nickname} 加入了聊天室！", exclude_conn=conn)

        while True:
            data = conn.recv(1024).decode('utf-8').strip()
            if not data:
                break

            if data.upper() == '/QUIT':
                conn.sendall("BYE\n".encode('utf-8'))
                break

            elif data.upper().startswith('/GEN'):
                parts = data.split()
                if len(parts) != 3:
                    conn.sendall("[密碼助手] 格式錯誤！請輸入: /gen <長度> <NUM|ALPHA|ALL>\n".encode('utf-8'))
                    continue
                try:
                    length = int(parts[1])
                    mode = parts[2].upper()
                    if length < 8 or length > 64:
                        conn.sendall("[密碼助手] 密碼長度必須介於 8 到 64 之間。\n".encode('utf-8'))
                        continue

                    pwd = generate_password(length, mode)
                    conn.sendall(f"[密碼助手 (僅您可見)] 生成成功: {pwd}\n".encode('utf-8'))
                except ValueError as e:
                    conn.sendall(f"[密碼助手] 錯誤: {e}\n".encode('utf-8'))

            elif data.upper() == '/USERS':
                with clients_lock:
                    user_list = ", ".join(clients.values())
                conn.sendall(f"[系統] 目前線上成員 ({len(clients)}人): {user_list}\n".encode('utf-8'))

            else:
                print(f"[聊天] {nickname}: {data}")
                broadcast(f"[{nickname}] {data}", exclude_conn=conn)

    except ConnectionResetError:
        pass
    finally:
        with clients_lock:
            if conn in clients:
                del clients[conn]
        conn.close()
        if nickname:
            print(f"[離開] {nickname} ({addr}) 離開聊天室，目前人數: {len(clients)}")
            broadcast(f"[系統公告] {nickname} 離開了聊天室。")

def run_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((DEFAULT_HOST, PORT))
    server.listen(10)
    print(f"[伺服器啟動] TCP 聊天室暨密碼生成器已於 {DEFAULT_HOST}:{PORT} 運行中...")

    try:
        while True:
            conn, addr = server.accept()
            thread = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            thread.start()
    except KeyboardInterrupt:
        print("\n[伺服器關閉] 正在停止服務...")
    finally:
        server.close()

# ================= 客戶端邏輯 =================
def receive_messages(client: socket.socket):
    """背景執行緒：持續接收伺服器廣播或系統回傳"""
    while True:
        try:
            message = client.recv(1024).decode('utf-8')
            if not message or message.strip() == 'BYE':
                print("\n[系統] 已與伺服器斷開連線。")
                break
            sys.stdout.write(f"\r{message.strip()}\n> ")
            sys.stdout.flush()
        except Exception:
            break

def run_client(server_ip: str):
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        print(f"正在嘗試連線至 {server_ip}:{PORT} ...")
        client.connect((server_ip, PORT))
    except Exception as e:
        print(f"無法連線至伺服器 ({server_ip}:{PORT})，錯誤原因: {e}")
        input("按 Enter 鍵結束程式...")  # 避免雙擊 .exe 時視窗瞬間閃退
        return

    prompt = client.recv(1024).decode('utf-8')
    nickname = input(prompt).strip()
    client.sendall((nickname + '\n').encode('utf-8'))

    print("=" * 55)
    print("指令說明：")
    print("  直接輸入文字        -> 廣播聊天訊息給所有人")
    print("  /gen <長度> <模式>  -> 私密生成密碼 (模式: NUM, ALPHA, ALL)")
    print("  /users              -> 查看目前線上成員")
    print("  /quit               -> 離開聊天室")
    print("=" * 55)

    recv_thread = threading.Thread(target=receive_messages, args=(client,), daemon=True)
    recv_thread.start()

    try:
        while True:
            msg = input("> ").strip()
            if not msg:
                continue
            client.sendall((msg + '\n').encode('utf-8'))
            if msg.upper() == '/QUIT':
                break
    except KeyboardInterrupt:
        client.sendall("/QUIT\n".encode('utf-8'))
    finally:
        client.close()

# ================= 主程式入口 =================
if __name__ == '__main__':
    if len(sys.argv) >= 2:
        role = sys.argv[1].lower()
        target_ip = sys.argv[2] if len(sys.argv) >= 3 else DEFAULT_SERVER_IP
    else:
        print("====================================")
        print("   TCP 聊天室暨遠端密碼生成器")
        print("====================================")
        print("1. 啟動伺服器 (Server)")
        print("2. 啟動客戶端 (Client)")
        choice = input("請輸入選項 (1 或 2): ").strip()
        
        if choice == '1':
            role = 'server'
            target_ip = DEFAULT_HOST
        else:
            role = 'client'
            ip_input = input(f"請輸入伺服器 IP (直接按 Enter 預設 {DEFAULT_SERVER_IP}): ").strip()
            target_ip = ip_input if ip_input else DEFAULT_SERVER_IP

    if role == 'server':
        run_server()
    elif role == 'client':
        run_client(target_ip)
    else:
        print("參數錯誤！用法: python app.py [server|client] [伺服器IP]")
