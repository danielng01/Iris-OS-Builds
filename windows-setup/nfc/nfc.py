from smartcard.System import readers
import time

r = readers()
print("Readers:", r)

if not r:
    exit()

reader = next(
    (x for x in r if "contactless" in str(x).lower()),
    r[0]
)

print("Waiting for NFC card...")

while True:
    try:
        connection = reader.createConnection()
        connection.connect()

        data, sw1, sw2 = connection.transmit(
            [0xFF, 0xCA, 0x00, 0x00, 0x00]
        )

        if (sw1, sw2) == (0x90, 0x00):
            print("UID:", bytes(data).hex().upper())
        else:
            print("Unsupported command:", sw1, sw2)

        connection.disconnect()

    except Exception:
        pass

    time.sleep(1)