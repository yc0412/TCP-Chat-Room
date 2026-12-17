import socket
import threading

DEFAULT_HOST = "127.0.0.1"
SERVER_HOST = "0.0.0.0"
PORT = 8888

# ================= Server 端邏輯 =================
clients = {}
clients_lock = threading.Lock()


def broadcast(message, sender=None):
    with clients_lock:
        current_clients = list(clients.keys())

    for client in current_clients:
        if client != sender:
            try:
                client.sendall(message.encode("utf-8"))
            except OSError:
                remove_client(client)


def remove_client(client):
    with clients_lock:
        nickname = clients.pop(client, None)

    try:
        client.close()
    except OSError:
        pass

    if nickname:
        print(f"{nickname} 已離開聊天室")
        broadcast(f"[系統] {nickname} 已離開聊天室")


def handle_client(client, address):
    nickname = None
    try:
        nickname = client.recv(1024).decode("utf-8").strip()
        if not nickname:
            return

        with clients_lock:
            clients[client] = nickname

        print(f"{nickname} 已連線：{address}")
        broadcast(f"[系統] {nickname} 加入聊天室！", client)

        while True:
            message = client.recv(4096)
            if not message:
                break

            message = message.decode("utf-8").strip()
            if message == "/quit":
                break

            if message:
                full_message = f"{nickname}: {message}"
                print(full_message)
                broadcast(full_message, client)

    except (ConnectionError, OSError):
        pass
    finally:
        remove_client(client)


def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        server.bind((SERVER_HOST, PORT))
        server.listen()
    except OSError as e:
        print(f"Server 啟動失敗（可能 Port {PORT} 已被佔用）：{e}")
        input("按 Enter 鍵關閉視窗...")
        return

    print("================================")
    print("TCP 多人聊天室 Server 已啟動")
    print(f"監聽位置：{SERVER_HOST}:{PORT}")
    print("提示：若你也要一起聊天，請再雙擊開啟一次本程式並選擇 [2] 加入")
    print("按 Ctrl+C 可關閉 Server")
    print("================================")

    try:
        while True:
            client, address = server.accept()
            thread = threading.Thread(
                target=handle_client,
                args=(client, address),
                daemon=True
            )
            thread.start()

    except KeyboardInterrupt:
        print("\nServer 正在關閉...")

    finally:
        with clients_lock:
            current_clients = list(clients.keys())

        for client in current_clients:
            try:
                client.sendall("[系統] Server 即將關閉".encode("utf-8"))
            except OSError:
                pass
            remove_client(client)

        server.close()
        input("Server 已關閉，按 Enter 鍵離開...")


# ================= Client 端邏輯 =================
def receive_messages(client):
    while True:
        try:
            message = client.recv(4096)
            if not message:
                print("\n[系統] 已與 Server 中斷連線")
                break

            print("\n" + message.decode("utf-8"))
            print("請輸入訊息：", end="", flush=True)

        except OSError:
            break


def start_client():
    host_input = input(f"請輸入 Server IP (直接按 Enter 預設為 {DEFAULT_HOST})：").strip()
    host = host_input if host_input else DEFAULT_HOST

    nickname = input("請輸入你的暱稱：").strip()
    if not nickname:
        print("暱稱不可為空！")
        input("按 Enter 鍵結束...")
        return

    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        print(f"正在連線至 {host}:{PORT} ...")
        client.connect((host, PORT))
        client.sendall(nickname.encode("utf-8"))

        print("成功連線聊天室！")
        print("輸入 /quit 可以離開聊天室")
        print("--------------------------------")

        receive_thread = threading.Thread(
            target=receive_messages,
            args=(client,),
            daemon=True
        )
        receive_thread.start()

        while True:
            message = input("請輸入訊息：")
            client.sendall(message.encode("utf-8"))

            if message.strip() == "/quit":
                break

    except ConnectionRefusedError:
        print("連線失敗！請確認 Server 是否已啟動，或 IP 是否輸入正確。")
    except socket.gaierror:
        print("連線失敗！輸入的 IP 格式不正確。")
    except OSError as error:
        print(f"連線錯誤：{error}")
    finally:
        client.close()
        print("已離開聊天室")
        input("按 Enter 鍵關閉視窗...")


# ================= 主選單 =================
def main():
    print("================================")
    print("      Python TCP 多人聊天室      ")
    print("================================")
    print("1. 建立聊天室 (啟動 Server)")
    print("2. 加入聊天室 (啟動 Client)")
    print("================================")

    choice = input("請選擇模式 (輸入 1 或 2)：").strip()
    print()

    if choice == "1":
        start_server()
    elif choice == "2":
        start_client()
    else:
        print("輸入無效，請輸入 1 或 2。")
        input("按 Enter 鍵關閉視窗...")


if __name__ == "__main__":
    main()

