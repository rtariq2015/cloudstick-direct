"""Open an explicitly selected enrolled session in a local terminal."""
import argparse
from pathlib import Path
from device_registry import Registry
from connection_routes import ConnectionRoutes
from remote_session import open_session


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("device")
    parser.add_argument("kind",choices=("terminal","files"))
    parser.add_argument("--route",choices=("local","tailscale"),required=True)
    args=parser.parse_args()
    registry=Registry(Path.home()/".cloudstick-manager")
    if input("Open enrolled SSH session? Type CONNECT: ").strip()!="CONNECT":
        return 1
    return open_session(ConnectionRoutes(registry),args.device,args.kind,
                        mode=args.route,approved=True)["returncode"]


if __name__=="__main__":
    raise SystemExit(main())
