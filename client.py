import socket
import threading

HOST = "127.0.0.1"
PORT = 8888


# 接收 Server 傳來的訊息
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


# 啟動 Client
def start_client():
    nickname = input("請輸入你的暱稱：").strip()

    if not nickname:
        print("暱稱不可為空！")
        return

    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    try:
        client.connect((HOST, PORT))

        # 傳送暱稱
        client.sendall(nickname.encode("utf-8"))

        print("成功連線聊天室！")
        print("輸入 /quit 可以離開聊天室")
        print("--------------------------------")

        # 建立接收訊息的 Thread
        receive_thread = threading.Thread(
            target=receive_messages,
            args=(client,),
            daemon=True
        )

        receive_thread.start()

        # 持續傳送訊息
        while True:
            message = input("請輸入訊息：")

            client.sendall(message.encode("utf-8"))

            if message.strip() == "/quit":
                break

    except ConnectionRefusedError:
        print("連線失敗！請確認 Server 是否已啟動。")

    except OSError as error:
        print(f"連線錯誤：{error}")

    finally:
        client.close()
        print("已離開聊天室")


if __name__ == "__main__":
    start_client()