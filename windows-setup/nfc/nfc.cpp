
#include <windows.h>
#include <winscard.h>
#include <iostream>
#include <iomanip>
#include <string>
#include <vector>

#pragma comment(lib, "Winscard.lib")

int main() {
    SCARDCONTEXT context;

    LONG result = SCardEstablishContext(
        SCARD_SCOPE_USER,
        nullptr,
        nullptr,
        &context
    );

    if (result != SCARD_S_SUCCESS) {
        std::cerr << "Smart card service unavailable.\n";
        return 1;
    }

    DWORD length = 0;

    result = SCardListReadersA(
        context, nullptr, nullptr, &length
    );

    if (result != SCARD_S_SUCCESS || length == 0) {
        std::cerr << "No NFC readers found.\n";
        SCardReleaseContext(context);
        return 1;
    }

    std::vector<char> buffer(length);

    result = SCardListReadersA(
        context, nullptr, buffer.data(), &length
    );

    if (result != SCARD_S_SUCCESS) {
        SCardReleaseContext(context);
        return 1;
    }

    std::string reader;

    for (const char* p = buffer.data(); *p;
         p += strlen(p) + 1) {

        std::cout << "Found: " << p << "\n";

        std::string name(p);

        if (name.find("Contactless") != std::string::npos ||
            name.find("NFC") != std::string::npos) {
            reader = name;
        }
    }

    if (reader.empty()) {
        std::cerr << "Contactless reader not found.\n";
        SCardReleaseContext(context);
        return 1;
    }

    std::cout << "\nUsing: " << reader << "\n";
    std::cout << "Waiting for NFC card...\n\n";

    bool cardPresent = false;

    while (true) {
        SCARDHANDLE card;
        DWORD protocol;

        result = SCardConnectA(
            context,
            reader.c_str(),
            SCARD_SHARE_SHARED,
            SCARD_PROTOCOL_T0 | SCARD_PROTOCOL_T1,
            &card,
            &protocol
        );

        if (result == SCARD_S_SUCCESS) {

            if (!cardPresent) {
                cardPresent = true;

                BYTE command[] = {
                    0xFF, 0xCA, 0x00, 0x00, 0x00
                };

                BYTE response[256];
                DWORD responseLength = sizeof(response);

                const SCARD_IO_REQUEST* pci =
                    protocol == SCARD_PROTOCOL_T0
                    ? SCARD_PCI_T0
                    : SCARD_PCI_T1;

                result = SCardTransmit(
                    card,
                    pci,
                    command,
                    sizeof(command),
                    nullptr,
                    response,
                    &responseLength
                );

                if (result == SCARD_S_SUCCESS &&
                    responseLength >= 2 &&
                    response[responseLength - 2] == 0x90 &&
                    response[responseLength - 1] == 0x00) {

                    std::cout << "Card UID: ";

                    for (DWORD i = 0;
                         i < responseLength - 2; i++) {

                        std::cout << std::hex
                                  << std::uppercase
                                  << std::setw(2)
                                  << std::setfill('0')
                                  << (int)response[i];
                    }

                    std::cout << std::dec << "\n";

                } else {
                    std::cout
                        << "Card detected. UID unavailable.\n";
                }
            }

            SCardDisconnect(card, SCARD_LEAVE_CARD);

        } else {
            if (cardPresent) {
                std::cout << "Card removed.\n";
                cardPresent = false;
            }
        }

        Sleep(250);
    }

    SCardReleaseContext(context);
    return 0;
}
