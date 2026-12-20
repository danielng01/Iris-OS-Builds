
#define UNICODE
#define _UNICODE

#include <windows.h>
#include <shellapi.h>
#include <commdlg.h>
#include <stdio.h>
#include <wchar.h>

#define ID_SELECT 100
#define ID_STATUS 101

HWND status;
HFONT font;

DWORD runProcess(wchar_t *command, DWORD flags)
{
    STARTUPINFOW si = {0};
    PROCESS_INFORMATION pi = {0};
    DWORD result = 1;

    si.cb = sizeof(si);

    if (CreateProcessW(
        NULL, command, NULL, NULL,
        FALSE, flags, NULL, NULL, &si, &pi))
    {
        WaitForSingleObject(pi.hProcess, INFINITE);
        GetExitCodeProcess(pi.hProcess, &result);

        CloseHandle(pi.hProcess);
        CloseHandle(pi.hThread);
    }

    return result;
}

BOOL hasPython(void)
{
    wchar_t cmd[] = L"python.exe -c \"import sys\"";
    return runProcess(cmd, CREATE_NO_WINDOW) == 0;
}

BOOL hasPandoc(void)
{
    wchar_t cmd[] = L"pandoc.exe --version";
    return runProcess(cmd, CREATE_NO_WINDOW) == 0;
}

BOOL installDependencies(void)
{
    BOOL python = hasPython();
    BOOL pandoc = hasPandoc();

    if (python && pandoc)
        return TRUE;

    if (MessageBoxW(
        NULL,
        L"Python or Pandoc is missing.\n"
        L"Install missing dependencies automatically?",
        L"EPUB to TXT Setup",
        MB_YESNO | MB_ICONQUESTION) != IDYES)
        return FALSE;

    wchar_t temp[MAX_PATH];
    wchar_t bat[MAX_PATH];
    wchar_t command[32768];

    DWORD len = GetTempPathW(MAX_PATH, temp);

    if (!len || len >= MAX_PATH)
        return FALSE;

    if (!GetTempFileNameW(temp, L"edt", 0, bat))
        return FALSE;

    DeleteFileW(bat);

    if (wcslen(bat) + 4 >= MAX_PATH)
        return FALSE;

    wcscat(bat, L".bat");

    FILE *f = _wfopen(bat, L"wb");

    if (!f)
        return FALSE;

    fputs(
        "@echo off\r\n"
        "title EPUB to TXT Setup\r\n"
        "echo Checking dependencies...\r\n"
        "where winget >nul 2>&1\r\n"
        "if errorlevel 1 goto failed\r\n",
        f
    );

    if (!python)
    {
        fputs(
            "echo Installing Python...\r\n"
            "winget install --id Python.Python.3.12 "
            "-e --accept-package-agreements "
            "--accept-source-agreements\r\n"
            "if errorlevel 1 goto failed\r\n",
            f
        );
    }

    if (!pandoc)
    {
        fputs(
            "echo Installing Pandoc...\r\n"
            "winget install --id JohnMacFarlane.Pandoc "
            "-e --accept-package-agreements "
            "--accept-source-agreements\r\n"
            "if errorlevel 1 goto failed\r\n",
            f
        );
    }

    fputs(
        "echo Installation completed.\r\n"
        "exit /b 0\r\n"
        ":failed\r\n"
        "echo Installation failed.\r\n"
        "pause\r\n"
        "exit /b 1\r\n",
        f
    );

    fclose(f);

    swprintf(
        command, 32768,
        L"cmd.exe /d /c \"\"%ls\"\"",
        bat
    );

    DWORD result = runProcess(
        command, CREATE_NEW_CONSOLE
    );

    DeleteFileW(bat);

    if (result != 0)
    {
        MessageBoxW(
            NULL,
            L"Dependency installation failed.\n"
            L"Make sure WinGet is installed.",
            L"Error",
            MB_OK | MB_ICONERROR
        );

        return FALSE;
    }

    if (hasPython() && hasPandoc())
        return TRUE;

    MessageBoxW(
        NULL,
        L"Installation completed.\n"
        L"Reopen the application from Windows Explorer.\n"
        L"If necessary, sign out and sign in again.",
        L"Setup completed",
        MB_OK | MB_ICONINFORMATION
    );

    return FALSE;
}

void convert(HWND hwnd, const wchar_t *input)
{
    wchar_t output[32768];
    wchar_t command[32768];
    wchar_t message[32768];

    if (wcslen(input) >= 15000)
        return;

    wcscpy(output, input);

    wchar_t *ext = wcsrchr(output, L'.');

    if (!ext || _wcsicmp(ext, L".epub") != 0)
    {
        SetWindowTextW(status, L"Only EPUB files are supported.");
        return;
    }

    wcscpy(ext, L".txt");

    if (GetFileAttributesW(output) != INVALID_FILE_ATTRIBUTES)
    {
        if (MessageBoxW(
            hwnd, output,
            L"Overwrite existing TXT file?",
            MB_YESNO | MB_ICONQUESTION) != IDYES)
            return;
    }

    if (swprintf(
        command, 32768,
        L"pandoc.exe -f epub -t plain --wrap=none \"%ls\" -o \"%ls\"",
        input, output) < 0)
        return;

    SetWindowTextW(status, L"Converting...");
    UpdateWindow(status);

    DWORD result = runProcess(
        command, CREATE_NO_WINDOW
    );

    if (result == 0)
    {
        SetWindowTextW(
            status,
            L"Conversion completed successfully."
        );
    }
    else
    {
        SetWindowTextW(status, L"Conversion failed.");

        swprintf(
            message, 32768,
            L"Could not convert:\n%ls\n\nError code: %lu",
            input, result
        );

        MessageBoxW(
            hwnd, message,
            L"Conversion error",
            MB_OK | MB_ICONERROR
        );
    }
}

void selectFiles(HWND hwnd)
{
    wchar_t files[32768] = {0};
    OPENFILENAMEW ofn = {0};

    ofn.lStructSize = sizeof(ofn);
    ofn.hwndOwner = hwnd;
    ofn.lpstrFilter = L"EPUB Files\0*.epub\0";
    ofn.lpstrFile = files;
    ofn.nMaxFile = 32768;

    ofn.Flags =
        OFN_FILEMUSTEXIST |
        OFN_PATHMUSTEXIST |
        OFN_ALLOWMULTISELECT |
        OFN_EXPLORER |
        OFN_NOCHANGEDIR;

    if (!GetOpenFileNameW(&ofn))
        return;

    wchar_t *p = files + wcslen(files) + 1;

    if (!*p)
    {
        convert(hwnd, files);
        return;
    }

    while (*p)
    {
        wchar_t path[32768];

        if (swprintf(
            path, 32768,
            L"%ls\\%ls", files, p) >= 0)
        {
            convert(hwnd, path);
        }

        p += wcslen(p) + 1;
    }
}

LRESULT CALLBACK WindowProc(
    HWND hwnd, UINT msg, WPARAM wp, LPARAM lp)
{
    switch (msg)
    {
        case WM_CREATE:
        {
            font = CreateFontW(
                -18, 0, 0, 0,
                FW_NORMAL,
                FALSE, FALSE, FALSE,
                DEFAULT_CHARSET,
                OUT_DEFAULT_PRECIS,
                CLIP_DEFAULT_PRECIS,
                CLEARTYPE_QUALITY,
                DEFAULT_PITCH,
                L"Segoe UI"
            );

            HWND button = CreateWindowW(
                L"BUTTON",
                L"Select EPUB files",
                WS_CHILD | WS_VISIBLE | BS_PUSHBUTTON,
                100, 170, 280, 40,
                hwnd,
                (HMENU)ID_SELECT,
                NULL, NULL
            );

            status = CreateWindowW(
                L"STATIC",
                L"Ready. Waiting for EPUB files...",
                WS_CHILD | WS_VISIBLE | SS_CENTER,
                20, 230, 440, 30,
                hwnd,
                (HMENU)ID_STATUS,
                NULL, NULL
            );

            SendMessageW(
                button, WM_SETFONT,
                (WPARAM)font, TRUE
            );

            SendMessageW(
                status, WM_SETFONT,
                (WPARAM)font, TRUE
            );

            DragAcceptFiles(hwnd, TRUE);

            return 0;
        }

        case WM_PAINT:
        {
            PAINTSTRUCT ps;
            HDC dc = BeginPaint(hwnd, &ps);

            RECT rect = {20, 20, 460, 150};

            HPEN pen = CreatePen(
                PS_DASH, 1, RGB(140, 140, 140)
            );

            HGDIOBJ oldPen = SelectObject(dc, pen);

            HGDIOBJ oldBrush = SelectObject(
                dc, GetStockObject(NULL_BRUSH)
            );

            Rectangle(dc, 20, 20, 460, 150);

            SelectObject(dc, oldPen);
            SelectObject(dc, oldBrush);
            DeleteObject(pen);

            HGDIOBJ oldFont = SelectObject(dc, font);

            SetBkMode(dc, TRANSPARENT);

            DrawTextW(
                dc,
                L"Drop EPUB files here",
                -1, &rect,
                DT_CENTER |
                DT_VCENTER |
                DT_SINGLELINE
            );

            SelectObject(dc, oldFont);

            EndPaint(hwnd, &ps);

            return 0;
        }

        case WM_DROPFILES:
        {
            HDROP drop = (HDROP)wp;

            UINT count = DragQueryFileW(
                drop, 0xFFFFFFFF, NULL, 0
            );

            for (UINT i = 0; i < count; i++)
            {
                wchar_t path[32768];

                if (DragQueryFileW(drop, i, NULL, 0) < 32768 &&
                    DragQueryFileW(drop, i, path, 32768))
                {
                    convert(hwnd, path);
                }
            }

            DragFinish(drop);

            return 0;
        }

        case WM_COMMAND:
        {
            if (LOWORD(wp) == ID_SELECT)
                selectFiles(hwnd);

            return 0;
        }

        case WM_DESTROY:
        {
            DragAcceptFiles(hwnd, FALSE);
            DeleteObject(font);
            PostQuitMessage(0);

            return 0;
        }
    }

    return DefWindowProcW(hwnd, msg, wp, lp);
}

int WINAPI WinMain(
    HINSTANCE instance,
    HINSTANCE prev,
    LPSTR args,
    int show)
{
    if (!installDependencies())
        return 0;

    WNDCLASSW wc = {0};

    wc.lpfnWndProc = WindowProc;
    wc.hInstance = instance;
    wc.lpszClassName = L"EPUBtoTXT";
    wc.hCursor = LoadCursorW(NULL, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);

    if (!RegisterClassW(&wc))
        return 1;

    HWND hwnd = CreateWindowW(
        wc.lpszClassName,
        L"EPUB to TXT Converter",
        WS_OVERLAPPED |
        WS_CAPTION |
        WS_SYSMENU |
        WS_MINIMIZEBOX,
        CW_USEDEFAULT,
        CW_USEDEFAULT,
        496, 310,
        NULL, NULL,
        instance, NULL
    );

    if (!hwnd)
        return 1;

    ShowWindow(hwnd, show);
    UpdateWindow(hwnd);

    MSG msg;

    while (GetMessageW(&msg, NULL, 0, 0) > 0)
    {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }

    return 0;
}
