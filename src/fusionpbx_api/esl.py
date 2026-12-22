import socket

from fusionpbx_api.settings import get_settings


class EslClient:
    def __init__(self) -> None:
        self.host, self.port, self.password = get_settings().switch_event_socket()

    def api(self, command: str, timeout: float = 5.0) -> str:
        with socket.create_connection((self.host, self.port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            self._read_message(sock)
            sock.sendall(f"auth {self.password}\n\n".encode())
            auth = self._read_message(sock)
            if "+OK" not in auth:
                raise OSError("ESL authentication failed")
            sock.sendall(f"api {command}\n\n".encode())
            return self._read_message(sock)

    def _read_message(self, sock: socket.socket) -> str:
        chunks: list[bytes] = []
        while True:
            data = sock.recv(4096)
            if not data:
                break
            chunks.append(data)
            blob = b"".join(chunks)
            if b"\n\n" in blob:
                header, rest = blob.split(b"\n\n", 1)
                length = 0
                for line in header.decode(errors="replace").splitlines():
                    if line.lower().startswith("content-length:"):
                        length = int(line.split(":", 1)[1].strip())
                while len(rest) < length:
                    more = sock.recv(4096)
                    if not more:
                        break
                    rest += more
                return (header + b"\n\n" + rest).decode(errors="replace")
        return b"".join(chunks).decode(errors="replace")
