"""Forward a Docker-published local port to the Kubernetes node's NodePort."""

import selectors
import socket
import socketserver
import sys

NODE_ADDRESS = sys.argv[1]
NODE_PORT = 30080


class NodePortRelay(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        try:
            with (
                socket.create_connection((NODE_ADDRESS, NODE_PORT), timeout=10) as upstream,
                selectors.DefaultSelector() as selector,
            ):
                selector.register(self.request, selectors.EVENT_READ, upstream)
                selector.register(upstream, selectors.EVENT_READ, self.request)
                while selector.get_map():
                    events = selector.select(timeout=30)
                    if not events:
                        break
                    for key, _ in events:
                        data = key.fileobj.recv(65536)
                        if data:
                            key.data.sendall(data)
                        else:
                            selector.unregister(key.fileobj)
                            key.data.shutdown(socket.SHUT_WR)
        except (OSError, TimeoutError) as error:
            print(f"Relay connection ended: {error}", flush=True)


class RelayServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    with RelayServer(("0.0.0.0", NODE_PORT), NodePortRelay) as server:
        print(f"Forwarding TCP port {NODE_PORT} to {NODE_ADDRESS}:{NODE_PORT}", flush=True)
        server.serve_forever()
