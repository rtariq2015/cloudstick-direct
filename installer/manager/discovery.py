#!/usr/bin/env python3
"""Device candidates from existing local network and Tailscale state.

Discovery results are untrusted candidates.
No automatic SSH connection or installation.
"""

import ipaddress
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ssh_auth import run_bounded_probe
from ssh_connection import ConnectionBlocked, Device


AVAHI = "/usr/bin/avahi-browse"
IP = "/usr/sbin/ip"
TAILSCALE = "/usr/bin/tailscale"
PRIVATE_LAN = tuple(ipaddress.IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
TAILNET = ipaddress.IPv4Network("100.64.0.0/10")
MAX_CANDIDATES = 64
MAX_OUTPUT = 131072


@dataclass(frozen=True)
class Candidate:
    hostname: str
    address: str
    port: int
    verified: bool = False
    source: str = "mdns"


def parse_discovery(output):
    if not isinstance(output, str):
        raise ValueError("Invalid discovery response")

    if len(output) > MAX_OUTPUT:
        raise ValueError("Discovery response too large")

    candidates = {}

    for line in output.splitlines():
        fields = line.split(";")

        if len(fields) < 9:
            continue

        if fields[0] != "=":
            continue

        if fields[2] != "IPv4":
            continue

        if fields[4] != "_ssh._tcp":
            continue

        if fields[5] != "local":
            continue

        hostname = fields[6].rstrip(".").lower()

        if not hostname.endswith(".local"):
            continue

        try:
            address = ipaddress.IPv4Address(
                fields[7]
            )

            if (
                address.is_loopback
                or address.is_multicast
                or address.is_unspecified
                or address.is_reserved
                or address.is_global
            ):
                continue

            if not re.fullmatch(
                r"[0-9]{1,5}", fields[8]
            ):
                continue

            port = int(fields[8])

            Device(hostname, port=port)

        except (
            ValueError,
            ConnectionBlocked,
        ):
            continue

        candidate = Candidate(
            hostname=hostname,
            address=str(address),
            port=port,
        )

        key = (
            candidate.hostname,
            candidate.address,
            candidate.port,
        )

        if key not in candidates:
            if len(candidates) >= MAX_CANDIDATES:
                raise ValueError(
                    "Too many discovery candidates"
                )

            candidates[key] = candidate

    return sorted(
        candidates.values(),
        key=lambda item: (
            item.hostname,
            item.address,
            item.port,
        ),
    )


def discover_avahi():
    """Legacy advertisement browse. The current Manager never calls this unscoped command."""
    try:
        result = subprocess.run(
            [
                AVAHI,
                "--resolve",
                "--parsable",
                "--terminate",
                "_ssh._tcp",
            ],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            shell=False,
            check=False,
        )

    except FileNotFoundError:
        return {
            "status": "DISCOVERY_TOOL_MISSING",
            "candidates": [],
        }

    except subprocess.TimeoutExpired:
        return {
            "status": "DISCOVERY_TIMEOUT",
            "candidates": [],
        }

    except OSError:
        return {
            "status": "DISCOVERY_ERROR",
            "candidates": [],
        }

    if result.returncode != 0:
        return {
            "status": "DISCOVERY_UNAVAILABLE",
            "candidates": [],
        }

    try:
        candidates = parse_discovery(
            result.stdout
        )
    except ValueError:
        return {
            "status": "INVALID_DISCOVERY_RESPONSE",
            "candidates": [],
        }

    return {
        "status": "COMPLETED",
        "candidates": candidates,
    }


def read_json(*command):
    result = run_bounded_probe(list(command), timeout=3, output_limit=MAX_OUTPUT)
    if result.returncode:
        raise OSError("Local status tool returned an error")
    return json.loads(result.stdout)


def local_interface(routes):
    if not isinstance(routes, list):
        raise ValueError("Unexpected route list")
    links = {
        route["dev"] for route in routes
        if isinstance(route, dict) and route.get("dst") == "default"
        and isinstance(route.get("dev"), str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,14}", route["dev"])
        and (Path("/sys/class/net") / route["dev"] / "device").exists()
    }
    return next(iter(links)) if len(links) == 1 else None


def connected_networks(links, interface):
    if not isinstance(links, list):
        raise ValueError("Unexpected interface list")
    networks = []
    for link in links:
        if link.get("ifname") != interface or "UP" not in link.get("flags", []):
            continue
        for address in link["addr_info"]:
            if address.get("family") != "inet" or address.get("scope") != "global":
                continue
            network = ipaddress.IPv4Network((address["local"], address["prefixlen"]), strict=False)
            if any(network.subnet_of(private) for private in PRIVATE_LAN):
                networks.append(network)
    return networks


def neighbor_candidates(records, networks, interface):
    if not isinstance(records, list):
        raise ValueError("Unexpected neighbor list")
    accepted = {}
    for peer in records:
        if not isinstance(peer, dict) or peer.get("dev", interface) != interface or not peer.get("lladdr"):
            continue
        states = peer.get("state", [])
        if not isinstance(states, list) or not {"REACHABLE", "STALE", "DELAY", "PROBE"} & set(states):
            continue
        try:
            address = ipaddress.IPv4Address(peer.get("dst"))
        except (TypeError, ValueError):
            continue
        if any(address in network and address not in (network.network_address, network.broadcast_address)
               for network in networks):
            ip = str(address)
            accepted[ip] = Candidate(ip, ip, 22, source="neighbor")
    return [accepted[ip] for ip in sorted(accepted, key=ipaddress.IPv4Address)[:MAX_CANDIDATES]]


def advertised(interface, networks):
    """One bounded service browse. Never scan ports or infer trust from a name."""
    try:
        report = run_bounded_probe([AVAHI, '--domain=local', '--resolve', '--parsable', '--terminate', '_cloudstick._tcp'],
                                   timeout=4, output_limit=MAX_OUTPUT)
        if report.returncode:
            return None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    rows = {}
    for line in report.stdout.splitlines():
        parts = line.split(';')
        if (len(parts) < 9 or parts[:3] != ['=', interface, 'IPv4']
                or parts[4:6] != ['_cloudstick._tcp', 'local'] or parts[8] != '22'):
            continue
        try:
            host = parts[6].rstrip('.').lower()
            if not host.endswith('.local'):
                continue
            Device(host)
            address = ipaddress.IPv4Address(parts[7])
        except (ValueError, ConnectionBlocked):
            continue
        if any(address in net and address not in (net.network_address, net.broadcast_address) for net in networks):
            rows[str(address)] = Candidate(host, str(address), 22, source='cloudstick')
            if len(rows) == MAX_CANDIDATES:
                break
    return list(rows.values())


def discover():
    """Browse local services, then restrict results and neighbors to the selected link."""
    try:
        interface = local_interface(read_json(IP, "-j", "-4", "route", "show", "default"))
        if not interface:
            return {"status": "DISCOVERY_NO_LOCAL_LINK", "candidates": []}
        networks = connected_networks(read_json(IP, "-j", "-4", "address", "show", "dev", interface), interface)
        if not networks:
            return {"status": "DISCOVERY_NO_LOCAL_LINK", "candidates": []}
        peers = read_json(IP, "-j", "-4", "neigh", "show", "dev", interface)
        nearby = neighbor_candidates(peers, networks, interface)
        services = advertised(interface, networks)
        candidates = {row.address: row for row in (services or [])}
        for row in nearby:
            candidates.setdefault(row.address, row)
        return {"status": "COMPLETED", "candidates": list(candidates.values())[:MAX_CANDIDATES],
                "interface": interface, "service_search": services is not None}
    except FileNotFoundError:
        return {"status": "DISCOVERY_TOOL_MISSING", "candidates": []}
    except subprocess.TimeoutExpired:
        return {"status": "DISCOVERY_TIMEOUT", "candidates": []}
    except OSError:
        return {"status": "DISCOVERY_UNAVAILABLE", "candidates": []}
    except (AttributeError, KeyError, TypeError, ValueError):
        return {"status": "INVALID_DISCOVERY_RESPONSE", "candidates": []}


def tailscale_candidates(status):
    if not isinstance(status, dict):
        raise ValueError("Unexpected Tailscale status")
    state = status.get("BackendState")
    if state in {"NeedsLogin", "NeedsMachineAuth", "Stopped"}:
        return {"status": "DISCOVERY_TAILSCALE_SIGN_IN", "candidates": []}
    if state != "Running":
        return {"status": "DISCOVERY_TAILSCALE_UNAVAILABLE", "candidates": []}
    peers = status.get("Peer")
    if peers is None:
        peers = {}
    if not isinstance(peers, dict):
        raise ValueError("Unexpected Tailscale peers")
    candidates = {}
    for peer in peers.values():
        if not isinstance(peer, dict) or not isinstance(peer.get("TailscaleIPs"), list):
            continue
        for value in peer["TailscaleIPs"]:
            try:
                address = ipaddress.IPv4Address(value)
            except (TypeError, ValueError):
                continue
            if address not in TAILNET:
                continue
            ip = str(address)
            name = peer.get("DNSName")
            name = name.rstrip(".") if isinstance(name, str) else ip
            try:
                Device(name)
            except ConnectionBlocked:
                name = ip
            candidates[ip] = Candidate(name, ip, 22, source="tailscale")
            break
    return {"status": "COMPLETED", "candidates": sorted(candidates.values(), key=lambda row: row.hostname)[:MAX_CANDIDATES]}


def discover_tailscale():
    """Read the already authenticated local daemon, without signing in or connecting to peers."""
    try:
        return tailscale_candidates(read_json(TAILSCALE, "status", "--json"))
    except FileNotFoundError:
        return {"status": "DISCOVERY_TAILSCALE_MISSING", "candidates": []}
    except subprocess.TimeoutExpired:
        return {"status": "DISCOVERY_TIMEOUT", "candidates": []}
    except OSError:
        return {"status": "DISCOVERY_TAILSCALE_UNAVAILABLE", "candidates": []}
    except (TypeError, ValueError):
        return {"status": "INVALID_DISCOVERY_RESPONSE", "candidates": []}


def select_candidate(candidate, username="pi"):
    if not isinstance(candidate, Candidate):
        raise ValueError("Invalid candidate")

    # Returns a connection target only.
    # SSH host-key verification remains mandatory.
    return Device(
        host=candidate.address if candidate.source in ("tailscale", "cloudstick") else candidate.hostname,
        username=username,
        port=candidate.port,
    )
