import socket
import threading

HOST = "0.0.0.0"
PORT = 8888

# 儲存所有連線中的使用者
clients = {}
clients_lock = threading.Lock()


# 廣播訊息給所有使用者
def broadcast(message, sender=None):
    with clients_lock:
        current_clients = list(clients.keys())

    for client in current_clients:
        if client != sender:
            try:
                client.sendall(message.encode("utf-8"))
            except OSError:
                remove_client(client)


# 移除使用者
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


# 處理每個 Client 的連線
def handle_client(client, address):
    nickname = None

    try:
        # 接收使用者暱稱
        nickname = client.recv(1024).decode("utf-8").strip()

        if not nickname:
            return

        with clients_lock:
            clients[client] = nickname

        print(f"{nickname} 已連線：{address}")

        broadcast(f"[系統] {nickname} 加入聊天室！", client)

        # 持續接收訊息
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


# 啟動 Server
def start_server():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    server.bind((HOST, PORT))
    server.listen()

    print("================================")
    print("TCP 多人聊天室 Server 已啟動")
    print(f"監聽位置：{HOST}:{PORT}")
    print("等待 Client 連線...")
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


if __name__ == "__main__":
    start_server()