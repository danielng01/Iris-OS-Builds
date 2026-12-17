
#include <windows.h>
#include <winscard.h>
#include <stdio.h>
#include <string.h>

#pragma comment(lib, "Winscard.lib")

int main(void) {
    SCARDCONTEXT context;
    SCARDHANDLE card;
    DWORD protocol;
    LONG result;

    char readers[4096];
    DWORD length = sizeof(readers);
    char *reader = NULL;

    result = SCardEstablishContext(
        SCARD_SCOPE_USER, NULL, NULL, &context
    );

    if (result != SCARD_S_SUCCESS) {
        printf("Smart card service error: 0x%08lX\n",
               (unsigned long)result);
        return 1;
    }

    result = SCardListReadersA(
        context, NULL, readers, &length
    );

    if (result != SCARD_S_SUCCESS) {
        printf("No readers found.\n");
        SCardReleaseContext(context);
        return 1;
    }

    for (char *p = readers; *p; p += strlen(p) + 1) {
        printf("Found: %s\n", p);

        if (strstr(p, "Contactless") || strstr(p, "NFC")) {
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

    int present = 0;

    while (1) {
        result = SCardConnectA(
            context,
            reader,
            SCARD_SHARE_SHARED,
            SCARD_PROTOCOL_T0 | SCARD_PROTOCOL_T1,
            &card,
            &protocol
        );

        if (result == SCARD_S_SUCCESS) {
            if (!present) {
                present = 1;

                BYTE command[] = {
                    0xFF, 0xCA, 0x00, 0x00, 0x00
                };

                BYTE response[256];
                DWORD size = sizeof(response);

                const SCARD_IO_REQUEST *pci =
                    protocol == SCARD_PROTOCOL_T0
                    ? SCARD_PCI_T0 : SCARD_PCI_T1;

                result = SCardTransmit(
                    card, pci,
                    command, sizeof(command),
                    NULL, response, &size
                );

                if (result == SCARD_S_SUCCESS &&
                    size >= 2 &&
                    response[size - 2] == 0x90 &&
                    response[size - 1] == 0x00) {

                    printf("UID: ");

                    for (DWORD i = 0; i < size - 2; i++)
                        printf("%02X", response[i]);

                    printf("\n");

                } else {
                    printf("Card detected, UID unavailable.\n");
                }
            }

            SCardDisconnect(card, SCARD_LEAVE_CARD);

        } else if (present) {
            present = 0;
            printf("Card removed.\n");
        }

        Sleep(250);
    }

    SCardReleaseContext(context);
    return 0;
}
