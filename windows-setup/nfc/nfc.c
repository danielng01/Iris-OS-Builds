#include <windows.h>
#include <winscard.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>

#pragma comment(lib, "Winscard.lib")

void print_hex(const BYTE *data, DWORD size) {
    for (DWORD i = 0; i < size; i++)
        printf("%02X ", data[i]);
}

const char *status_description(unsigned int sw) {
    switch (sw) {
        case 0x9000: return "Success";
        case 0x6988: return "Incorrect secure messaging data";
        case 0x6982: return "Security status not satisfied";
        case 0x6985: return "Conditions not satisfied";
        case 0x6D00: return "Instruction not supported";
        case 0x6E00: return "Class not supported";
        case 0x6A81: return "Function not supported";
        case 0x6A86: return "Incorrect parameters";
        case 0x6A82: return "Not found";
        case 0x6700: return "Wrong length";
        case 0x6300: return "Operation failed";
        default: return "Unknown status";
    }
}

int identify_card(const BYTE *atr, DWORD size) {
    const BYTE prefix[] = {
        0xA0, 0x00, 0x00, 0x03, 0x06
    };

    printf("Card type: ");

    for (DWORD i = 0; i + 8 <= size; i++) {
        if (memcmp(atr + i, prefix, sizeof(prefix)) != 0)
            continue;

        int type = (atr[i + 6] << 8) | atr[i + 7];

        switch (type) {
            case 0x0001:
                printf("MIFARE Classic 1K\n");
                return 1;

            case 0x0002:
                printf("MIFARE Classic 4K\n");
                return 2;

            case 0x0003:
                printf("MIFARE Ultralight\n");
                return 3;

            case 0x0026:
                printf("MIFARE Mini\n");
                return 4;

            default:
                printf("Unknown PC/SC type: %04X\n", type);
                return 0;
        }
    }

    printf("Unknown NFC / Smart Card\n");
    return 0;
}

int send_apdu(
    SCARDHANDLE card,
    DWORD protocol,
    const char *name,
    const BYTE *command,
    DWORD command_size,
    BYTE *response,
    DWORD *response_size
) {
    const SCARD_IO_REQUEST *pci =
        protocol == SCARD_PROTOCOL_T0
        ? SCARD_PCI_T0 : SCARD_PCI_T1;

    printf("\n%s\n", name);

    printf("TX: ");
    print_hex(command, command_size);
    printf("\n");

    LONG result = SCardTransmit(
        card,
        pci,
        command,
        command_size,
        NULL,
        response,
        response_size
    );

    if (result != SCARD_S_SUCCESS) {
        printf("PC/SC ERROR: 0x%08lX\n",
               (unsigned long)result);
        return 0;
    }

    printf("RX: ");
    print_hex(response, *response_size);
    printf("\n");

    if (*response_size < 2) {
        printf("Invalid response length\n");
        return 0;
    }

    unsigned int sw =
        (response[*response_size - 2] << 8) |
         response[*response_size - 1];

    printf("STATUS: %04X - %s\n",
           sw, status_description(sw));

    return sw == 0x9000;
}

void dump_memory(SCARDHANDLE card, DWORD protocol) {
    BYTE response[256];
    DWORD size;

    int readable = 0;
    int failed = 0;

    printf("\n========== MEMORY DUMP ==========\n");

    for (int sector = 0; sector < 16; sector++) {

        printf("\nSECTOR %02d\n", sector);

        BYTE auth[] = {
            0xFF, 0x86, 0x00, 0x00, 0x05,
            0x01, 0x00,
            (BYTE)(sector * 4),
            0x60, 0x00
        };

        size = sizeof(response);

        if (!send_apdu(
            card, protocol,
            "AUTHENTICATE SECTOR",
            auth, sizeof(auth),
            response, &size
        )) {
            printf("Sector authentication failed.\n");
            failed += 4;
            continue;
        }

        for (int b = 0; b < 4; b++) {
            int block = sector * 4 + b;

            BYTE command[] = {
                0xFF, 0xB0, 0x00,
                (BYTE)block, 0x10
            };

            size = sizeof(response);

            if (!send_apdu(
                card, protocol,
                "READ BLOCK",
                command, sizeof(command),
                response, &size
            ) || size != 18) {
                failed++;
                continue;
            }

            readable++;

            printf("Block %02d: ", block);
            print_hex(response, 16);

            printf(" | ");

            for (int i = 0; i < 16; i++) {
                BYTE c = response[i];

                printf("%c",
                    c >= 32 && c <= 126
                    ? c : '.');
            }

            if (block == 0)
                printf(" [MANUFACTURER]");
            else if (b == 3)
                printf(" [SECTOR TRAILER]");
            else
                printf(" [DATA]");

            printf("\n");
        }
    }

    printf("\n========== MEMORY SUMMARY ==========\n");
    printf("Readable blocks:   %d / 64\n", readable);
    printf("Unreadable blocks: %d / 64\n", failed);
    printf("Readable bytes:    %d / 1024\n",
           readable * 16);
}

void test_apdu(
    SCARDHANDLE card,
    DWORD protocol,
    int card_type
) {
    BYTE response[256];
    DWORD size;

    printf("\n========== APDU DIAGNOSTICS ==========\n");

    // Test 1: Get UID
    BYTE uid[] = {
        0xFF, 0xCA, 0x00, 0x00, 0x00
    };

    size = sizeof(response);

    if (send_apdu(
        card, protocol,
        "TEST 1: GET UID",
        uid, sizeof(uid),
        response, &size
    )) {
        DWORD uid_size = size - 2;

        printf("UID HEX: ");

        for (DWORD i = 0; i < uid_size; i++)
            printf("%02X", response[i]);

        printf("\nUID length: %lu bytes\n",
               (unsigned long)uid_size);

        if (uid_size <= 8) {
            uint64_t decimal = 0;

            for (DWORD i = 0; i < uid_size; i++)
                decimal = (decimal << 8) | response[i];

            printf("UID DEC: %llu\n",
                   (unsigned long long)decimal);
        }
    }

    // Test 2: Get ATS
    BYTE ats[] = {
        0xFF, 0xCA, 0x01, 0x00, 0x00
    };

    size = sizeof(response);

    send_apdu(
        card, protocol,
        "TEST 2: GET ATS",
        ats, sizeof(ats),
        response, &size
    );

    if (card_type != 1) {
        printf("\nMIFARE Classic 1K tests skipped.\n");
        return;
    }

    // Test 3: Direct read
    BYTE read_block[] = {
        0xFF, 0xB0, 0x00, 0x00, 0x10
    };

    size = sizeof(response);

    send_apdu(
        card, protocol,
        "TEST 3: DIRECT READ BLOCK 0",
        read_block, sizeof(read_block),
        response, &size
    );

    // Test 4: Standard key loading
    BYTE key[] = {
        0xFF, 0x82, 0x00, 0x00, 0x06,
        0xFF, 0xFF, 0xFF,
        0xFF, 0xFF, 0xFF
    };

    size = sizeof(response);

    int key_loaded = send_apdu(
        card, protocol,
        "TEST 4: LOAD DEFAULT KEY",
        key, sizeof(key),
        response, &size
    );

    // Test 5: Alternative key loading mode
    if (!key_loaded) {
        key[2] = 0x20;

        size = sizeof(response);

        key_loaded = send_apdu(
            card, protocol,
            "TEST 5: ALTERNATIVE LOAD KEY",
            key, sizeof(key),
            response, &size
        );
    }

    if (key_loaded) {
        printf("\nKey successfully loaded.\n");
        dump_memory(card, protocol);
    } else {
        printf("\nBoth key loading methods failed.\n");
        printf("Memory dump unavailable.\n");
        printf("Reader may require a vendor-specific API.\n");
    }

    printf("\n========== END DIAGNOSTICS ==========\n");
}

void read_card(
    SCARDCONTEXT context,
    const char *reader
) {
    SCARDHANDLE card;
    DWORD protocol;

    LONG result = SCardConnectA(
        context,
        reader,
        SCARD_SHARE_SHARED,
        SCARD_PROTOCOL_T0 | SCARD_PROTOCOL_T1,
        &card,
        &protocol
    );

    if (result != SCARD_S_SUCCESS) {
        printf("Connection error: 0x%08lX\n",
               (unsigned long)result);
        return;
    }

    printf("\n====================================\n");
    printf("Card detected\n");

    BYTE atr[64];
    DWORD atr_size = sizeof(atr);
    DWORD state;
    DWORD active_protocol;

    char reader_name[512];
    DWORD reader_size = sizeof(reader_name);

    int card_type = 0;

    result = SCardStatusA(
        card,
        reader_name,
        &reader_size,
        &state,
        &active_protocol,
        atr,
        &atr_size
    );

    if (result == SCARD_S_SUCCESS) {
        printf("ATR: ");
        print_hex(atr, atr_size);
        printf("\n");

        card_type = identify_card(atr, atr_size);
    }

    printf("Protocol: %s\n",
           protocol == SCARD_PROTOCOL_T0
           ? "T0" : "T1");

    if (card_type == 1) {
        printf("Memory: 1024 bytes\n");
        printf("Sectors: 16\n");
        printf("Blocks: 64\n");
    }

    test_apdu(card, protocol, card_type);

    SCardDisconnect(card, SCARD_LEAVE_CARD);

    printf("\nWaiting for card removal...\n");
    fflush(stdout);
}

int main(void) {
    SCARDCONTEXT context;
    LONG result;

    char readers[4096];
    DWORD length = sizeof(readers);
    char *reader = NULL;

    printf("Broadcom NFC Reader Diagnostics\n");
    printf("====================================\n");

    result = SCardEstablishContext(
        SCARD_SCOPE_USER,
        NULL,
        NULL,
        &context
    );

    if (result != SCARD_S_SUCCESS) {
        printf("Smart card service error: 0x%08lX\n",
               (unsigned long)result);
        return 1;
    }

    result = SCardListReadersA(
        context,
        NULL,
        readers,
        &length
    );

    if (result != SCARD_S_SUCCESS) {
        printf("No readers found.\n");
        SCardReleaseContext(context);
        return 1;
    }

    for (char *p = readers; *p; p += strlen(p) + 1) {
        printf("Found: %s\n", p);

        if (strstr(p, "Contactless") ||
            strstr(p, "NFC")) {
            reader = p;
        }
    }

    if (!reader) {
        printf("NFC reader not found.\n");
        SCardReleaseContext(context);
        return 1;
    }

    printf("\nUsing: %s\n", reader);
    printf("Waiting for NFC card...\n");

    SCARD_READERSTATEA rs;
    memset(&rs, 0, sizeof(rs));

    rs.szReader = reader;
    rs.dwCurrentState = SCARD_STATE_UNAWARE;

    int present = 0;

    while (1) {
        result = SCardGetStatusChangeA(
            context,
            INFINITE,
            &rs,
            1
        );

        if (result != SCARD_S_SUCCESS) {
            printf("Reader error: 0x%08lX\n",
                   (unsigned long)result);
            break;
        }

        int now_present =
            (rs.dwEventState & SCARD_STATE_PRESENT) != 0;

        if (now_present && !present) {
            present = 1;
            read_card(context, reader);
        }

        if (!now_present && present) {
            present = 0;
            printf("\nCard removed.\n");
            printf("Waiting for NFC card...\n");
        }

        rs.dwCurrentState =
            rs.dwEventState & ~SCARD_STATE_CHANGED;
    }

    SCardReleaseContext(context);
    return 0;
}