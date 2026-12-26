import asyncio
import websockets

async def test():
    uri = "ws://127.0.0.1:8000/api/orders/7/ws"

    async with websockets.connect(uri) as ws:
        print("Connected! Waiting for rider location update...")

        message = await ws.recv()
        print("Received:", message)

asyncio.run(test())