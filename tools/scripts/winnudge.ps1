# winnudge.ps1 <window number> : makes a window one step larger and back, so that it draws itself again (no click, no focus)
param([long]$w)
Add-Type @"
using System;using System.Runtime.InteropServices;
public class N{[DllImport("user32.dll")]public static extern bool SetWindowPos(IntPtr h,IntPtr a,int x,int y,int c,int d,uint f);[DllImport("user32.dll")]public static extern bool GetWindowRect(IntPtr h,out R r);public struct R{public int l,t,r,b;}}
"@
$h=[IntPtr]$w; $r=New-Object N+R; [void][N]::GetWindowRect($h,[ref]$r); $a=$r.r-$r.l; $b=$r.b-$r.t
[void][N]::SetWindowPos($h,[IntPtr]::Zero,0,0,$a+12,$b+12,0x16); Start-Sleep -Milliseconds 500; [void][N]::SetWindowPos($h,[IntPtr]::Zero,0,0,$a,$b,0x16); Start-Sleep -Milliseconds 700; "nudged $a x $b"
