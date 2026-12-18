"""One XML-RPC POST, never replayed on disconnect."""

import os
import time
from http.client import HTTPConnection, HTTPException
from xml.parsers.expat import ExpatError
from xmlrpc.client import Fault, ResponseError, dumps, loads

from .config import Instance
from .errors import ConnectError, FreeCADError, ReplyError, ReplyTimeout


def call(instance: Instance, timeout: float, method: str, *args):
    # ServerProxy's default transport may retry a dropped POST, duplicating edits.
    body = dumps(args, methodname=method, allow_none=True).encode()
    headers = {"Content-Type": "text/xml"}
    if token := os.environ.get("FRC_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    conn = HTTPConnection(instance.host, instance.port, timeout=min(3, timeout))
    try:
        conn.connect()
    except OSError as exc:
        raise ConnectError("connect_failed", f"{exc}. Not executed.", stage="connect") from exc

    try:
        sock = conn.sock
        sock.settimeout(timeout)
        conn.request("POST", "/RPC2", body, headers)
        deadline = time.monotonic() + timeout
        with conn.getresponse() as response:
            if response.status in (401, 403):
                raise FreeCADError("access_denied", f"HTTP {response.status}: check FRC_TOKEN and access settings.", stage="rpc")
            if response.status != 200:
                raise HTTPException(f"HTTP {response.status}")
            data = bytearray()
            while not response.isclosed():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                sock.settimeout(remaining)
                chunk = response.read1(65536)
                if not chunk:
                    break
                data.extend(chunk)
            if response.length:
                raise HTTPException("Truncated reply")
        values, _ = loads(bytes(data), use_builtin_types=True)
        value, = values
        return value
    except Fault as exc:
        raise FreeCADError("rpc_fault", exc.faultString, stage="rpc", fault_code=exc.faultCode) from exc
    except TimeoutError as exc:
        raise ReplyTimeout("reply_timeout", "RPC timed out; execution outcome is unknown.", stage="rpc") from exc
    except (OSError, HTTPException, ResponseError, ExpatError, ValueError) as exc:
        raise ReplyError("rpc_failed", f"{exc}; execution outcome is unknown.", stage="rpc") from exc
    finally:
        conn.close()
