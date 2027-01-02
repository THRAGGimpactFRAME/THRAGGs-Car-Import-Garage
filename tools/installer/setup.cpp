// setup.cpp: one source, two programs (made by pack.py).
//   setup program (with the packed files at its end): installs or updates the launcher. No admin rights, no code from outside, only Windows' own functions.
//   "THRAGGs Car Import Garage.exe" (compiled with STARTER, stands in the installed folder): starts the launcher; with /uninstall it removes it.
// Never a half new program: everything is unpacked into <folder>\.setup\new and checked first; then whole folders change places by renaming. .setup\journal.txt says how far that is,
// so that the setup program or the start of the launcher finishes it after a stop or a power cut.
// /UPDATE (from the button in the launcher): waits until the launcher in /D= is closed, installs without a window and starts the launcher again; only a failure shows a message.
// Switches: /S silent, /D=<folder>, /NOSHORTCUTS, /NOREGISTRY, /DRYRUN (only says what shortcuts and registry would get), /NOSTART; with /uninstall also /DELETECARS and /TAKEOUT
#define UNICODE
#define _UNICODE
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <windowsx.h>
#include <commctrl.h>
#include <shellapi.h>
#include <shlobj.h>
#include <shobjidl.h>
#include <propkey.h>
#include <propvarutil.h>
#include <tlhelp32.h>
#include <bcrypt.h>
#include <compressapi.h>
#include <dwmapi.h>
#include <uxtheme.h>
#include <objidl.h>
#include <algorithm>
#include <gdiplus.h>
#include <atomic>
#include <functional>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <thread>
#include <vector>
using std::wstring; using std::string; using std::vector;
typedef unsigned long long u64;

static const wchar_t* NAME = L"THRAGG's Car Import Garage";
static const wchar_t* FOLDERNAME = L"THRAGGs Car Import Garage";      // without the apostrophe: folders and the program
static const wchar_t* EXE = L"THRAGGs Car Import Garage.exe";
static const wchar_t* KEY = L"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\THRAGGsCarImportGarage";
static const wchar_t* APPID = L"RealCarBodies.CarLauncher";     // the same as in launcher/app.py, so that the window and a pinned icon belong together
static const wchar_t* LIST = L"tools\\installed-files.txt";
static const u64 LATER = 2ull << 30;                            // what the first setup of the launcher needs
struct Stop { wstring text; };                                   // a sentence for the user

// ---------- packed things ----------
static wstring wide(const string& s) { int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), 0, 0); wstring w(n, 0); MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), &w[0], n); return w; }
static string utf8(const wstring& s) { int n = WideCharToMultiByte(CP_UTF8, 0, s.data(), (int)s.size(), 0, 0, 0, 0); string w(n, 0); WideCharToMultiByte(CP_UTF8, 0, s.data(), (int)s.size(), &w[0], n, 0, 0); return w; }
static wstring lng(const wstring& p) { return p.rfind(L"\\\\", 0) == 0 ? p : L"\\\\?\\" + p; }
static wstring back(wstring p) { std::replace(p.begin(), p.end(), L'/', L'\\'); return p; }
static wstring low(wstring p) { CharLowerBuffW(&p[0], (DWORD)p.size()); return p; }
static bool under(const wstring& p, const wstring& dir) { wstring a = low(p), b = low(dir); while (!b.empty() && b.back() == L'\\') b.pop_back(); return !b.empty() && (a == b || (a.size() > b.size() && a.compare(0, b.size(), b) == 0 && a[b.size()] == L'\\')); }
static DWORD attr(const wstring& p) { return GetFileAttributesW(lng(p).c_str()); }
static bool exists(const wstring& p) { return attr(p) != INVALID_FILE_ATTRIBUTES; }
static bool isDir(const wstring& p) { DWORD a = attr(p); return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY); }
static bool isFile(const wstring& p) { DWORD a = attr(p); return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY); }
static wstring parent(const wstring& p) { size_t i = p.find_last_of(L'\\'); return i == wstring::npos ? L"" : p.substr(0, i); }
static wstring env(const wchar_t* n) { wchar_t b[32768]; DWORD k = GetEnvironmentVariableW(n, b, 32768); return k && k < 32768 ? wstring(b, k) : L""; }
static wstring reason(DWORD e) { wchar_t* b = 0; FormatMessageW(FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, 0, e, MAKELANGID(LANG_ENGLISH, SUBLANG_ENGLISH_US), (LPWSTR)&b, 0, 0); if (!b) FormatMessageW(FORMAT_MESSAGE_ALLOCATE_BUFFER | FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, 0, e, 0, (LPWSTR)&b, 0, 0); wstring t = b ? b : L""; LocalFree(b); while (!t.empty() && iswspace(t.back())) t.pop_back(); return t + L" (" + std::to_wstring(e) + L")"; }
static wstring gb(u64 n) { wchar_t b[40]; if (n >= 10ull << 30) swprintf(b, 40, L"%.0f GB", n / 1073741824.); else if (n >= 1ull << 30) swprintf(b, 40, L"%.1f GB", n / 1073741824.); else swprintf(b, 40, L"%.0f MB", n / 1048576.); return b; }
static void mkdirs(const wstring& p) { if (p.size() < 4 || isDir(p)) return; mkdirs(parent(p)); if (!CreateDirectoryW(lng(p).c_str(), 0) && GetLastError() != ERROR_ALREADY_EXISTS) throw Stop{ L"The folder " + p + L" can't be made: " + reason(GetLastError()) }; }
static wstring self() { wchar_t b[32768]; GetModuleFileNameW(0, b, 32768); return b; }
static void say(const wstring& t) { HANDLE h = GetStdHandle(STD_OUTPUT_HANDLE); if (h && h != INVALID_HANDLE_VALUE) { string s = utf8(t) + "\r\n"; DWORD n; WriteFile(h, s.data(), (DWORD)s.size(), &n, 0); } }
struct File { HANDLE h; File(HANDLE x) : h(x) {} ~File() { if (h != INVALID_HANDLE_VALUE) CloseHandle(h); } operator HANDLE() { return h; } bool ok() { return h != INVALID_HANDLE_VALUE; } };
static bool readAll(const wstring& p, string& out) {
    File f(CreateFileW(lng(p).c_str(), GENERIC_READ, 7, 0, OPEN_EXISTING, 0, 0)); LARGE_INTEGER n; if (!f.ok() || !GetFileSizeEx(f, &n) || n.QuadPart > 64 << 20) return false;
    out.resize((size_t)n.QuadPart); DWORD k = 0; return out.empty() || (ReadFile(f, &out[0], (DWORD)out.size(), &k, 0) && k == out.size());
}
static void writeSafe(const wstring& p, const string& d) {     // whole or not at all, also in a power cut
    wstring t = p + L".new"; { File f(CreateFileW(lng(t).c_str(), GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0)); DWORD k; if (!f.ok() || !WriteFile(f, d.data(), (DWORD)d.size(), &k, 0) || !FlushFileBuffers(f)) throw Stop{ L"The file " + p + L" can't be written: " + reason(GetLastError()) }; }
    if (!MoveFileExW(lng(t).c_str(), lng(p).c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) throw Stop{ L"The file " + p + L" can't be written: " + reason(GetLastError()) };
}
static vector<string> split(const string& s, char c) { vector<string> r; size_t a = 0; for (;;) { size_t b = s.find(c, a); r.push_back(s.substr(a, b == string::npos ? b : b - a)); if (b == string::npos) return r; a = b + 1; } }
static vector<vector<string>> table(const string& s) { vector<vector<string>> r; for (auto l : split(s, '\n')) { if (!l.empty() && l.back() == '\r') l.pop_back(); if (!l.empty()) r.push_back(split(l, '\t')); } return r; }
static bool safe(const wstring& r) {      // a path that stays inside the folder
    if (r.empty() || r[0] == L'\\' || r[0] == L'/' || r.find(L':') != wstring::npos) return false;
    size_t a = 0; wstring p = back(r); for (;;) { size_t b = p.find(L'\\', a); wstring x = p.substr(a, b == wstring::npos ? b : b - a); if (x.empty() || x == L"." || x == L"..") return false; if (b == wstring::npos) return true; a = b + 1; }
}

// ---------- deleting: never through a link into another folder, never changing the original of a hard link ----------
static bool dropOne(const wstring& p, bool dir) {
    File f(CreateFileW(lng(p).c_str(), DELETE, 7, 0, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT | (dir ? FILE_FLAG_BACKUP_SEMANTICS : 0), 0));
    if (!f.ok()) return GetLastError() == ERROR_FILE_NOT_FOUND || GetLastError() == ERROR_PATH_NOT_FOUND;
    struct { DWORD flags; } i = { 1 | 2 | 0x10 };                 // delete, at once, also when "read only" is set
    if (SetFileInformationByHandle(f, (FILE_INFO_BY_HANDLE_CLASS)21, &i, sizeof i)) return true;
    FILE_DISPOSITION_INFO d = { TRUE }; return SetFileInformationByHandle(f, FileDispositionInfo, &d, sizeof d) != 0;
}
static bool dropTree(const wstring& p, vector<wstring>* left = 0) {
    DWORD a = attr(p); if (a == INVALID_FILE_ATTRIBUTES) return true; bool ok = true;
    if ((a & FILE_ATTRIBUTE_DIRECTORY) && !(a & FILE_ATTRIBUTE_REPARSE_POINT)) {
        WIN32_FIND_DATAW d; HANDLE h = FindFirstFileW(lng(p + L"\\*").c_str(), &d); vector<wstring> in;
        if (h != INVALID_HANDLE_VALUE) { do { wstring n = d.cFileName; if (n != L"." && n != L"..") in.push_back(n); } while (FindNextFileW(h, &d)); FindClose(h); }
        for (auto& n : in) ok &= dropTree(p + L"\\" + n, left);
    }
    if (ok) for (int k = 0; !(ok = dropOne(p, a & FILE_ATTRIBUTE_DIRECTORY)) && k < 10; k++) Sleep(100);
    if (!ok && left && !(a & FILE_ATTRIBUTE_DIRECTORY)) left->push_back(p);
    return ok;
}
static bool emptyDir(const wstring& p) { WIN32_FIND_DATAW d; HANDLE h = FindFirstFileW(lng(p + L"\\*").c_str(), &d); if (h == INVALID_HANDLE_VALUE) return false; bool e = true; do { wstring n = d.cFileName; if (n != L"." && n != L"..") e = false; } while (e && FindNextFileW(h, &d)); FindClose(h); return e; }
static u64 sizeOf(const wstring& p) {
    WIN32_FIND_DATAW d; HANDLE h = FindFirstFileW(lng(p + L"\\*").c_str(), &d); u64 s = 0; if (h == INVALID_HANDLE_VALUE) return 0;
    do { wstring n = d.cFileName; if (n == L"." || n == L".." || (d.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)) continue; if (d.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) s += sizeOf(p + L"\\" + n); else s += ((u64)d.nFileSizeHigh << 32) + d.nFileSizeLow; } while (FindNextFileW(h, &d)); FindClose(h); return s;
}

// ---------- is the launcher open? every program that runs out of this folder counts ----------
static wstring openIn(const wstring& dir) {
    HANDLE s = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0); PROCESSENTRY32W e = { sizeof e }; wstring found; wstring me = low(self());
    for (BOOL ok = Process32FirstW(s, &e); ok && found.empty(); ok = Process32NextW(s, &e)) {
        if (e.th32ProcessID == GetCurrentProcessId()) continue; HANDLE p = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, e.th32ProcessID); if (!p) continue;
        wchar_t b[32768]; DWORD n = 32768; if (QueryFullProcessImageNameW(p, 0, b, &n) && under(b, dir)) found = b; CloseHandle(p);
    }
    CloseHandle(s); return found;
}
static void closedOrStop(const wstring& dir) { for (int k = 0; ; k++) { if (openIn(dir).empty()) return; if (k == 6) throw Stop{ L"The launcher is open. Close it first, then try again." }; Sleep(250); } }
static HANDLE only() { HANDLE m = CreateMutexW(0, FALSE, L"Local\\THRAGGsCarImportGarage.Setup"); if (m && GetLastError() == ERROR_ALREADY_EXISTS) { CloseHandle(m); return 0; } return m; }

// ---------- the exchange of the folders ----------
#ifdef TESTING
static wstring testStop; static int testAt = -1;                 // /TESTSTOP=<place>:<n>: ends the program like a power cut
static void maybeStop(const wchar_t* place, int n) { if (testStop == place && testAt == n) TerminateProcess(GetCurrentProcess(), 99); }
#else
#define maybeStop(a, b) ((void)0)
#endif
static bool moveIt(const wstring& a, const wstring& b) {
    for (int k = 0; k < 40; k++) { if (MoveFileExW(lng(a).c_str(), lng(b).c_str(), MOVEFILE_WRITE_THROUGH)) return true; DWORD e = GetLastError(); if (e != ERROR_ACCESS_DENIED && e != ERROR_SHARING_VIOLATION && e != ERROR_LOCK_VIOLATION) return false; Sleep(250); }
    return false;
}
struct Journal { string phase; vector<std::pair<bool, wstring>> units; vector<wstring> once, dirs, gone; };
static wstring journalFile(const wstring& dir) { return dir + L"\\.setup\\journal.txt"; }
static void save(const wstring& dir, const Journal& j) {
    string s = "phase\t" + j.phase + "\n"; for (auto& u : j.units) s += string("unit\t") + (u.first ? "1" : "0") + "\t" + utf8(u.second) + "\n";
    for (auto& x : j.once) s += "once\t" + utf8(x) + "\n"; for (auto& x : j.dirs) s += "dir\t" + utf8(x) + "\n"; for (auto& x : j.gone) s += "gone\t" + utf8(x) + "\n"; writeSafe(journalFile(dir), s + "end\n");
}
static bool load(const wstring& dir, Journal& j) {
    string s; if (!readAll(journalFile(dir), s)) return false; bool end = false;
    for (auto& r : table(s)) {
        if (r[0] == "end") end = true; else if (r.size() < 2) return false; else if (r[0] == "phase") j.phase = r[1];
        else { wstring p = wide(r.back()); if (!safe(p)) return false; if (r[0] == "unit" && r.size() == 3) j.units.push_back({ r[1] == "1", p }); else if (r[0] == "once") j.once.push_back(p); else if (r[0] == "dir") j.dirs.push_back(p); else if (r[0] == "gone") j.gone.push_back(p); }
    }
    return end;
}
static void undoSwap(const wstring& dir, Journal& j) {
    wstring O = dir + L"\\.setup\\old\\", N = dir + L"\\.setup\\new\\"; j.phase = "back"; save(dir, j); bool ok = true;
    for (size_t i = j.units.size(); i--;) {
        auto& u = j.units[i]; wstring x = dir + L"\\" + u.second, o = O + u.second, n = N + u.second; if (u.first && !exists(o)) continue;
        if (exists(x) && !exists(n)) { mkdirs(parent(n)); ok &= moveIt(x, n); } if (u.first && !exists(x)) ok &= moveIt(o, x);
    }
    if (!ok) throw Stop{ L"A file of the launcher is held by another program. Restart Windows, then start this again: it goes on where it stopped." };
}
static void doSwap(const wstring& dir, Journal& j) {            // can be called again at any point
    wstring O = dir + L"\\.setup\\old\\", N = dir + L"\\.setup\\new\\"; int step = 0;
    for (auto& u : j.units) {
        wstring x = dir + L"\\" + u.second, o = O + u.second, n = N + u.second; if (!exists(n)) continue; mkdirs(parent(x)); mkdirs(parent(o));
        maybeStop(L"swap", step++); bool ok;
        if (isFile(x) && CopyFileW(lng(x).c_str(), lng(o).c_str(), FALSE) && MoveFileExW(lng(n).c_str(), lng(x).c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) { maybeStop(L"swap", step++); continue; }      // a single file in one go: there is always one to start
        if (isFile(x)) dropOne(o, false); ok = !exists(x) || moveIt(x, o); maybeStop(L"swap", step++); ok = ok && moveIt(n, x);
        if (!ok) { DWORD e = GetLastError(); wstring what = u.second; undoSwap(dir, j); dropTree(dir + L"\\.setup"); throw Stop{ L"Nothing was changed: \"" + what + L"\" is held by another program. Close it, then try again. " + reason(e) }; }
    }
    for (auto& r : j.once) { wstring x = dir + L"\\" + r, n = N + r; if (!exists(n)) continue; mkdirs(parent(x)); if (exists(x)) dropOne(n, false); else moveIt(n, x); }
    for (auto& r : j.dirs) mkdirs(dir + L"\\" + r);
    maybeStop(L"swap", 900); j.phase = "clean"; save(dir, j); maybeStop(L"swap", 901);
}
static void tidy(const wstring& dir, Journal& j) {               // the new program is in place: the old one goes
    for (auto& r : j.gone) { dropOne(dir + L"\\" + r, false); for (wstring d = parent(dir + L"\\" + r); under(d, dir) && low(d) != low(dir) && emptyDir(d); d = parent(d)) if (!RemoveDirectoryW(lng(d).c_str())) break; }
    wstring s = dir + L"\\.setup"; dropTree(s + L"\\old"); dropTree(s + L"\\new"); dropTree(s);
}
static bool recover(const wstring& dir) {                        // after a stop or a power cut. true = something was finished or put back
    wstring s = dir + L"\\.setup"; if (!isDir(s)) return false; Journal j;
    if (!load(dir, j) || j.phase == "unpack") { dropTree(s); return true; }      // the program was not touched yet
    closedOrStop(dir); if (j.phase == "back") { undoSwap(dir, j); dropTree(s); return true; }
    if (j.phase == "swap") doSwap(dir, j); tidy(dir, j); return true;
}

// ---------- the packed files at the end of the setup program ----------
struct Sha { BCRYPT_ALG_HANDLE a = 0; BCRYPT_HASH_HANDLE h = 0; Sha() { BCryptOpenAlgorithmProvider(&a, BCRYPT_SHA256_ALGORITHM, 0, 0); BCryptCreateHash(a, &h, 0, 0, 0, 0, 0); } ~Sha() { BCryptDestroyHash(h); BCryptCloseAlgorithmProvider(a, 0); } void add(const void* p, size_t n) { BCryptHashData(h, (PUCHAR)p, (ULONG)n, 0); } string hex() { UCHAR d[32]; BCryptFinishHash(h, d, 32, 0); string s; char b[3]; for (UCHAR c : d) { sprintf_s(b, "%02x", c); s += b; } return s; } };
struct Item { u64 size, time; string sha; wstring path; bool once; };
struct Block { u64 at; DWORD packed, big; };
struct Pack {
    File f{ INVALID_HANDLE_VALUE }; vector<Item> items; vector<Block> blocks; vector<wstring> units, dirs; wstring version; u64 total = 0; DECOMPRESSOR_HANDLE z = 0;
    static Stop broken() { return Stop{ L"This setup program is damaged or not complete. Please download it again." }; }
    void get(u64 at, void* to, DWORD n) { LARGE_INTEGER p; p.QuadPart = at; DWORD k; if (!SetFilePointerEx(f, p, 0, FILE_BEGIN) || !ReadFile(f, to, n, &k, 0) || k != n) throw broken(); }
    void inflate(vector<char>& in, vector<char>& out) { SIZE_T n = 0; if (!Decompress(z, in.data(), in.size(), out.data(), out.size(), &n) || n != out.size()) throw broken(); }
    void open() {
        f.h = CreateFileW(self().c_str(), GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, 0, 0); LARGE_INTEGER n; if (!f.ok() || !GetFileSizeEx(f, &n)) throw broken(); u64 end = n.QuadPart;
        char head[4096]; get(0, head, 4096); auto nt = (IMAGE_NT_HEADERS64*)(head + ((IMAGE_DOS_HEADER*)head)->e_lfanew); auto& c = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_SECURITY]; if (c.VirtualAddress && c.VirtualAddress < end) end = c.VirtualAddress;      // a signature stands behind the packed files
        struct Foot { char magic[8]; u64 at, packed, big; char sha[64]; } t; bool ok = false; for (int k = 0; k < 16 && !ok; k++) { get(end - sizeof t - k, &t, sizeof t); ok = !memcmp(t.magic, "3DCILPK1", 8); }
        if (!ok || t.packed > 64 << 20 || t.big > 64 << 20 || t.at + t.packed > end) throw broken(); if (!CreateDecompressor(COMPRESS_ALGORITHM_LZMS, 0, &z)) throw Stop{ L"This Windows is too old. The launcher needs Windows 10 or 11 (64 bit)." };
        vector<char> a((size_t)t.packed), b((size_t)t.big); get(t.at, a.data(), (DWORD)a.size()); Sha s; s.add(a.data(), a.size()); if (s.hex() != string(t.sha, 64)) throw broken(); inflate(a, b);
        for (auto& r : table(string(b.data(), b.size()))) {
            const string& k = r[0]; if (k == "V") version = wide(r[1]); else if (k == "B") blocks.push_back({ std::stoull(r[1]), (DWORD)std::stoul(r[2]), (DWORD)std::stoul(r[3]) }); else if (k == "U") units.push_back(back(wide(r[1]))); else if (k == "D") dirs.push_back(back(wide(r[1])));
            else if (k == "F" || k == "O") { Item i{ std::stoull(r[1]), std::stoull(r[2]), r[3], back(wide(r[4])), k == "O" }; if (!safe(i.path)) throw broken(); total += i.size; items.push_back(i); }
        }
        if (items.empty() || units.empty()) throw broken();
    }
    void unpack(const wstring& to, const std::function<bool(double)>& tell) {
        vector<char> in, out; size_t b = 0, at = 0; u64 done = 0; int n = 0;
        for (auto& i : items) {
            wstring p = to + L"\\" + i.path; mkdirs(parent(p)); File w(CreateFileW(lng(p).c_str(), GENERIC_WRITE, 0, 0, CREATE_ALWAYS, 0, 0)); if (!w.ok()) throw Stop{ L"The file " + p + L" can't be written: " + reason(GetLastError()) };
            Sha s; for (u64 left = i.size; left;) {
                if (at == out.size()) { if (b == blocks.size()) throw broken(); in.resize(blocks[b].packed); out.resize(blocks[b].big); get(blocks[b].at, in.data(), blocks[b].packed); inflate(in, out); b++; at = 0; }
                DWORD k = (DWORD)std::min<u64>(left, std::min<size_t>(out.size() - at, 1 << 20)), did; s.add(&out[at], k); if (!WriteFile(w, &out[at], k, &did, 0) || did != k) throw Stop{ GetLastError() == ERROR_DISK_FULL ? L"The disk is full." : L"The file " + p + L" can't be written: " + reason(GetLastError()) }; at += k; left -= k; done += k;
                if (!tell((double)done / total)) throw Stop{ L"" };
            }
            if (s.hex() != i.sha) throw broken(); FILETIME t = { (DWORD)i.time, (DWORD)(i.time >> 32) }; SetFileTime(w, 0, 0, &t); FlushFileBuffers(w); maybeStop(L"unpack", n++);
        }
    }
};

// ---------- which folder ----------
static wstring drive(const wstring& p) { return p.substr(0, 3); }
static u64 room(const wstring& p) { ULARGE_INTEGER f = {}; GetDiskFreeSpaceExW(drive(p).c_str(), &f, 0, 0); return f.QuadPart; }
static bool goodDisk(const wstring& root) { wchar_t fs[40] = L""; return GetDriveTypeW(root.c_str()) == DRIVE_FIXED && GetVolumeInformationW(root.c_str(), 0, 0, 0, 0, 0, fs, 40) && !_wcsicmp(fs, L"NTFS"); }
static bool ours(const wstring& d) { return isFile(d + L"\\" + LIST) || isFile(journalFile(d)); }
static bool kept(const wstring& d) { return isFile(d + L"\\plugin\\modded_bodies.txt") && isDir(d + L"\\cars") && !isFile(d + L"\\launcher\\app.py") && !exists(d + L"\\src\\vehicle-forge"); }      // the cars and settings that an uninstall left
static wstring tidyPath(wstring p) {
    p = back(p); while (!p.empty() && (iswspace(p.back()) || p.back() == L'"')) p.pop_back(); while (!p.empty() && (iswspace(p[0]) || p[0] == L'"')) p.erase(0, 1); wchar_t b[32768]; DWORD n = p.empty() ? 0 : GetFullPathNameW(p.c_str(), 32768, b, 0); wstring r = n && n < 32768 ? b : p; while (r.size() > 3 && r.back() == L'\\') r.pop_back(); return r;
}
// the folder that is really used: a folder with other things in it gets a new one inside. Throws a sentence when it does not work
static wstring goodFolder(const wstring& typed) {
    wstring raw = back(typed); while (!raw.empty() && (iswspace(raw[0]) || raw[0] == L'"')) raw.erase(0, 1);
    if (raw.rfind(L"\\\\", 0) == 0) throw Stop{ L"A folder on the network does not work. Choose a folder on this PC." }; if (raw.size() < 3 || !iswalpha(raw[0]) || raw[1] != L':' || raw[2] != L'\\') throw Stop{ L"Choose a folder with its drive, such as D:\\" + wstring(FOLDERNAME) + L"." };
    wstring d = tidyPath(raw); if (!goodDisk(drive(d))) throw Stop{ GetDriveTypeW(drive(d).c_str()) == DRIVE_FIXED ? L"This disk is not formatted with NTFS. The launcher needs an NTFS disk." : L"Choose a folder on a disk that is built into this PC." };
    bool mine = ours(d) || kept(d); if (!mine && isDir(d) && (d.size() == 3 || !emptyDir(d))) { wstring n = d + (d.back() == L'\\' ? L"" : L"\\") + FOLDERNAME; if (isDir(n) && !emptyDir(n) && !ours(n) && !kept(n)) throw Stop{ L"There is already another folder " + n + L". Choose an empty folder." }; d = n; mine = ours(d) || kept(d); }
    if (isFile(d)) throw Stop{ L"This is a file. Choose a folder." };
    for (auto k : { L"ProgramFiles", L"ProgramFiles(x86)", L"ProgramW6432", L"SystemRoot", L"ProgramData" }) { wstring e = env(k); if (!e.empty() && under(d, e)) throw Stop{ L"Windows protects this folder, and the launcher has to write into its own. Choose another one, such as " + drive(d) + FOLDERNAME + L"." }; }
    for (auto k : { L"OneDrive", L"OneDriveConsumer", L"OneDriveCommercial" }) { wstring e = env(k); if (!e.empty() && under(d, e)) throw Stop{ L"This folder belongs to OneDrive, which would upload all your cars. Choose another one." }; }
    for (wstring p = d; p.size() > 3; p = parent(p)) if (isFile(p + L"\\larp.exe") || isFile(p + L"\\larp_runtime.dll") || isFile(p + L"\\packs.rpf")) throw Stop{ L"This is the folder of LMB or of the game. The launcher needs a folder of its own." };
    for (wstring p = d; p.size() > 3; p = parent(p)) { DWORD a = GetFileAttributesW(lng(p).c_str()); if (a != INVALID_FILE_ATTRIBUTES && a & FILE_ATTRIBUTE_REPARSE_POINT) throw Stop{ L"This folder is only a link, or it belongs to a cloud drive. Choose a normal folder." }; }
    if (d.find_first_of(L"%;'!^&") != wstring::npos) throw Stop{ L"The name of this folder has one of the characters % ; ' ! ^ & in it. Choose another one." };
    DWORD far_ = 0, fn = 4; RegGetValueW(HKEY_LOCAL_MACHINE, L"SYSTEM\\CurrentControlSet\\Control\\FileSystem", L"LongPathsEnabled", RRF_RT_REG_DWORD, 0, &far_, &fn);      // the launcher makes names of up to 195 letters in its folder; most PCs stop at 260
    if (!mine && d.size() > (far_ ? 160u : 60u)) throw Stop{ L"The name of this folder is too long. Choose a shorter one (60 letters at most)." };
    wstring first; for (wstring p = d; p.size() > 3 && !exists(p); p = parent(p)) first = p;      // can this user write here? What is made for the test goes away again
    bool ok; try { mkdirs(d); wstring t = d + L"\\.setup-test"; { File f(CreateFileW(lng(t).c_str(), GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_FLAG_DELETE_ON_CLOSE, 0)); ok = f.ok(); } }
    catch (Stop&) { ok = false; }
    if (!first.empty()) for (wstring p = d; under(p, first); p = parent(p)) RemoveDirectoryW(lng(p).c_str());
    if (!ok) throw Stop{ L"You may not write into this folder. Choose another one." }; return d;
}
static wstring regText(const wchar_t* name) { wchar_t b[4096]; DWORD n = sizeof b; return RegGetValueW(HKEY_CURRENT_USER, KEY, name, RRF_RT_REG_SZ, 0, b, &n) == ERROR_SUCCESS ? b : L""; }
static wstring firstChoice() {
    wstring was = regText(L"InstallLocation"); if (!was.empty() && ours(was)) return was; vector<std::pair<u64, wstring>> v;
    for (wchar_t c = L'A'; c <= L'Z'; c++) { wstring r = wstring(1, c) + L":\\"; if (goodDisk(r)) v.push_back({ room(r), r }); } std::sort(v.rbegin(), v.rend());
    for (auto& x : v) try { return goodFolder(x.second + FOLDERNAME); } catch (Stop&) {}
    return env(L"LOCALAPPDATA") + L"\\Programs\\" + FOLDERNAME;
}

// ---------- shortcuts and the entry in Windows' list of apps ----------
struct Options { bool silent = false, shortcuts = true, desktop = true, registry = true, dry = false, start = true, keep = true, out = false; wstring dir; };
static wstring known(REFKNOWNFOLDERID id) { PWSTR p = 0; wstring r; if (SUCCEEDED(SHGetKnownFolderPath(id, 0, 0, &p))) r = p; CoTaskMemFree(p); return r; }
static vector<wstring> linkFiles(bool desktop) { vector<wstring> v{ known(FOLDERID_Programs) + L"\\" + NAME + L".lnk" }; if (desktop) v.push_back(known(FOLDERID_Desktop) + L"\\" + NAME + L".lnk"); return v; }
static wstring linkTarget(const wstring& lnk) { IShellLinkW* s = 0; wstring r; if (FAILED(CoCreateInstance(CLSID_ShellLink, 0, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&s)))) return r; IPersistFile* f = 0; if (SUCCEEDED(s->QueryInterface(&f))) { wchar_t b[1024] = L""; if (SUCCEEDED(f->Load(lnk.c_str(), STGM_READ)) && SUCCEEDED(s->GetPath(b, 1024, 0, SLGP_RAWPATH))) r = b; f->Release(); } s->Release(); return r; }
static void shortcuts(const wstring& dir, const Options& o) {
    if (!o.shortcuts) return;
    for (auto& f : linkFiles(o.desktop)) {
        say(L"shortcut " + f + L" -> " + dir + L"\\" + EXE + L" | starts in " + dir + L" | icon: the program's own | AppUserModelID " + APPID); if (o.dry) continue;
        IShellLinkW* s = 0; if (FAILED(CoCreateInstance(CLSID_ShellLink, 0, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&s)))) continue; s->SetPath((dir + L"\\" + EXE).c_str()); s->SetWorkingDirectory(dir.c_str()); s->SetIconLocation((dir + L"\\" + EXE).c_str(), 0); s->SetDescription(L"Turns a GTA 5 car file into a car for GTA 6");
        IPropertyStore* ps = 0; if (SUCCEEDED(s->QueryInterface(&ps))) { PROPVARIANT v; if (SUCCEEDED(InitPropVariantFromString(APPID, &v))) { ps->SetValue(PKEY_AppUserModel_ID, v); PropVariantClear(&v); } ps->Commit(); ps->Release(); }
        IPersistFile* p = 0; if (SUCCEEDED(s->QueryInterface(&p))) { if (FAILED(p->Save(f.c_str(), TRUE))) say(L"not written: " + f); p->Release(); } s->Release();
    }
}
static void registry(const wstring& dir, const wstring& version, u64 size, const Options& o) {
    if (!o.registry) return; wstring exe = L"\"" + dir + L"\\" + EXE + L"\""; SYSTEMTIME t; GetLocalTime(&t); wchar_t day[16]; swprintf(day, 16, L"%04d%02d%02d", t.wYear, t.wMonth, t.wDay);
    vector<std::pair<wstring, wstring>> v{ { L"DisplayName", NAME }, { L"DisplayVersion", version }, { L"DisplayIcon", dir + L"\\" + EXE + L",0" }, { L"InstallLocation", dir }, { L"InstallDate", day }, { L"UninstallString", exe + L" /uninstall" }, { L"QuietUninstallString", exe + L" /uninstall /S" }, { L"Publisher", NAME } };
    HKEY k = 0; say(wstring(L"registry HKEY_CURRENT_USER\\") + KEY); if (!o.dry && RegCreateKeyExW(HKEY_CURRENT_USER, KEY, 0, 0, 0, KEY_WRITE, 0, &k, 0) != ERROR_SUCCESS) { say(L"not written"); return; }
    for (auto& x : v) { say(L"  " + x.first + L" = " + x.second); if (k) RegSetValueExW(k, x.first.c_str(), 0, REG_SZ, (BYTE*)x.second.c_str(), (DWORD)(x.second.size() + 1) * 2); }
    for (auto& x : { std::make_pair(L"EstimatedSize", (DWORD)(size >> 10)), std::make_pair(L"NoModify", 1ul), std::make_pair(L"NoRepair", 1ul) }) { say(L"  " + wstring(x.first) + L" = " + std::to_wstring(x.second)); if (k) RegSetValueExW(k, x.first, 0, REG_DWORD, (BYTE*)&x.second, 4); } if (k) RegCloseKey(k);
}
static void forget(const wstring& dir, const Options& o) {      // only what points to this folder
    if (o.shortcuts) for (auto& f : linkFiles(true)) if (isFile(f) && under(linkTarget(f), dir)) { say(L"delete " + f); if (!o.dry) DeleteFileW(f.c_str()); }
    if (o.registry && low(regText(L"InstallLocation")) == low(dir)) { say(wstring(L"delete HKEY_CURRENT_USER\\") + KEY); if (!o.dry) RegDeleteTreeW(HKEY_CURRENT_USER, KEY); }
}

// ---------- install ----------
typedef std::function<bool(double, const wstring&)> Tell;        // share, text; false = the user wants to stop
static vector<wstring> listed(const wstring& dir) { string s; vector<wstring> v; if (readAll(dir + L"\\" + LIST, s)) for (auto& r : table(s)) if (r.size() == 2 && r[0] == "file" && safe(wide(r[1]))) v.push_back(back(wide(r[1]))); return v; }
static bool inUnit(const wstring& p, const vector<wstring>& units) { for (auto& u : units) if (under(L"x:\\" + p, L"x:\\" + u)) return true; return false; }
static void install(Pack& k, const wstring& dir, const Options& o, const Tell& tell) {
    std::shared_ptr<void> lock(only(), [](void* h) { if (h) CloseHandle(h); }); if (!lock) throw Stop{ L"Another setup of the launcher is running." };
    closedOrStop(dir); bool fresh = !ours(dir) && !kept(dir); if (!tell(0, L"One moment…")) throw Stop{ L"" }; recover(dir); if (room(dir) < k.total + (512ull << 20)) throw Stop{ L"There is not enough room on this disk: " + gb(k.total + (512ull << 20)) + L" are needed, " + gb(room(dir)) + L" are free." };
    wstring s = dir + L"\\.setup"; bool old = isFile(dir + L"\\" + EXE);
    try {
        mkdirs(s + L"\\new"); SetFileAttributesW(lng(s).c_str(), FILE_ATTRIBUTE_HIDDEN); Journal j; j.phase = "unpack"; save(dir, j);
        k.unpack(s + L"\\new", [&](double x) { return tell(x * .96, old ? L"Unpacking the new version" : L"Copying the program"); });
        string list = "version\t" + utf8(k.version) + "\n"; for (auto& i : k.items) if (!i.once) list += "file\t" + utf8(i.path) + "\n"; mkdirs(s + L"\\new\\tools"); writeSafe(s + L"\\new\\" + LIST, list + "file\t" + utf8(LIST) + "\n");
        if (!tell(.97, L"Checking")) throw Stop{ L"" }; closedOrStop(dir);
        for (auto& u : k.units) j.units.push_back({ exists(dir + L"\\" + u), u }); j.units.push_back({ exists(dir + L"\\" + LIST), LIST }); for (auto& i : k.items) if (i.once) j.once.push_back(i.path); j.dirs = k.dirs;
        for (auto& p : listed(dir)) if (!inUnit(p, k.units) && low(p) != low(LIST)) j.gone.push_back(p); j.phase = "swap"; save(dir, j); tell(.98, L"Putting it in place"); doSwap(dir, j); tidy(dir, j);
    } catch (Stop&) { Journal j; if (!load(dir, j) || j.phase == "unpack") { dropTree(s); if (fresh) for (wstring p = dir; p.size() > 3 && emptyDir(p); p = parent(p)) if (!RemoveDirectoryW(lng(p).c_str()) || p == dir) break; } throw; }
    tell(.99, L"Making the shortcuts"); shortcuts(dir, o); registry(dir, k.version, k.total, o); tell(1, L"Ready"); say(L"installed: " + dir);
}

// ---------- starting the launcher and its scripts ----------
static vector<wchar_t> cleanEnv(const wstring& dir, bool script) {      // nothing of another Python on this PC may come in
    std::map<wstring, wstring> m; LPWCH e = GetEnvironmentStringsW(); for (LPWCH p = e; *p; p += wcslen(p) + 1) { wstring s = p; size_t i = s.find(L'=', 1); if (i == wstring::npos) continue; wstring n = s.substr(0, i); if (low(n).rfind(L"python", 0) != 0) m[low(n)] = s; } FreeEnvironmentStringsW(e);
    auto set = [&](const wchar_t* n, const wstring& v) { m[low(n)] = wstring(n) + L"=" + v; }; set(L"PYTHONNOUSERSITE", L"1"); set(L"PYTHONUTF8", L"1"); { wstring w = env(L"SystemRoot"), p = env(L"PATH"); if (!w.empty()) set(L"Path", w + L"\\System32;" + w + L";" + w + L"\\System32\\WindowsPowerShell\\v1.0" + (p.empty() ? L"" : L";" + p)); }      // tar and powershell of Windows are used; some PCs lost them from their PATH
    if (script) { set(L"LOCALAPPDATA", dir + L"\\appdata\\Local"); set(L"APPDATA", dir + L"\\appdata\\Roaming"); }
    vector<wchar_t> b; for (auto& x : m) { b.insert(b.end(), x.second.begin(), x.second.end()); b.push_back(0); } b.push_back(0); return b;
}
static DWORD run(const wstring& dir, const wchar_t* python, const wstring& args, bool wait, string* said) {
    wstring exe = dir + L"\\tools\\python\\" + python, line = L"\"" + exe + L"\" -B " + args; auto e = cleanEnv(dir, wait); STARTUPINFOW si = { sizeof si }; PROCESS_INFORMATION p; HANDLE r = 0, w = 0; SECURITY_ATTRIBUTES sa = { sizeof sa, 0, TRUE };
    if (said) { CreatePipe(&r, &w, &sa, 0); SetHandleInformation(r, HANDLE_FLAG_INHERIT, 0); si.dwFlags = STARTF_USESTDHANDLES; si.hStdOutput = si.hStdError = w; }
    BOOL ok = CreateProcessW(exe.c_str(), &line[0], 0, 0, said != 0, CREATE_UNICODE_ENVIRONMENT | (wait ? CREATE_NO_WINDOW : 0), e.data(), dir.c_str(), &si, &p); DWORD err = GetLastError(); if (w) CloseHandle(w); if (!ok) { if (r) CloseHandle(r); throw Stop{ L"The launcher can't be started: " + reason(err) }; }
    if (!wait) AllowSetForegroundWindow(p.dwProcessId); if (said) { char b[4096]; DWORD n; while (ReadFile(r, b, 4096, &n, 0) && n) said->append(b, n); CloseHandle(r); }
    DWORD c = 0; if (wait) { WaitForSingleObject(p.hProcess, INFINITE); GetExitCodeProcess(p.hProcess, &c); } CloseHandle(p.hThread); CloseHandle(p.hProcess); return c;
}
static void startLauncher(const wstring& dir, const wstring& more = L"") { if (!isFile(dir + L"\\launcher\\app.py") || !isFile(dir + L"\\tools\\python\\pythonw.exe")) throw Stop{ L"Files of the launcher are missing. Run the setup program again: your cars stay." }; run(dir, L"pythonw.exe", L"\"" + dir + L"\\launcher\\app.py\"" + more, false, 0); }

// ---------- uninstall ----------
static const wchar_t* MINE_D[] = { L"cars", L"downloads", L"appdata", L"tools\\logs", L"build\\laser" };
static const wchar_t* MINE_F[] = { L"setup.json", L"runner-state.json", L"plugin\\modded_bodies.txt", L"tools\\runner-key.txt" };
static vector<wstring> uninstall(const wstring& dir, const Options& o, const Tell& tell) {      // -> what could not be deleted
    std::shared_ptr<void> lock(only(), [](void* h) { if (h) CloseHandle(h); }); if (!lock) throw Stop{ L"Another setup of the launcher is running." };
    auto files = listed(dir); if (files.empty()) throw Stop{ L"There is no launcher in " + dir + L"." }; closedOrStop(dir); vector<wstring> left;
    if (o.out) {
        tell(.05, L"Taking the cars out of LMB"); string t; if (run(dir, L"python.exe", L"\"" + dir + L"\\tools\\scripts\\tolmb.py\" remove", true, &t)) { wstring last; for (auto& l : split(t, '\n')) { wstring x = wide(l); while (!x.empty() && iswspace(x.back())) x.pop_back(); if (!x.empty()) last = x; } throw Stop{ L"The cars could not be taken out of LMB, so nothing was removed. " + last }; }
    }
    recover(dir); files = listed(dir); std::set<wstring> dirs; double n = 0;
    for (auto& p : files) {
        for (wstring d = parent(p); !d.empty(); d = parent(d)) dirs.insert(d); n++; if (low(p) == low(LIST) || low(p) == low(EXE)) continue; if ((int)n % 50 == 0) tell(.1 + .5 * n / files.size(), L"Removing the program");
        wstring x = dir + L"\\" + p; bool ok = dropOne(x, false); for (int k = 0; !ok && k < 5; k++) { Sleep(200); ok = dropOne(x, false); } if (!ok) left.push_back(x); maybeStop(L"remove", (int)n);
    }
    for (auto& d : dirs) dropTree(dir + L"\\" + d + L"\\__pycache__"); 
    if (o.keep && (emptyDir(dir + L"\\cars") || !exists(dir + L"\\cars")) && !isFile(dir + L"\\setup.json")) dropOne(dir + L"\\plugin\\modded_bodies.txt", false);      // never used: only our own start list
    if (!o.keep) { tell(.65, L"Deleting your cars and settings"); for (auto d : MINE_D) dropTree(dir + L"\\" + d, &left); for (auto f : MINE_F) if (!dropOne(dir + L"\\" + f, false)) left.push_back(dir + L"\\" + f); }
    dropOne(dir + L"\\tools\\logs\\launch", true); for (auto d : MINE_D) { wstring x = dir + L"\\" + d; dirs.insert(d); if (d == wstring(L"appdata")) continue; if (emptyDir(x)) RemoveDirectoryW(lng(x).c_str()); dirs.insert(parent(d)); } for (auto d : { L"plugin", L"backups", L"tools", L"build", L"appdata\\Local", L"appdata\\Roaming", L"appdata" }) dirs.insert(d);
    vector<wstring> deep(dirs.begin(), dirs.end()); std::sort(deep.begin(), deep.end(), [](const wstring& a, const wstring& b) { return std::count(a.begin(), a.end(), L'\\') > std::count(b.begin(), b.end(), L'\\'); });
    auto prune = [&] { for (auto& d : deep) if (!d.empty() && emptyDir(dir + L"\\" + d)) RemoveDirectoryW(lng(dir + L"\\" + d).c_str()); }; prune();
    if (left.empty()) { forget(dir, o); dropOne(dir + L"\\" + LIST, false); if (!dropOne(dir + L"\\" + EXE, false)) left.push_back(dir + L"\\" + EXE); prune(); if (emptyDir(dir)) RemoveDirectoryW(lng(dir).c_str()); }      // both last: until here the uninstaller can be started again
    tell(1, L"Removed"); return left;
}

// ---------- the window ----------
#define RGBX(x) RGB((x) >> 16 & 255, (x) >> 8 & 255, (x) & 255)
static const COLORREF BACK = RGBX(0x17181b), BAR = RGBX(0x1d1f23), LINE = RGBX(0x2b2e34), TEXT = RGBX(0xe8e6e1), DIM = RGBX(0xa4a6ad), WARN = RGBX(0xf0b45a), FIELD = RGBX(0x141518);
enum { TITLE = 100, BODY, PATHBOX, CHANGE, SPACE, CHECK1, CHECK2, NOTE, STEP, NO, YES, WM_TELL = WM_APP + 1, WM_OVER };
enum Page { FOLDER, WORK, DONE, FAILED, ASK };
struct Win {
    HWND h = 0; UINT dpi = 96; HFONT big = 0, bold = 0, font = 0, small_ = 0; HBRUSH back = CreateSolidBrush(BACK), bar = CreateSolidBrush(BAR), field = CreateSolidBrush(FIELD); std::map<int, HWND> c; Page page = FOLDER; Options o; Pack* pack = 0; wstring dir, trouble; double share = 0; std::atomic<bool> stop{ false }, busy{ false }; bool removing = false, warn = false; std::thread job; ULONG_PTR gdi = 0; bool shown = true;
    int px(int v) { return MulDiv(v, dpi, 96); }
} W;
static void text(int id, const wstring& t) { SetWindowTextW(W.c[id], t.c_str()); InvalidateRect(W.h, 0, TRUE); }
static wstring textOf(int id) { wchar_t b[4096]; GetWindowTextW(W.c[id], b, 4096); return b; }
static int tall(const wstring& t, HFONT f, int w) { HDC d = GetDC(W.h); HGDIOBJ o = SelectObject(d, f); RECT r = { 0, 0, W.px(w), 0 }; DrawTextW(d, t.c_str(), -1, &r, DT_CALCRECT | DT_WORDBREAK | DT_NOPREFIX); SelectObject(d, o); ReleaseDC(W.h, d); return MulDiv(r.bottom, 96, W.dpi) + 1; }
static void place(int id, int x, int y, int w, int h, bool on = true) { SetWindowPos(W.c[id], 0, W.px(x), W.px(y), W.px(w), W.px(h), SWP_NOZORDER | SWP_NOACTIVATE | (on ? SWP_SHOWWINDOW : SWP_HIDEWINDOW)); }
static const int WIDE = 600, HIGH = 412, LEFT_ = 28, IN_ = WIDE - 56;
static bool ticked(int id) { return Button_GetCheck(W.c[id]) == BST_CHECKED; }
static void look() {      // what the folder page says about the chosen folder
    if (W.page != FOLDER) return; wstring t; W.warn = false; bool ok = true;
    try { wstring d = goodFolder(textOf(PATHBOX)); bool old = isFile(d + L"\\" + EXE); W.dir = d; u64 f = room(d); t = L"With the first cars the launcher needs about 1 GB here. Free on this disk: " + gb(f) + L". The disk with your LMB needs 8 GB free: the first car puts a file of 4.8 GB there."; if (!old && f < W.pack->total + LATER) { W.warn = true; t = L"Only " + gb(f) + L" are free on this disk. The launcher wants 2 GB free at its first start, and the disk with your LMB 8 GB."; }
        if (old) t = L"The launcher is in this folder already. It gets updated, your cars and settings stay."; else if (kept(d)) t = L"Your cars and settings from before are in this folder. They stay and are used again. " + t; else if (low(d) != low(tidyPath(textOf(PATHBOX)))) t = L"It goes into " + d + L". " + t; SetWindowTextW(W.c[YES], old ? L"Update" : L"Install"); }
    catch (Stop& s) { t = s.text; W.warn = true; ok = false; }
    EnableWindow(W.c[YES], ok); text(SPACE, t);
}
static void show(Page p) {
    W.page = p; SendMessageW(W.c[STEP], WM_SETFONT, (WPARAM)(p == FOLDER ? W.bold : W.font), FALSE); for (auto& x : W.c) ShowWindow(x.second, SW_HIDE); int y = 26; auto put = [&](int id, const wstring& t, HFONT f, int gap) { SetWindowTextW(W.c[id], t.c_str()); int h = tall(t, f, IN_); place(id, LEFT_, y, IN_, h); y += h + gap; }; wstring n = NAME;
    auto buttons = [&](const wchar_t* no, const wchar_t* yes) { int by = HIGH - 46; int w = yes && wcslen(yes) > 12 ? 150 : 104; if (yes) { SetWindowTextW(W.c[YES], yes); place(YES, WIDE - 24 - w, by, w, 32); EnableWindow(W.c[YES], TRUE); } if (no) { SetWindowTextW(W.c[NO], no); place(NO, WIDE - 24 - (yes ? w + 8 : 0) - 104, by, 104, 32); EnableWindow(W.c[NO], TRUE); } };
    if (p == FOLDER) {
        put(TITLE, L"Install " + n, W.big, 8); put(BODY, L"It turns a GTA 5 car file into a car for your GTA 6. You need LMB (LarpMoreBetter) 0.9.1 and your own GTA 6 on this PC.", W.font, 18); SetWindowTextW(W.c[STEP], L"Folder"); place(STEP, LEFT_, y, IN_, 20); y += 24;
        place(PATHBOX, LEFT_ + 10, y + 7, IN_ - 126, 20); place(CHANGE, LEFT_ + IN_ - 100, y, 100, 32); y += 42; place(SPACE, LEFT_, y, IN_, 58); y += 70; place(CHECK1, LEFT_, y, IN_, 24); SetWindowTextW(W.c[CHECK1], L"Put a shortcut on the desktop"); y += 30; place(NOTE, LEFT_, y, IN_, 20); SetWindowTextW(W.c[NOTE], L"It is also in the Start menu. No admin rights are needed."); buttons(L"Cancel", L"Install"); look();
    } else if (p == ASK) {
        put(TITLE, L"Remove " + n, W.big, 8); put(BODY, L"The program is removed from " + W.dir + L".", W.font, 18); place(CHECK1, LEFT_, y, IN_, 24); y += 26; place(NOTE, LEFT_ + 27, y, IN_ - 27, 38); y += 50; place(CHECK2, LEFT_, y, IN_, 24); SetWindowTextW(W.c[CHECK2], L"Take the cars out of LMB first"); EnableWindow(W.c[CHECK2], isFile(W.dir + L"\\setup.json")); y += 26; place(SPACE, LEFT_ + 27, y, IN_ - 27, 38);
        SetWindowTextW(W.c[NOTE], L"Without the tick, your cars, downloads and settings in this folder are deleted for good."); SetWindowTextW(W.c[SPACE], L"Without the tick, the cars that are in LMB stay there and keep working."); buttons(L"Cancel", L"Remove");
    } else if (p == WORK) { put(TITLE, W.removing ? L"Removing" : L"Installing", W.big, 8); place(STEP, LEFT_, y, IN_, 22); SetWindowTextW(W.c[STEP], L"One moment…"); W.share = 0; if (!W.removing) buttons(L"Cancel", 0); }
    else if (p == DONE) { put(TITLE, W.removing ? L"Removed" : L"Ready", W.big, 8); put(BODY, W.trouble.empty() ? W.removing ? L"The launcher is gone from this PC." : L"The launcher is in " + W.dir + L".\n\nAt the first start it asks for your LMB folder and reads your GTA 6 once. That takes less than a minute. The first car then puts a file of 4.8 GB into LMB." : W.trouble, W.font, 0); if (W.removing) buttons(L"Close", 0); else buttons(L"Close", L"Open the launcher"); }
    else { put(TITLE, L"That did not work", W.big, 8); put(BODY, W.trouble, W.font, 0); buttons(L"Close", L"Try again"); }
    InvalidateRect(W.h, 0, TRUE); HWND f = IsWindowVisible(W.c[YES]) || GetWindowLongW(W.c[YES], GWL_STYLE) & WS_VISIBLE ? W.c[YES] : W.c[NO]; if (W.shown) SetFocus(f);
}
static void fonts() {
    for (HFONT f : { W.big, W.bold, W.font, W.small_ }) if (f) DeleteObject(f); HDC d = GetDC(0); LOGFONTW q = {}; q.lfCharSet = DEFAULT_CHARSET; wcscpy_s(q.lfFaceName, L"Segoe UI Variable Text"); bool have = false; EnumFontFamiliesExW(d, &q, [](const LOGFONTW*, const TEXTMETRICW*, DWORD, LPARAM p) -> int { *(bool*)p = true; return 0; }, (LPARAM)&have, 0); ReleaseDC(0, d);
    auto mk = [&](int size, int w) { return CreateFontW(-W.px(size), 0, 0, 0, w, 0, 0, 0, DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, have ? L"Segoe UI Variable Text" : L"Segoe UI"); }; W.big = mk(19, 600); W.bold = mk(13, 600); W.font = mk(13, 400); W.small_ = mk(12, 400);
    for (auto& x : W.c) SendMessageW(x.second, WM_SETFONT, (WPARAM)(x.first == TITLE ? W.big : x.first == STEP && W.page == FOLDER ? W.bold : x.first == NOTE ? W.small_ : W.font), TRUE);
}
static void rounded(HDC dc, RECT r, float rad, COLORREF fill, COLORREF line) {
    using namespace Gdiplus; Graphics g(dc); auto col = [](COLORREF c) { return Color(GetRValue(c), GetGValue(c), GetBValue(c)); }; g.SetSmoothingMode(SmoothingModeAntiAlias); GraphicsPath p; float x = r.left + .5f, y = r.top + .5f, w = float(r.right - r.left - 1), h = float(r.bottom - r.top - 1), d = rad * 2; p.AddArc(x, y, d, d, 180, 90); p.AddArc(x + w - d, y, d, d, 270, 90); p.AddArc(x + w - d, y + h - d, d, d, 0, 90); p.AddArc(x, y + h - d, d, d, 90, 90); p.CloseFigure(); SolidBrush b(col(fill)); Pen q(col(line)); g.FillPath(&b, &p); g.DrawPath(&q, &p);
}
static LRESULT drawButton(NMCUSTOMDRAW* d) {      // the buttons and ticks of ui.py; they stay real Windows buttons (keyboard, screen readers)
    if (d->dwDrawStage == CDDS_PREERASE) return CDRF_SKIPDEFAULT; if (d->dwDrawStage != CDDS_PREPAINT) return CDRF_DODEFAULT; int id = (int)d->hdr.idFrom; RECT r = d->rc; HDC dc = d->hdc; bool off = !IsWindowEnabled(d->hdr.hwndFrom), hot = d->uItemState & CDIS_HOT, down = d->uItemState & CDIS_SELECTED, main = id == YES, foc = (d->uItemState & CDIS_FOCUS) && !(SendMessageW(d->hdr.hwndFrom, WM_QUERYUISTATE, 0, 0) & UISF_HIDEFOCUS);
    bool low_ = r.bottom && (id == YES || id == NO); FillRect(dc, &r, low_ ? W.bar : W.back); wstring t = textOf(id); SelectObject(dc, main ? W.bold : W.font); SetBkMode(dc, TRANSPARENT);
    if (id == CHECK1 || id == CHECK2) {
        int s = W.px(17), y = (r.bottom - s) / 2; bool on = ticked(id); RECT q = { 0, y, s, y + s }; rounded(dc, q, W.px(5) * 1.f, on ? off ? RGBX(0x4a2d26) : RGBX(0xc9451f) : FIELD, on ? off ? RGBX(0x4a2d26) : RGBX(0xe2552f) : foc || hot ? RGBX(0x8a8e97) : RGBX(0x5a5f69));
        if (on) { Gdiplus::Graphics g(dc); g.SetSmoothingMode(Gdiplus::SmoothingModeAntiAlias); Gdiplus::Pen p(Gdiplus::Color(255, 255, 255), W.px(2) * 1.f); Gdiplus::PointF v[] = { { s * .26f, y + s * .52f }, { s * .43f, y + s * .69f }, { s * .75f, y + s * .33f } }; g.DrawLines(&p, v, 3); }
        r.left = s + W.px(9); SetTextColor(dc, off ? RGBX(0x6d7078) : TEXT); DrawTextW(dc, t.c_str(), -1, &r, DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX); if (foc) { RECT m = r; DrawTextW(dc, t.c_str(), -1, &m, DT_CALCRECT | DT_SINGLELINE | DT_NOPREFIX); RECT u = { m.left, r.bottom - 2, m.right, r.bottom - 1 }; HBRUSH b = CreateSolidBrush(RGBX(0xb8a49c)); FillRect(dc, &u, b); DeleteObject(b); }
    } else {
        COLORREF f = main ? off ? RGBX(0x4a2d26) : hot ? RGBX(0xdc5430) : RGBX(0xc9451f) : off ? RGBX(0x212328) : down ? RGBX(0x24262b) : hot ? RGBX(0x353942) : RGBX(0x2b2e34); rounded(dc, r, W.px(7) * 1.f, f, foc ? main ? RGBX(0xffb199) : RGBX(0xb8a49c) : main ? f : RGBX(0x383c44)); SetTextColor(dc, off ? main ? RGBX(0xa08a84) : RGBX(0x6d7078) : main ? RGB(255, 255, 255) : TEXT); DrawTextW(dc, t.c_str(), -1, &r, DT_SINGLELINE | DT_CENTER | DT_VCENTER | DT_NOPREFIX);
    }
    return CDRF_SKIPDEFAULT;
}
static void paint(HDC dc) {
    RECT r; GetClientRect(W.h, &r); FillRect(dc, &r, W.back); RECT b = { 0, W.px(HIGH - 60), r.right, r.bottom }; FillRect(dc, &b, W.bar); RECT l = { 0, b.top, r.right, b.top + 1 }; HBRUSH q = CreateSolidBrush(LINE); FillRect(dc, &l, q); DeleteObject(q);
    if (W.page == FOLDER) { RECT e; GetWindowRect(W.c[PATHBOX], &e); MapWindowPoints(0, W.h, (POINT*)&e, 2); InflateRect(&e, W.px(10), W.px(7)); e.bottom = e.top + W.px(32); rounded(dc, e, W.px(6) * 1.f, FIELD, RGBX(0x383c44)); }
    if (W.page == WORK) { RECT p = { W.px(LEFT_), W.px(104), W.px(LEFT_ + IN_), W.px(110) }; rounded(dc, p, W.px(3) * .9f, FIELD, FIELD); int w = int((p.right - p.left) * W.share); if (w > W.px(7)) { p.right = p.left + w; rounded(dc, p, W.px(3) * .9f, RGBX(0xe2552f), RGBX(0xe2552f)); } }
}
static void work() {      // the job beside the window
    if (W.job.joinable()) W.job.join(); W.stop = false; W.busy = true; Options o = W.o; o.desktop = ticked(CHECK1); if (W.removing) { o.keep = ticked(CHECK1); o.out = ticked(CHECK2) && IsWindowEnabled(W.c[CHECK2]); } show(WORK); wstring dir = W.dir;
    W.job = std::thread([o, dir] {
        CoInitializeEx(0, COINIT_APARTMENTTHREADED); double last = -1; wstring was; Tell tell = [&](double x, const wstring& t) { if (x - last > .004 || t != was) { last = x; was = t; PostMessageW(W.h, WM_TELL, (WPARAM)(x * 10000), (LPARAM)new wstring(t)); } return !W.stop; }; wstring* bad = new wstring; int r = 1;
        try { if (W.removing) { auto left = uninstall(dir, o, tell); if (!left.empty()) *bad = std::to_wstring(left.size()) + L" files are still held by another program, for example " + left[0] + L". Restart Windows, then remove the launcher once more."; else if (isDir(dir)) *bad = o.keep ? L"The launcher is gone. Your cars and settings are still in " + dir + L"." : L"The launcher is gone. What did not belong to it is still in " + dir + (isDir(dir + L"\\backups") ? L" (\"backups\" holds copies of your LMB settings and saves)." : L"."); } else install(*W.pack, dir, o, tell); }
        catch (Stop& s) { *bad = s.text; r = s.text.empty() ? 2 : 0; } catch (std::exception&) { *bad = L"There was not enough free memory. Close big programs, then try again."; r = 0; }
        CoUninitialize(); PostMessageW(W.h, WM_OVER, r, (LPARAM)bad);
    });
}
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM a, LPARAM b) {
    switch (m) {
    case WM_ERASEBKGND: return 1;
    case WM_PAINT: { PAINTSTRUCT p; HDC d = BeginPaint(h, &p); RECT r; GetClientRect(h, &r); HDC c = CreateCompatibleDC(d); HBITMAP i = CreateCompatibleBitmap(d, r.right, r.bottom); HGDIOBJ o = SelectObject(c, i); paint(c); BitBlt(d, 0, 0, r.right, r.bottom, c, 0, 0, SRCCOPY); SelectObject(c, o); DeleteObject(i); DeleteDC(c); EndPaint(h, &p); return 0; }
    case WM_PRINTCLIENT: paint((HDC)a); return 0;
    case WM_CTLCOLORSTATIC: { int id = GetDlgCtrlID((HWND)b); SetBkColor((HDC)a, BACK); SetTextColor((HDC)a, id == SPACE && W.page == FOLDER && W.warn ? WARN : id == SPACE || id == NOTE || (id == BODY && W.page != FAILED) || (id == STEP && W.page == WORK) ? DIM : TEXT); return (LRESULT)W.back; }
    case WM_CTLCOLOREDIT: SetBkColor((HDC)a, FIELD); SetTextColor((HDC)a, TEXT); return (LRESULT)W.field;
    case WM_CTLCOLORBTN: return (LRESULT)W.back;
    case WM_NOTIFY: if (((NMHDR*)b)->code == NM_CUSTOMDRAW) return drawButton((NMCUSTOMDRAW*)b); break;
    case WM_DPICHANGED: { W.dpi = HIWORD(a); RECT* r = (RECT*)b; fonts(); SetWindowPos(h, 0, r->left, r->top, r->right - r->left, r->bottom - r->top, SWP_NOZORDER | SWP_NOACTIVATE); Page p = W.page; wstring s = textOf(STEP); double x = W.share; wstring q = textOf(PATHBOX); show(p); if (p == WORK) { SetWindowTextW(W.c[STEP], s.c_str()); W.share = x; } return 0; }
    case WM_TIMER: KillTimer(h, 1); look(); return 0;
    case WM_TELL: { std::unique_ptr<wstring> t((wstring*)b); if (W.page != WORK) return 0; W.share = a / 10000.; wstring s = W.stop ? L"Stopping…" : *t; if (textOf(STEP) != s) SetWindowTextW(W.c[STEP], s.c_str()); RECT p = { W.px(LEFT_), W.px(100), W.px(LEFT_ + IN_), W.px(114) }; InvalidateRect(h, &p, FALSE); if (W.share > .965) EnableWindow(W.c[NO], FALSE); return 0; }
    case WM_OVER: { std::unique_ptr<wstring> t((wstring*)b); W.busy = false; W.trouble = *t; if (a == 2) { if (W.removing) show(ASK); else { wstring d = W.dir; show(FOLDER); } } else show(a ? DONE : FAILED); return 0; }
    case WM_COMMAND: { int id = LOWORD(a), n = HIWORD(a); if (id == IDCANCEL) id = NO; if (id == IDOK) id = YES;
        if (id == PATHBOX && n == EN_CHANGE && W.page == FOLDER) { SetTimer(h, 1, 350, 0); EnableWindow(W.c[YES], FALSE); }
        else if (n != BN_CLICKED) break;
        else if (id == CHANGE) { IFileOpenDialog* d = 0; if (SUCCEEDED(CoCreateInstance(CLSID_FileOpenDialog, 0, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&d)))) { DWORD f; d->GetOptions(&f); d->SetOptions(f | FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM); d->SetTitle(L"Folder for the launcher"); if (SUCCEEDED(d->Show(h))) { IShellItem* i = 0; if (SUCCEEDED(d->GetResult(&i))) { PWSTR p = 0; if (SUCCEEDED(i->GetDisplayName(SIGDN_FILESYSPATH, &p))) { SetWindowTextW(W.c[PATHBOX], p); try { SetWindowTextW(W.c[PATHBOX], goodFolder(p).c_str()); } catch (Stop&) {} CoTaskMemFree(p); } i->Release(); } } d->Release(); } }
        else if (id == NO) { if (W.busy) { if (!W.removing && IsWindowEnabled(W.c[NO])) { W.stop = true; EnableWindow(W.c[NO], FALSE); SetWindowTextW(W.c[STEP], L"Stopping…"); } } else DestroyWindow(h); }
        else if (id == YES && !W.busy && IsWindowEnabled(W.c[YES])) {
            if (W.page == FOLDER) { look(); if (IsWindowEnabled(W.c[YES])) work(); } else if (W.page == ASK) work(); else if (W.page == FAILED) { if (W.removing) show(ASK); else show(FOLDER); }
            else if (W.page == DONE && !W.removing) { try { startLauncher(W.dir); DestroyWindow(h); } catch (Stop& s) { W.trouble = s.text; show(FAILED); } }
        } return 0; }
    case WM_CLOSE: if (W.busy) { SendMessageW(h, WM_COMMAND, NO, 0); return 0; } DestroyWindow(h); return 0;
    case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(h, m, a, b);
}
static void makeWindow(Page first, bool shown) {
    W.shown = shown; Gdiplus::GdiplusStartupInput gi; Gdiplus::GdiplusStartup(&W.gdi, &gi, 0); INITCOMMONCONTROLSEX ic = { sizeof ic, ICC_STANDARD_CLASSES | ICC_WIN95_CLASSES }; InitCommonControlsEx(&ic); HINSTANCE i = GetModuleHandleW(0);
    WNDCLASSEXW k = { sizeof k }; k.lpfnWndProc = proc; k.hInstance = i; k.hIcon = LoadIconW(i, MAKEINTRESOURCEW(1)); k.hIconSm = k.hIcon; k.hCursor = LoadCursorW(0, IDC_ARROW); k.lpszClassName = L"THRAGGsCarImportGarageSetup"; RegisterClassExW(&k); W.dpi = shown ? GetDpiForSystem() : 96; DWORD st = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX | WS_CLIPCHILDREN;
    RECT r = { 0, 0, W.px(WIDE), W.px(HIGH) }; AdjustWindowRectExForDpi(&r, st, FALSE, 0, W.dpi); int w = r.right - r.left, h = r.bottom - r.top; RECT a; SystemParametersInfoW(SPI_GETWORKAREA, 0, &a, 0); W.h = CreateWindowExW(0, k.lpszClassName, W.removing ? (L"Remove " + wstring(NAME)).c_str() : (wstring(NAME) + L" Setup").c_str(), st, (a.left + a.right - w) / 2, (a.top + a.bottom - h) / 2, w, h, 0, 0, i, 0);
    BOOL dark = TRUE; DwmSetWindowAttribute(W.h, 20, &dark, sizeof dark); auto mk = [&](int id, const wchar_t* cls, DWORD s) { W.c[id] = CreateWindowExW(0, cls, L"", WS_CHILD | s, 0, 0, 10, 10, W.h, (HMENU)(INT_PTR)id, i, 0); };
    for (int id : { TITLE, BODY, STEP }) mk(id, L"STATIC", SS_NOPREFIX); mk(PATHBOX, L"EDIT", ES_AUTOHSCROLL | WS_TABSTOP); mk(CHANGE, L"BUTTON", BS_PUSHBUTTON | WS_TABSTOP); SetWindowTextW(W.c[CHANGE], L"Change…"); mk(SPACE, L"STATIC", SS_NOPREFIX); mk(CHECK1, L"BUTTON", BS_AUTOCHECKBOX | WS_TABSTOP); mk(NOTE, L"STATIC", SS_NOPREFIX); mk(CHECK2, L"BUTTON", BS_AUTOCHECKBOX | WS_TABSTOP); mk(NO, L"BUTTON", BS_PUSHBUTTON | WS_TABSTOP); mk(YES, L"BUTTON", BS_DEFPUSHBUTTON | WS_TABSTOP);
    Button_SetCheck(W.c[CHECK1], BST_CHECKED); W.page = first; fonts(); if (first == FOLDER) SetWindowTextW(W.c[PATHBOX], W.dir.c_str()); if (first == ASK) { u64 n = 0; for (auto d : MINE_D) n += sizeOf(W.dir + L"\\" + d); SetWindowTextW(W.c[CHECK1], (L"Keep my cars and settings (" + gb(n) + L")").c_str()); } show(first); if (shown) { ShowWindow(W.h, SW_SHOW); SetFocus(W.c[YES]); }
}
static int window(Page first) {
#ifdef TESTING
    say(L"a test program never shows a window"); return 5;
#endif
    makeWindow(first, true); MSG m; while (GetMessageW(&m, 0, 0, 0) > 0) if (!IsDialogMessageW(W.h, &m)) { TranslateMessage(&m); DispatchMessageW(&m); } if (W.job.joinable()) W.job.join(); return 0; }
#ifdef TESTING
static void pictures(const wstring& to) {      // every page into a .png, the window is never shown
    makeWindow(W.removing ? ASK : FOLDER, false); CLSID png; CLSIDFromString(L"{557cf406-1a04-11d3-9a73-0000f81ef32e}", &png);
    auto shot = [&](const wchar_t* n) { RECT r; GetClientRect(W.h, &r); HDC s = GetDC(0), c = CreateCompatibleDC(s); HBITMAP b = CreateCompatibleBitmap(s, r.right, r.bottom); HGDIOBJ o = SelectObject(c, b); paint(c);
        for (auto& x : W.c) if (GetWindowLongW(x.second, GWL_STYLE) & WS_VISIBLE) {
            RECT q; GetWindowRect(x.second, &q); MapWindowPoints(0, W.h, (POINT*)&q, 2); int k = SaveDC(c); SetViewportOrgEx(c, q.left, q.top, 0); IntersectClipRect(c, 0, 0, q.right - q.left, q.bottom - q.top); wchar_t cls[20]; GetClassNameW(x.second, cls, 20);
            if (!_wcsicmp(cls, L"Button")) { NMCUSTOMDRAW d = {}; d.hdr = { x.second, (UINT_PTR)x.first, (UINT)NM_CUSTOMDRAW }; d.dwDrawStage = CDDS_PREPAINT; d.hdc = c; GetClientRect(x.second, &d.rc); drawButton(&d); } else SendMessageW(x.second, WM_PRINT, (WPARAM)c, PRF_CLIENT | PRF_ERASEBKGND); RestoreDC(c, k);
        } SelectObject(c, o); Gdiplus::Bitmap i(b, 0); i.Save((to + L"\\" + n + L".png").c_str(), &png, 0); DeleteObject(b); DeleteDC(c); ReleaseDC(0, s); };
    if (W.removing) { shot(L"r1-ask"); show(WORK); W.share = .4; SetWindowTextW(W.c[STEP], L"Removing the program"); shot(L"r2-work"); W.trouble = L"The launcher is gone. Your cars and settings are still in " + W.dir + L"."; show(DONE); shot(L"r3-done"); return; }
    shot(L"1-folder"); SetWindowTextW(W.c[PATHBOX], L"C:\\Program Files\\Cars"); look(); shot(L"2-bad-folder"); show(WORK); W.share = .43; SetWindowTextW(W.c[STEP], L"Copying the program"); shot(L"3-work"); show(DONE); shot(L"4-done"); W.trouble = L"The launcher is open. Close it first, then try again."; show(FAILED); shot(L"5-failed");
}
#endif

// ---------- the start ----------
static wstring rest(const wstring& line, const wchar_t* sw) {      // the value of /D=..., with or without quotation marks, also with spaces in it
    wstring l = low(line), s = low(sw); size_t i = l.find(s); if (i == wstring::npos) return L""; size_t a = i + s.size(); wchar_t end = 0; if (i && line[i - 1] == L'"') end = L'"'; else if (a < line.size() && line[a] == L'"') { end = L'"'; a++; } size_t b = end ? line.find(end, a) : std::min(line.find(L" /", a), line.find(L" \"/", a)); wstring v = line.substr(a, b == wstring::npos ? b : b - a); while (!v.empty() && iswspace(v.back())) v.pop_back(); return v;
}
static void box(const wstring& t) {
    say(t);
#ifdef TESTING
    return;
#endif
    MessageBoxW(0, t.c_str(), NAME, MB_OK | MB_ICONINFORMATION | MB_SETFOREGROUND); }
int WINAPI wWinMain(HINSTANCE, HINSTANCE, LPWSTR, int) {
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32); SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2); CoInitializeEx(0, COINIT_APARTMENTTHREADED); wstring line = GetCommandLineW(); int n; LPWSTR* v = CommandLineToArgvW(line.c_str(), &n); std::set<wstring> has; Options& o = W.o; bool remove = false;
    for (int i = 1; i < n; i++) has.insert(low(v[i])); o.silent = has.count(L"/s"); o.shortcuts = !has.count(L"/noshortcuts"); o.registry = !has.count(L"/noregistry"); o.dry = has.count(L"/dryrun"); o.keep = !has.count(L"/deletecars"); o.out = has.count(L"/takeout"); remove = has.count(L"/uninstall"); wstring want = rest(line, L"/D=");
#ifdef TESTING
    { wstring t = rest(line, L"/TESTSTOP="); size_t i = t.find(L':'); if (i != wstring::npos) { testStop = t.substr(0, i); testAt = _wtoi(t.c_str() + i + 1); } }
    wstring pics = rest(line, L"/PICTURES=");
#endif
    try {
#ifdef STARTER
        wstring here = want.empty() ? parent(self()) : tidyPath(want);
        if (remove) {
            if (!ours(here)) throw Stop{ L"There is no launcher in " + here + L"." };
            if (under(self(), here) && !o.dry) {      // a program can't delete itself: a copy in the folder for temporary files does the work
                wchar_t t[MAX_PATH]; GetTempPathW(MAX_PATH, t); wstring d = wstring(t) + L"THRAGGs Car Import Garage remove"; mkdirs(d); wstring c = d + L"\\remove-" + std::to_wstring(GetCurrentProcessId()) + L".exe"; WIN32_FIND_DATAW f; HANDLE q = FindFirstFileW((d + L"\\remove-*.exe").c_str(), &f); if (q != INVALID_HANDLE_VALUE) { do DeleteFileW((d + L"\\" + f.cFileName).c_str()); while (FindNextFileW(q, &f)); FindClose(q); }
                if (!CopyFileW(self().c_str(), c.c_str(), FALSE)) throw Stop{ L"The uninstaller can't be started: " + reason(GetLastError()) }; wstring l = L"\"" + c + L"\" /uninstall \"/D=" + here + L"\""; for (auto& x : has) if (x != L"/uninstall" && x.rfind(L"/d=", 0) != 0) l += L" " + (x.find(L' ') == wstring::npos ? x : L"\"" + x + L"\"");
                STARTUPINFOW si = { sizeof si }; PROCESS_INFORMATION p; si.dwFlags = STARTF_USESTDHANDLES; si.hStdOutput = GetStdHandle(STD_OUTPUT_HANDLE); si.hStdError = GetStdHandle(STD_ERROR_HANDLE); if (!CreateProcessW(c.c_str(), &l[0], 0, 0, TRUE, 0, 0, d.c_str(), &si, &p)) throw Stop{ L"The uninstaller can't be started: " + reason(GetLastError()) }; AllowSetForegroundWindow(p.dwProcessId); return 0;      // not waited for: this program stands in the folder that goes
            }
            W.removing = true; W.dir = here; if (o.dry) { forget(here, o); for (auto& f : listed(here)) say(L"delete " + here + L"\\" + f); return 0; }
#ifdef TESTING
            if (!pics.empty()) { pictures(pics); return 0; }
#endif
            if (o.silent) { for (int k = 0; k < 20 && !openIn(here).empty(); k++) Sleep(250); auto left = uninstall(here, o, [](double, const wstring&) { return true; }); for (auto& f : left) say(L"still there: " + f); say(left.empty() ? L"removed: " + here : L"not all could be removed"); return left.empty() ? 0 : 4; }
            for (int k = 0; k < 8 && !openIn(here).empty(); k++) Sleep(250); return window(ASK);
        }
        { HANDLE m = only(); if (!m) throw Stop{ L"The setup of the launcher is still running. Wait until it is ready." }; std::shared_ptr<void> lock(m, [](void* h) { CloseHandle(h); }); if (recover(here)) say(L"an interrupted setup was finished"); }
        if (has.count(L"/recover")) return 0; startLauncher(here); return 0;
#else
        W.pack = new Pack; W.pack->open(); W.dir = want.empty() ? firstChoice() : want;
        if (o.dry) { wstring d = goodFolder(W.dir); shortcuts(d, o); registry(d, W.pack->version, W.pack->total, o); return 0; }
#ifdef TESTING
        if (!pics.empty()) { pictures(pics); return 0; }
#endif
        if (has.count(L"/update")) {
            wstring d = tidyPath(W.dir); o.shortcuts = false;      // the shortcuts stay as they are: the program keeps its name
            try { if (!ours(d)) throw Stop{ L"There is no launcher in " + d + L"." }; for (int k = 0; k < 360 && !openIn(d).empty(); k++) Sleep(250); install(*W.pack, d, o, [](double, const wstring&) { return true; }); }
            catch (Stop& s) { box(L"The update did not work. " + s.text); if (!has.count(L"/nostart") && !exists(d + L"\\.setup") && openIn(d).empty()) try { startLauncher(d); } catch (Stop&) {} return 3; }
            if (!has.count(L"/nostart")) startLauncher(d); return 0;
        }
        if (o.silent) { wstring d = goodFolder(W.dir); if (low(d) != low(tidyPath(W.dir))) say(L"goes into " + d); wstring was; install(*W.pack, d, o, [&](double, const wstring& t) { if (t != was) say(was = t); return true; }); return 0; }
        return window(FOLDER);
#endif
    } catch (Stop& s) { if (o.silent || o.dry || has.count(L"/recover")) { say(s.text); return 3; } box(s.text); return 3; }
    catch (std::exception&) { wstring t = L"There was not enough free memory. Close big programs, then try again."; if (o.silent) say(t); else box(t); return 3; }
}
