import socket
import threading
import json
import queue
from contextlib import suppress

def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect(("8.8.8.8", 80))
    ip = s.getsockname()[0]
    s.close()
    return ip

class Connection:
    def __init__(self):
        self.status = "waiting"
        self.incoming = queue.Queue()
        self.op_sock = None # opponent's socket
        self.server_sock = None
        self.closing = False

    def receive_loop(self):
        buffer = ""
        while True:
            try:
                data = self.op_sock.recv(4096)
            except OSError:
                data = b""
            if not data:
                break
            buffer += data.decode()
            while "\n" in buffer:
                line, buffer = buffer.split("\n", 1)
                self.incoming.put(json.loads(line))
        if not self.closing:
            self.status = "closed"
            self.incoming.put({"type" : "disconnected"})

    def start(self, sock):
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.op_sock = sock
        self.status = "connected"
        self.receive_loop()
        
    def accept_thread(self):
        try:
            sock, _ = self.server_sock.accept()
        except OSError:
            return
        self.server_sock.close()
        self.start(sock)

    @classmethod
    def host(clas, port=5555):
        conn = clas()
        conn.server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        conn.server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        conn.server_sock.bind(("0.0.0.0", port))
        conn.server_sock.listen(1)
        threading.Thread(target=conn.accept_thread, daemon=True).start()
        return conn

    def connect_thread(self, ip, port):
        try:
            sock = self.start(socket.create_connection((ip, port)))
        except OSError:
            self.status = "failed"
            return
        sock.settimeout(None)
        self.start(sock)

    @classmethod
    def join(clas, ip, port=5555 ):
        conn = clas()
        threading.Thread(target=conn.connect_thread, args=(ip, port), daemon=True).start()
        return conn

    def send(self, msg):
        if self.status != "connected":
            return
        with suppress(OSError):
            self.op_sock.sendall((json.dumps(msg) + "\n").encode())

    def poll(self):
        messages = []
        while not self.incoming.empty():
            messages.append(self.incoming.get())
        return messages

    def close(self):
        self.closing = True
        self.status = "closed"
        for s in (self.op_sock, self.server_sock):
            if s is not None:
                with suppress(OSError):
                    s.shutdown(socket.SHUT_RDWR)
                s.close()