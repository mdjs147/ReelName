// Minimal Windows x64 launcher for the embedded, isolated CPython runtime.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <cstdio>
#include <string>
#include <vector>

int wmain(int argc, wchar_t **argv) {
    std::wstring exe(32768, L'\0');
    DWORD len = GetModuleFileNameW(nullptr, exe.data(), static_cast<DWORD>(exe.size()));
    if (!len || len >= exe.size()) return 1;
    exe.resize(len);
    std::wstring dir = exe.substr(0, exe.find_last_of(L"\\/")) + L"\\runtime\\";
    std::wstring py = dir + L"python\\python.exe", dll = dir + L"python\\python312.dll";
    std::wstring entry = dir + L"cli.py";
    if (!SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32 | LOAD_LIBRARY_SEARCH_USER_DIRS) ||
            !AddDllDirectory((dir + L"python").c_str())) return 1;
    HMODULE lib = LoadLibraryExW(dll.c_str(), nullptr,
        LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    using Main = int(__cdecl *)(int, wchar_t **);
    Main mainPy = lib ? reinterpret_cast<Main>(GetProcAddress(lib, "Py_Main")) : nullptr;
    if (!mainPy) {
        std::fwprintf(stderr, L"Unable to load the bundled Python runtime. Extract the entire archive.\n");
        return 1;
    }
    std::wstring isolated = L"-I", noCache = L"-B", unbuffered = L"-u", extra = L"-X", utf8 = L"utf8";
    std::vector<wchar_t *> args = {py.data(), isolated.data(), noCache.data(), unbuffered.data(),
                                  extra.data(), utf8.data(), entry.data()};
    args.insert(args.end(), argv + 1, argv + argc);
    args.push_back(nullptr);
    return mainPy(static_cast<int>(args.size() - 1), args.data());
}
