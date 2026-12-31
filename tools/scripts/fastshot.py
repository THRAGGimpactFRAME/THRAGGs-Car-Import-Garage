"""fastshot.py: picture of a test copy's window without starting PowerShell (0.1 s instead of 2 to 3 s). shot(<part of the exe's path>, <file.png>); looks only, touches nothing"""
import ctypes as C, sys
from ctypes import wintypes as W
from PIL import Image
u,g,k=C.windll.user32,C.windll.gdi32,C.windll.kernel32; u.SetProcessDPIAware(); _seen={}
for f,r,a in ((u.GetWindowDC,W.HDC,[W.HWND]),(g.CreateCompatibleDC,W.HDC,[W.HDC]),(g.CreateCompatibleBitmap,W.HBITMAP,[W.HDC,C.c_int,C.c_int]),(g.SelectObject,W.HGDIOBJ,[W.HDC,W.HGDIOBJ]),(u.PrintWindow,W.BOOL,[W.HWND,W.HDC,W.UINT]),(g.GetDIBits,C.c_int,[W.HDC,W.HBITMAP,W.UINT,W.UINT,C.c_void_p,C.c_void_p,W.UINT]),(g.DeleteObject,W.BOOL,[W.HGDIOBJ]),(g.DeleteDC,W.BOOL,[W.HDC]),(u.ReleaseDC,C.c_int,[W.HWND,W.HDC]),(k.OpenProcess,W.HANDLE,[W.DWORD,W.BOOL,W.DWORD]),(k.QueryFullProcessImageNameW,W.BOOL,[W.HANDLE,W.DWORD,C.c_void_p,C.c_void_p]),(k.CloseHandle,W.BOOL,[W.HANDLE])): f.restype,f.argtypes=r,a
def window(part):
    best=[0,None]
    def each(h,_):
        if not u.IsWindowVisible(h): return True
        p=W.DWORD(); u.GetWindowThreadProcessId(h,C.byref(p)); q=k.OpenProcess(0x1000,False,p.value)
        if q:
            b=C.create_unicode_buffer(600); n=W.DWORD(600); ok=k.QueryFullProcessImageNameW(q,0,b,C.byref(n)); k.CloseHandle(q); r=W.RECT(); u.GetWindowRect(h,C.byref(r)); a=(r.right-r.left)*(r.bottom-r.top)
            if ok and part.lower() in b.value.lower() and a>best[0]: best[:]=[a,h]
        return True
    u.EnumWindows(C.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM)(each),0); return best[1]
def shot(part,file):
    h=_seen.setdefault(part,None) or window(part)
    if not h: raise SystemExit("no window of "+part)
    _seen[part]=h; r=W.RECT(); u.GetWindowRect(h,C.byref(r)); w,t=r.right-r.left,r.bottom-r.top; d=u.GetWindowDC(h); m=g.CreateCompatibleDC(d); b=g.CreateCompatibleBitmap(d,w,t); o=g.SelectObject(m,b); u.PrintWindow(h,m,2); g.SelectObject(m,o)
    i=(C.c_uint32*10)(40,w,(-t)&0xffffffff,1|32<<16); x=C.create_string_buffer(w*t*4); g.GetDIBits(m,b,0,t,x,i,0); g.DeleteObject(b); g.DeleteDC(m); u.ReleaseDC(h,d); Image.frombuffer("RGB",(w,t),x,"raw","BGRX",0,1).save(file,compress_level=1)
if __name__=="__main__": shot(sys.argv[1],sys.argv[2])
