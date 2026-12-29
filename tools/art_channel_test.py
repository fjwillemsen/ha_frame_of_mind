"""Check whether a Frame's Art Mode app answers on its art channel.

Frame of Mind talks to Art Mode through SamsungTV Smart, over this channel. When
uploads or mattes fail, this shows whether the TV answers at all, and on which port.

Run:  uv run --with websockets python tools/art_channel_test.py <TV address>
For example:  uv run --with websockets python tools/art_channel_test.py 192.168.1.20
The TV may ask you to allow "FrameOfMindTest"; choose Allow.
"""

import argparse
import asyncio
import base64
import json
import ssl
import uuid

import websockets

NAME = base64.b64encode(b"FrameOfMindTest").decode()


async def probe(tv: str, port: int, secure: bool) -> None:
    scheme = "wss" if secure else "ws"
    url = f"{scheme}://{tv}:{port}/api/v2/channels/com.samsung.art-app?name={NAME}"
    context = None
    if secure:
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE  # the TV uses a self-signed certificate
    print(f"\n== port {port} ==")
    try:
        async with websockets.connect(url, ssl=context, open_timeout=10) as ws:

            async def read():
                async for raw in ws:
                    msg = json.loads(raw)
                    event = msg.get("event")
                    data = msg.get("data")
                    if isinstance(data, dict) and "clients" in data:
                        for c in data["clients"]:
                            raw_name = (c.get("attributes") or {}).get("name") or ""
                            name = base64.b64decode(raw_name).decode(errors="replace") if raw_name else "(TV app)"
                            print(f"  client: {name!r} host={c.get('isHost')}")
                    print(f"  event: {event}")
                    if event == "ms.channel.ready":
                        rid = str(uuid.uuid4())
                        request = {"request": "get_artmode_status", "id": rid, "request_id": rid}
                        await ws.send(
                            json.dumps(
                                {
                                    "method": "ms.channel.emit",
                                    "params": {"event": "art_app_request", "to": "host", "data": json.dumps(request)},
                                }
                            )
                        )
                        print("  sent get_artmode_status")
                    if event == "d2d_service_message":
                        print(f"  ANSWER: {data}")
                        return

            await asyncio.wait_for(read(), timeout=20)
    except TimeoutError:
        print("  no answer within 20 seconds")
    except Exception as err:  # noqa: BLE001
        print(f"  failed: {type(err).__name__}: {err}")


async def main() -> None:
    parser = argparse.ArgumentParser(description="Check whether a Frame's Art Mode answers on its art channel.")
    parser.add_argument("tv", help="the TV's address on your network, such as 192.168.1.20")
    tv = parser.parse_args().tv
    await probe(tv, 8002, secure=True)
    await probe(tv, 8001, secure=False)


if __name__ == "__main__":
    asyncio.run(main())
