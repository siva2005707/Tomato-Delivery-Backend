import asyncio
import websockets
import json

async def test_tracking():

    url = "ws://127.0.0.1:8000/api/orders/19/ws"

    print("Connecting to WebSocket...")

    async with websockets.connect(url) as websocket:

        print("CONNECTED SUCCESSFULLY!")
        print("Waiting for rider location updates...")

        while True:

            message = await asyncio.wait_for(
                websocket.recv(),
                timeout=120
            )

            data = json.loads(message)

            print("\nLIVE LOCATION UPDATE:")
            print(data)


asyncio.run(test_tracking())