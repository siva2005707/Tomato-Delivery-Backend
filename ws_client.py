import asyncio
import websockets


async def test_tracking():

    url = "ws://127.0.0.1:8000/api/orders/11/ws"

    print("Connecting to WebSocket...")

    try:
        async with websockets.connect(url) as websocket:

            print("WebSocket Connected Successfully!")
            print("Waiting for rider location update...")

            message = await asyncio.wait_for(
                websocket.recv(),
                timeout=60
            )

            print("Live Tracking Event Received:")
            print(message)

    except asyncio.TimeoutError:
        print("Timeout: No tracking update received within 60 seconds.")

    except Exception as error:
        print("Error Type:", type(error).__name__)
        print("Error Details:", repr(error))


asyncio.run(test_tracking())