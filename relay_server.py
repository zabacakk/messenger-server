import asyncio
import json
import os
import random
import string
import websockets

PORT = int(os.environ.get("PORT", 8765))

rooms = {}


def generate_code():
    while True:
        code = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        if code not in rooms:
            return code


async def send(ws, data):
    try:
        await ws.send(json.dumps(data))
    except websockets.exceptions.ConnectionClosed:
        pass


async def handle_client(ws):
    my_code = None
    role = None

    try:
        async for raw in ws:
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue

            action = msg.get("action")

            if action == "create_room":
                code = generate_code()
                rooms[code] = {"host": ws, "guest": None}
                my_code = code
                role = "host"
                await send(ws, {"action": "room_created", "code": code})
                print(f"Комната создана: {code}")

            elif action == "join_room":
                code = msg.get("code", "").upper().strip()
                if code not in rooms:
                    await send(ws, {"action": "error", "message": "Комната не найдена"})
                    continue
                if rooms[code]["guest"] is not None:
                    await send(ws, {"action": "error", "message": "Комната уже занята"})
                    continue

                rooms[code]["guest"] = ws
                my_code = code
                role = "guest"

                await send(ws, {"action": "joined"})
                await send(rooms[code]["host"], {"action": "partner_found"})
                print(f"Гость присоединился к комнате: {code}")

            elif action == "chat":
                if my_code and my_code in rooms:
                    room = rooms[my_code]
                    target = room["guest"] if role == "host" else room["host"]
                    if target:
                        await send(target, {"action": "chat", "name": msg.get("name", ""), "text": msg.get("text", "")})

    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        if my_code and my_code in rooms:
            room = rooms[my_code]
            other = room["guest"] if role == "host" else room["host"]
            if other:
                await send(other, {"action": "partner_disconnected"})
            if role == "host":
                del rooms[my_code]
            print(f"Отключение, комната {my_code}, роль {role}")


async def main():
    async with websockets.serve(handle_client, "0.0.0.0", PORT):
        print(f"Сервер-посредник запущен на порту {PORT}")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
