
from smartcard.System import readers
from smartcard.util import toHexString
import time
import re

MAX_BLOCKS = 256

def hexstr(data):
    return bytes(data).hex(" ").upper()

def ascii_str(data):
    return "".join(
        chr(x) if 32 <= x <= 126 else "."
        for x in data
    )

def transmit(conn, name, apdu, verbose=True):
    try:
        data, sw1, sw2 = conn.transmit(apdu)

        if verbose:
            print(f"\n[{name}]")
            print("APDU:", hexstr(apdu))
            print(f"Status: {sw1:02X} {sw2:02X}")

            if data:
                print("HEX:", hexstr(data))
                print("ASCII:", ascii_str(data))

        return data, sw1, sw2

    except Exception as e:
        if verbose:
            print(name, "ERROR:", e)
        return [], 0, 0


def identify(atr, uid):
    print("\n========== CARD IDENTIFICATION ==========")

    signatures = {
        "0001": "MIFARE Classic 1K",
        "0002": "MIFARE Classic 4K",
        "0003": "MIFARE Ultralight / compatible",
        "0026": "MIFARE Mini"
    }

    atr_hex = bytes(atr).hex().upper()
    detected = False

    marker = "A000000306"

    if marker in atr_hex:
        pos = atr_hex.index(marker) + len(marker)
        standard = atr_hex[pos:pos + 2]
        code = atr_hex[pos + 2:pos + 6]

        print("PC/SC standard code:", standard)
        print("PC/SC card code:", code)

        if code in signatures:
            print("Possible type:", signatures[code])
            detected = True

    if not detected:
        print("Exact card type unknown")

    if uid:
        print("UID length:", len(uid), "bytes")


def scan_memory(conn):
    print("\n========== MEMORY SCAN ==========")

    blocks = {}
    failures = 0

    for block in range(MAX_BLOCKS):
        data, sw1, sw2 = transmit(
            conn,
            f"Block {block}",
            [0xFF, 0xB0, 0x00, block, 0x10],
            False
        )

        if (sw1, sw2) == (0x90, 0x00) and data:
            blocks[block] = bytes(data)
            failures = 0

            print(
                f"{block:03d} | "
                f"{hexstr(data):48} | "
                f"{ascii_str(data)}"
            )

        else:
            failures += 1
            print(f"{block:03d} | ERROR {sw1:02X}{sw2:02X}")

        if failures >= 16:
            print("Stopping after 16 consecutive errors.")
            break

    return blocks


def analyze_memory(blocks):
    print("\n========== CONTENT ANALYSIS ==========")

    raw = b"".join(blocks.values())

    print("Readable bytes:", len(raw))
    print("Readable blocks:", len(blocks))

    strings = re.findall(rb"[\x20-\x7E]{4,}", raw)

    for s in strings:
        print("Text:", s.decode("ascii"))

    if b"\x03" in raw:
        print("Possible NDEF TLV marker found.")

    with open("nfc_dump.bin", "wb") as f:
        f.write(raw)

    with open("nfc_dump.txt", "w", encoding="utf-8") as f:
        for block, data in blocks.items():
            f.write(
                f"{block:03d} | "
                f"{hexstr(data)} | "
                f"{ascii_str(data)}\n"
            )

    print("Saved: nfc_dump.bin")
    print("Saved: nfc_dump.txt")


def scan_applications(conn):
    print("\n========== APPLICATION SCAN ==========")

    applications = {
        "NDEF Type 4": "D2760000850101",
        "EMV PPSE": "325041592E5359532E4444463031",
        "EMV PSE": "315041592E5359532E4444463031"
    }

    for name, aid_hex in applications.items():
        aid = list(bytes.fromhex(aid_hex))

        transmit(
            conn,
            name,
            [0x00, 0xA4, 0x04, 0x00, len(aid)]
            + aid + [0x00]
        )


def scan_card(conn):
    print("\n====================================")
    print("NFC CARD DETECTED")
    print("====================================")

    atr = conn.getATR()

    print("ATR:", hexstr(atr))
    print("Protocol:", conn.getProtocol())

    uid, sw1, sw2 = transmit(
        conn,
        "GET UID",
        [0xFF, 0xCA, 0x00, 0x00, 0x00]
    )

    if (sw1, sw2) == (0x90, 0x00):
        print("UID:", bytes(uid).hex().upper())

    transmit(
        conn,
        "GET ATS / historical bytes",
        [0xFF, 0xCA, 0x01, 0x00, 0x00]
    )

    identify(atr, uid)

    blocks = scan_memory(conn)

    analyze_memory(blocks)

    scan_applications(conn)

    print("\n========== SCAN COMPLETE ==========")


r = readers()

print("Available readers:")

for reader in r:
    print(" -", reader)

if not r:
    input("No readers found.")
    exit()

reader = next(
    (x for x in r if "contactless" in str(x).lower()),
    r[0]
)

print("\nUsing:", reader)
print("Waiting for NFC card...")

last_atr = None

while True:
    connection = None

    try:
        connection = reader.createConnection()
        connection.connect()

        atr = bytes(connection.getATR())

        if atr != last_atr:
            scan_card(connection)
            last_atr = atr

    except KeyboardInterrupt:
        break

    except Exception:
        last_atr = None

    finally:
        if connection:
            try:
                connection.disconnect()
            except Exception:
                pass

    time.sleep(1)
