import time
import json
import urllib.request

RIDER_ID = 4

latitude = 14.4450
longitude = 79.9890

print("RIDER GPS SIMULATOR STARTED!")
print("Rider ID:", RIDER_ID)
print("Updating location every 5 seconds...")

try:
    while True:

        latitude += 0.0001
        longitude += 0.0001

        data = {
            "latitude": latitude,
            "longitude": longitude
        }

        request_data = json.dumps(data).encode()

        request = urllib.request.Request(
            f"http://127.0.0.1:8000/api/riders/{RIDER_ID}/location",
            data=request_data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        try:
            response = urllib.request.urlopen(request)

            print(
                "LOCATION UPDATED:",
                latitude,
                longitude,
                "| Status:",
                response.status
            )

        except Exception as error:
            print("LOCATION UPDATE FAILED:", error)

        time.sleep(5)

except KeyboardInterrupt:
    print("\nRIDER GPS SIMULATOR STOPPED!")