from .app import serve


def main() -> None:
    server = serve()
    address, port = server.server_address
    print(f"HCM-1 v1.7.0 escuchando en http://{address}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
